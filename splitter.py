"""PDF splitting logic with real-size incremental packing and bookmark preservation."""

import io
import math
import os
from dataclasses import dataclass, field

from pypdf import PdfReader, PdfWriter
from pypdf.errors import PdfReadError

from utils import generate_output_filename, format_size


@dataclass
class SplitWarning:
    """A warning generated during the split process."""
    message: str


@dataclass
class SplitResult:
    """Result of splitting a single PDF."""
    original_path: str
    original_size: int
    total_pages: int
    parts: list[str] = field(default_factory=list)
    part_sizes: list[int] = field(default_factory=list)
    warnings: list[SplitWarning] = field(default_factory=list)
    error: str | None = None
    skipped: bool = False


def _measure_writer_size(writer: PdfWriter) -> int:
    """Serialize a PdfWriter to memory and return its size in bytes."""
    buf = io.BytesIO()
    writer.write(buf)
    size = buf.tell()
    buf.close()
    return size


def _get_bookmarks_for_pages(reader: PdfReader, start_page: int, end_page: int) -> list:
    """Extract bookmarks that fall within the given page range (inclusive)."""
    bookmarks = []
    try:
        outlines = reader.outline
    except Exception:
        return bookmarks

    def _process_outline(outline_items, dest_bookmarks):
        if isinstance(outline_items, list):
            for item in outline_items:
                _process_outline(item, dest_bookmarks)
        else:
            try:
                page_num = reader.get_destination_page_number(outline_items)
                if start_page <= page_num <= end_page:
                    dest_bookmarks.append((outline_items, page_num))
            except Exception:
                pass

    _process_outline(outlines, bookmarks)
    return bookmarks


def _add_bookmarks_to_writer(writer: PdfWriter, bookmarks: list, page_offset: int):
    """Add bookmarks to a writer, adjusting page numbers by offset."""
    for bookmark, original_page in bookmarks:
        try:
            title = bookmark.title if hasattr(bookmark, "title") else str(bookmark)
            adjusted_page = original_page - page_offset
            writer.add_outline_item(title=title, page_number=adjusted_page)
        except Exception:
            pass


def _save_part(
    reader: PdfReader,
    page_indices: list[int],
    file_path: str,
    part_number: int,
) -> str:
    """Build a final PdfWriter for the given pages, add bookmarks, and save to disk."""
    writer = PdfWriter()
    for idx in page_indices:
        writer.add_page(reader.pages[idx])

    start_page = page_indices[0]
    end_page = page_indices[-1]
    bookmarks = _get_bookmarks_for_pages(reader, start_page, end_page)
    _add_bookmarks_to_writer(writer, bookmarks, start_page)

    output_path = generate_output_filename(file_path, part_number)
    with open(output_path, "wb") as f:
        writer.write(f)
    return output_path


def split_pdf(
    file_path: str,
    max_size_bytes: int,
    progress_callback=None,
    cancel_check=None,
) -> SplitResult:
    """Split a single PDF into parts that respect the size limit.

    Uses incremental real-size measurement: pages are added to a PdfWriter one
    by one and the writer is serialized to memory to check the *actual* accumulated
    size, which accounts for shared resources (fonts, images, etc.).

    A skip-ahead optimisation avoids serializing after every single page when the
    current part is still far below the limit (< 70%).
    """
    result = SplitResult(
        original_path=file_path,
        original_size=os.path.getsize(file_path),
        total_pages=0,
    )

    # Try to open the PDF
    try:
        reader = PdfReader(file_path)
        if reader.is_encrypted:
            result.error = "PDF protegido por senha. Não é possível processar."
            return result
    except PdfReadError:
        result.error = "PDF corrompido ou inválido. Não é possível processar."
        return result
    except Exception as e:
        result.error = f"Erro ao abrir o PDF: {str(e)}"
        return result

    result.total_pages = len(reader.pages)

    # Check if already under the limit
    if result.original_size <= max_size_bytes:
        result.skipped = True
        result.warnings.append(
            SplitWarning(
                f"O arquivo já está abaixo do limite ({format_size(result.original_size)}). "
                f"Nenhuma divisão necessária."
            )
        )
        return result

    total_pages = result.total_pages
    generated_files: list[str] = []
    page_idx = 0  # next page to process
    part_number = 0

    if progress_callback:
        progress_callback(0, total_pages, "Dividindo PDF...")

    while page_idx < total_pages:
        if cancel_check and cancel_check():
            _cleanup_files(generated_files)
            result.parts.clear()
            result.part_sizes.clear()
            result.error = "Operação cancelada pelo usuário."
            return result

        part_number += 1
        writer = PdfWriter()
        part_page_indices: list[int] = []
        last_measured_size = 0
        avg_page_contribution = 0

        # Always add at least the first page
        writer.add_page(reader.pages[page_idx])
        part_page_indices.append(page_idx)
        current_size = _measure_writer_size(writer)
        last_measured_size = current_size

        if current_size > max_size_bytes:
            # Single page exceeds limit — emit warning and save it alone
            result.warnings.append(
                SplitWarning(
                    f"Página {page_idx + 1} excede o limite ({format_size(current_size)}) "
                    f"e foi incluída sozinha na parte {part_number}."
                )
            )
            try:
                output_path = _save_part(reader, part_page_indices, file_path, part_number)
            except PermissionError:
                _cleanup_files(generated_files)
                result.error = f"Sem permissão de escrita no diretório: {os.path.dirname(file_path)}"
                return result
            except Exception as e:
                _cleanup_files(generated_files)
                result.error = f"Erro ao salvar parte {part_number}: {str(e)}"
                return result

            generated_files.append(output_path)
            result.parts.append(output_path)
            result.part_sizes.append(os.path.getsize(output_path))
            page_idx += 1

            if progress_callback:
                progress_callback(page_idx, total_pages, f"Parte {part_number} gerada")
            continue

        # avg contribution so far (just the first page)
        avg_page_contribution = current_size
        page_idx += 1

        # Add more pages to this part
        while page_idx < total_pages:
            if cancel_check and cancel_check():
                _cleanup_files(generated_files)
                result.parts.clear()
                result.part_sizes.clear()
                result.error = "Operação cancelada pelo usuário."
                return result

            # Skip-ahead optimisation: if we're well below the limit, estimate
            # how many pages we can safely add before needing to measure again.
            remaining_space = max_size_bytes - last_measured_size
            fill_ratio = last_measured_size / max_size_bytes if max_size_bytes > 0 else 1.0

            if fill_ratio < 0.70 and avg_page_contribution > 0:
                # Estimate pages that fit in remaining space, use 80% safety margin
                safe_pages = int((remaining_space * 0.80) / avg_page_contribution)
                skip_count = max(safe_pages - 1, 0)  # -1 because we'll measure after
                skip_count = min(skip_count, total_pages - page_idx)

                if skip_count > 0:
                    for _ in range(skip_count):
                        writer.add_page(reader.pages[page_idx])
                        part_page_indices.append(page_idx)
                        page_idx += 1

                    # Measure after the batch
                    current_size = _measure_writer_size(writer)
                    last_measured_size = current_size
                    avg_page_contribution = current_size / len(part_page_indices)

                    if progress_callback:
                        progress_callback(page_idx, total_pages, f"Construindo parte {part_number}...")

                    if current_size > max_size_bytes:
                        # Overshot — need to remove pages until we're under the limit.
                        # Rebuild writer without the last added pages, removing one at a time.
                        while len(part_page_indices) > 1 and current_size > max_size_bytes:
                            page_idx -= 1
                            part_page_indices.pop()
                            writer = PdfWriter()
                            for idx in part_page_indices:
                                writer.add_page(reader.pages[idx])
                            current_size = _measure_writer_size(writer)
                            last_measured_size = current_size

                        if len(part_page_indices) == 1 and current_size > max_size_bytes:
                            # Single page exceeds limit
                            result.warnings.append(
                                SplitWarning(
                                    f"Página {part_page_indices[0] + 1} excede o limite "
                                    f"({format_size(current_size)}) e foi incluída sozinha na parte {part_number}."
                                )
                            )
                        break  # close this part

                    if current_size >= max_size_bytes * 0.95:
                        break  # close enough to limit, close this part

                    continue  # keep adding pages

            # Normal path: add one page, measure
            writer.add_page(reader.pages[page_idx])
            part_page_indices.append(page_idx)
            current_size = _measure_writer_size(writer)

            if current_size > max_size_bytes:
                # Remove the last page — it pushed us over the limit
                if len(part_page_indices) > 1:
                    part_page_indices.pop()
                    # page_idx stays where it is (this page will start the next part)
                    # Rebuild writer without the last page
                    writer = PdfWriter()
                    for idx in part_page_indices:
                        writer.add_page(reader.pages[idx])
                    break
                else:
                    # Single page exceeds limit
                    result.warnings.append(
                        SplitWarning(
                            f"Página {page_idx + 1} excede o limite "
                            f"({format_size(current_size)}) e foi incluída sozinha na parte {part_number}."
                        )
                    )
                    page_idx += 1
                    break

            last_measured_size = current_size
            avg_page_contribution = current_size / len(part_page_indices)
            page_idx += 1

            if progress_callback:
                progress_callback(page_idx, total_pages, f"Construindo parte {part_number}...")

        # Save this part
        if not part_page_indices:
            continue

        try:
            output_path = _save_part(reader, part_page_indices, file_path, part_number)
        except PermissionError:
            _cleanup_files(generated_files)
            result.error = f"Sem permissão de escrita no diretório: {os.path.dirname(file_path)}"
            return result
        except Exception as e:
            _cleanup_files(generated_files)
            result.error = f"Erro ao salvar parte {part_number}: {str(e)}"
            return result

        generated_files.append(output_path)
        result.parts.append(output_path)
        result.part_sizes.append(os.path.getsize(output_path))

        if progress_callback:
            progress_callback(page_idx, total_pages, f"Parte {part_number} gerada")

    return result


def _cleanup_partial_files(result: SplitResult):
    """Remove any partially generated files."""
    _cleanup_files(result.parts)
    result.parts.clear()
    result.part_sizes.clear()


def _cleanup_files(file_list: list[str]):
    """Remove files from disk."""
    for path in file_list:
        try:
            if os.path.exists(path):
                os.remove(path)
        except OSError:
            pass


def check_write_permission(directory: str) -> bool:
    """Check if we have write permission to a directory."""
    return os.access(directory, os.W_OK)
