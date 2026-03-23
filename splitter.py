"""PDF splitting logic with binary search and pikepdf for accurate file sizes."""

import math
import os
import shutil
import tempfile
from dataclasses import dataclass, field

import pikepdf
from pypdf import PdfReader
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


def _extract_range(src_pdf: pikepdf.Pdf, start: int, count: int, output_path: str) -> int:
    """Extract a range of pages from a pikepdf.Pdf and save to disk.

    Uses pikepdf which shares internal resources (fonts, images, streams)
    correctly, producing files with accurate real sizes.

    Args:
        src_pdf: The opened source pikepdf.Pdf object.
        start: 0-based index of the first page.
        count: Number of pages to extract.
        output_path: Where to save the extracted PDF.

    Returns:
        The size of the written file in bytes.
    """
    dst = pikepdf.Pdf.new()
    dst.pages.extend(src_pdf.pages[start:start + count])
    dst.save(output_path)
    dst.close()
    return os.path.getsize(output_path)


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


def _add_bookmarks_to_part(part_path: str, bookmarks: list, page_offset: int):
    """Add bookmarks to an existing PDF file using pikepdf."""
    if not bookmarks:
        return
    try:
        with pikepdf.open(part_path, allow_overwriting_input=True) as pdf:
            with pdf.open_outline() as outline:
                for bookmark, original_page in bookmarks:
                    title = bookmark.title if hasattr(bookmark, "title") else str(bookmark)
                    adjusted_page = original_page - page_offset
                    if 0 <= adjusted_page < len(pdf.pages):
                        outline.root.append(
                            pikepdf.OutlineItem(title, adjusted_page)
                        )
            pdf.save(part_path)
    except Exception:
        pass


def split_pdf(
    file_path: str,
    max_size_bytes: int,
    progress_callback=None,
    cancel_check=None,
) -> SplitResult:
    """Split a single PDF into parts that respect the size limit.

    Uses binary search with real disk writes via pikepdf to find the maximum
    number of pages that fit within the limit. This avoids the size
    overestimation problem of pypdf's PdfWriter which duplicates shared
    resources (fonts, images, compressed streams).
    """
    result = SplitResult(
        original_path=file_path,
        original_size=os.path.getsize(file_path),
        total_pages=0,
    )

    # Try to open with pypdf for metadata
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
    cursor = 0  # 0-based index of the first unallocated page
    part_number = 0
    estimated_parts = math.ceil(result.original_size / max_size_bytes)
    avg_bytes_per_page = result.original_size / total_pages

    if progress_callback:
        progress_callback(0, total_pages, "Dividindo PDF...")

    # Open with pikepdf once for all extraction operations
    try:
        src_pdf = pikepdf.open(file_path)
    except Exception as e:
        result.error = f"Erro ao abrir o PDF com pikepdf: {str(e)}"
        return result

    tmp_dir = tempfile.mkdtemp(prefix="dividepdf_")

    try:
        while cursor < total_pages:
            if cancel_check and cancel_check():
                _cleanup_files(generated_files)
                result.parts.clear()
                result.part_sizes.clear()
                result.error = "Operação cancelada pelo usuário."
                return result

            part_number += 1
            remaining = total_pages - cursor

            if progress_callback:
                progress_callback(
                    cursor, total_pages,
                    f"Gerando parte {part_number} de ~{estimated_parts}..."
                )

            # Step 1: Quick test — do all remaining pages fit?
            tmp_path = os.path.join(tmp_dir, f"test_{part_number}.pdf")
            try:
                size = _extract_range(src_pdf, cursor, remaining, tmp_path)
            except PermissionError:
                _cleanup_files(generated_files)
                result.error = f"Sem permissão de escrita no diretório temporário."
                return result
            except Exception as e:
                _cleanup_files(generated_files)
                result.error = f"Erro ao extrair páginas: {str(e)}"
                return result

            if size <= max_size_bytes:
                # All remaining pages fit — this is the last part
                output_path = generate_output_filename(file_path, part_number)
                shutil.move(tmp_path, output_path)

                # Add bookmarks
                start_page = cursor
                end_page = cursor + remaining - 1
                bookmarks = _get_bookmarks_for_pages(reader, start_page, end_page)
                _add_bookmarks_to_part(output_path, bookmarks, start_page)

                final_size = os.path.getsize(output_path)
                generated_files.append(output_path)
                result.parts.append(output_path)
                result.part_sizes.append(final_size)

                if progress_callback:
                    progress_callback(total_pages, total_pages, f"Parte {part_number} gerada")
                break

            # Step 2: Smart initial estimate
            pages_estimate = max(1, int(max_size_bytes / avg_bytes_per_page))
            pages_estimate = min(pages_estimate, remaining)

            # Test the estimate
            size = _extract_range(src_pdf, cursor, pages_estimate, tmp_path)

            if size <= max_size_bytes:
                # Estimate fits — binary search between estimate and min(estimate*2, remaining)
                lo = pages_estimate + 1
                hi = min(pages_estimate * 2, remaining)
                best = pages_estimate
            else:
                # Estimate too large — binary search between 1 and estimate-1
                lo = 1
                hi = pages_estimate - 1
                best = 1  # at minimum 1 page

            # Step 3: Binary search for the maximum number of pages that fit
            while lo <= hi:
                if cancel_check and cancel_check():
                    _cleanup_files(generated_files)
                    result.parts.clear()
                    result.part_sizes.clear()
                    result.error = "Operação cancelada pelo usuário."
                    return result

                mid = (lo + hi) // 2
                size = _extract_range(src_pdf, cursor, mid, tmp_path)

                if size <= max_size_bytes:
                    best = mid  # mid pages fit, try more
                    lo = mid + 1
                else:
                    hi = mid - 1  # mid pages don't fit, try fewer

            # Generate the final part with 'best' pages
            output_path = generate_output_filename(file_path, part_number)
            _extract_range(src_pdf, cursor, best, tmp_path)
            shutil.move(tmp_path, output_path)

            final_size = os.path.getsize(output_path)

            # Check if single page exceeds limit
            if best == 1 and final_size > max_size_bytes:
                result.warnings.append(
                    SplitWarning(
                        f"Página {cursor + 1} excede o limite ({format_size(final_size)}) "
                        f"e foi incluída sozinha na parte {part_number}."
                    )
                )

            # Add bookmarks
            start_page = cursor
            end_page = cursor + best - 1
            bookmarks = _get_bookmarks_for_pages(reader, start_page, end_page)
            _add_bookmarks_to_part(output_path, bookmarks, start_page)

            # Update final size after bookmark addition
            final_size = os.path.getsize(output_path)
            generated_files.append(output_path)
            result.parts.append(output_path)
            result.part_sizes.append(final_size)

            cursor += best

            # Update average bytes per page based on actual results so far
            if cursor > 0 and part_number > 0:
                total_written = sum(result.part_sizes)
                avg_bytes_per_page = total_written / cursor

            if progress_callback:
                progress_callback(cursor, total_pages, f"Parte {part_number} gerada")

    finally:
        src_pdf.close()
        # Clean up temp directory
        try:
            shutil.rmtree(tmp_dir, ignore_errors=True)
        except Exception:
            pass

    return result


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
