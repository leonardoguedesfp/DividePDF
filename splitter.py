"""PDF splitting logic with adaptive size estimation and bookmark preservation."""

import io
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


def estimate_page_size(reader: PdfReader, page_index: int) -> int:
    """Estimate the size of a single page by writing it to memory."""
    writer = PdfWriter()
    writer.add_page(reader.pages[page_index])
    buffer = io.BytesIO()
    writer.write(buffer)
    size = buffer.tell()
    buffer.close()
    return size


def get_page_sizes(reader: PdfReader, progress_callback=None) -> list[int]:
    """Get estimated sizes for all pages in the PDF."""
    sizes = []
    total = len(reader.pages)
    for i in range(total):
        sizes.append(estimate_page_size(reader, i))
        if progress_callback:
            progress_callback(i + 1, total)
    return sizes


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


def split_pdf(
    file_path: str,
    max_size_bytes: int,
    progress_callback=None,
    cancel_check=None,
) -> SplitResult:
    """Split a single PDF into parts that respect the size limit.

    Args:
        file_path: Path to the PDF file.
        max_size_bytes: Maximum size per part in bytes.
        progress_callback: Optional callback(current_page, total_pages, status_text).
        cancel_check: Optional callable that returns True if operation should be cancelled.

    Returns:
        SplitResult with details about the operation.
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
            SplitWarning(f"O arquivo já está abaixo do limite ({format_size(result.original_size)}). Nenhuma divisão necessária.")
        )
        return result

    # Estimate page sizes
    if progress_callback:
        progress_callback(0, result.total_pages, "Estimando tamanho das páginas...")

    page_sizes = []
    for i in range(result.total_pages):
        if cancel_check and cancel_check():
            _cleanup_partial_files(result)
            result.error = "Operação cancelada pelo usuário."
            return result
        page_sizes.append(estimate_page_size(reader, i))
        if progress_callback:
            progress_callback(i + 1, result.total_pages, "Estimando tamanho das páginas...")

    # Group pages into parts
    parts_pages = []  # List of (start_page, end_page) tuples
    current_start = 0
    current_size = 0

    for i, page_size in enumerate(page_sizes):
        if cancel_check and cancel_check():
            _cleanup_partial_files(result)
            result.error = "Operação cancelada pelo usuário."
            return result

        if current_size == 0:
            # First page of a new part - always include it
            current_size = page_size
            if page_size > max_size_bytes:
                result.warnings.append(
                    SplitWarning(
                        f"Página {i + 1} excede o limite ({format_size(page_size)}) "
                        f"e foi incluída sozinha na parte {len(parts_pages) + 1}."
                    )
                )
                parts_pages.append((current_start, i))
                current_start = i + 1
                current_size = 0
        elif current_size + page_size > max_size_bytes:
            # Adding this page would exceed the limit - close current part
            parts_pages.append((current_start, i - 1))
            current_start = i
            current_size = page_size
            if page_size > max_size_bytes:
                result.warnings.append(
                    SplitWarning(
                        f"Página {i + 1} excede o limite ({format_size(page_size)}) "
                        f"e foi incluída sozinha na parte {len(parts_pages) + 1}."
                    )
                )
                parts_pages.append((current_start, i))
                current_start = i + 1
                current_size = 0
        else:
            current_size += page_size

    # Don't forget the last part
    if current_start < result.total_pages:
        parts_pages.append((current_start, result.total_pages - 1))

    # Write each part
    total_parts = len(parts_pages)
    if progress_callback:
        progress_callback(0, total_parts, "Gerando partes...")

    generated_files = []

    for part_idx, (start, end) in enumerate(parts_pages):
        if cancel_check and cancel_check():
            _cleanup_partial_files(result)
            result.error = "Operação cancelada pelo usuário."
            return result

        writer = PdfWriter()
        for page_num in range(start, end + 1):
            writer.add_page(reader.pages[page_num])

        # Add bookmarks for this part
        bookmarks = _get_bookmarks_for_pages(reader, start, end)
        _add_bookmarks_to_writer(writer, bookmarks, start)

        output_path = generate_output_filename(file_path, part_idx + 1)
        generated_files.append(output_path)

        try:
            with open(output_path, "wb") as f:
                writer.write(f)
        except PermissionError:
            _cleanup_files(generated_files)
            result.error = f"Sem permissão de escrita no diretório: {os.path.dirname(file_path)}"
            return result
        except Exception as e:
            _cleanup_files(generated_files)
            result.error = f"Erro ao salvar parte {part_idx + 1}: {str(e)}"
            return result

        part_size = os.path.getsize(output_path)
        result.parts.append(output_path)
        result.part_sizes.append(part_size)

        if progress_callback:
            progress_callback(part_idx + 1, total_parts, f"Parte {part_idx + 1}/{total_parts} gerada")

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
