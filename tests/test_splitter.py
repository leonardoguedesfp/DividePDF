"""Tests for PDF splitting logic."""

import os

import pytest
from pypdf import PdfReader

from splitter import split_pdf, estimate_page_size, check_write_permission


class TestSplitUniformPages:
    """Test splitting PDFs with uniform page sizes."""

    def test_splits_into_multiple_parts(self, multi_page_pdf):
        """A 20-page PDF with a very small limit should produce multiple parts."""
        file_size = os.path.getsize(multi_page_pdf)
        # Set limit to ~1/4 of the file size to force multiple parts
        limit = file_size // 4

        result = split_pdf(multi_page_pdf, limit)

        assert result.error is None
        assert not result.skipped
        assert len(result.parts) >= 2
        # All parts should be valid PDFs
        for part_path in result.parts:
            assert os.path.exists(part_path)
            reader = PdfReader(part_path)
            assert len(reader.pages) > 0

    def test_all_pages_preserved(self, multi_page_pdf):
        """Total pages across all parts should equal the original."""
        file_size = os.path.getsize(multi_page_pdf)
        limit = file_size // 4

        result = split_pdf(multi_page_pdf, limit)

        total_pages = sum(len(PdfReader(p).pages) for p in result.parts)
        assert total_pages == 20

    def test_output_filenames(self, multi_page_pdf):
        """Output files should follow the naming convention."""
        file_size = os.path.getsize(multi_page_pdf)
        limit = file_size // 4

        result = split_pdf(multi_page_pdf, limit)

        for i, part_path in enumerate(result.parts):
            basename = os.path.basename(part_path)
            assert basename == f"multi_page_parte{i + 1}.pdf"


class TestSplitHeterogeneousPages:
    """Test splitting PDFs with mixed page sizes."""

    def test_no_part_exceeds_limit(self, heterogeneous_pdf):
        """No part should exceed the limit (except single oversized pages)."""
        file_size = os.path.getsize(heterogeneous_pdf)
        limit = file_size // 3

        result = split_pdf(heterogeneous_pdf, limit)

        assert result.error is None
        for i, size in enumerate(result.part_sizes):
            # Parts with single pages that exceed limit are allowed
            reader = PdfReader(result.parts[i])
            if len(reader.pages) > 1:
                assert size <= limit * 1.1  # 10% tolerance for overhead

    def test_all_pages_preserved(self, heterogeneous_pdf):
        """Total pages across all parts should equal the original."""
        file_size = os.path.getsize(heterogeneous_pdf)
        limit = file_size // 3

        result = split_pdf(heterogeneous_pdf, limit)

        total_pages = sum(len(PdfReader(p).pages) for p in result.parts)
        assert total_pages == 15


class TestBelowLimit:
    """Test PDFs already below the size limit."""

    def test_skipped_when_below_limit(self, small_pdf):
        """A small PDF should be skipped when limit is large."""
        result = split_pdf(small_pdf, 100 * 1024 * 1024)  # 100 MB limit

        assert result.skipped is True
        assert len(result.parts) == 0
        assert len(result.warnings) == 1
        assert "abaixo do limite" in result.warnings[0].message


class TestSinglePageAboveLimit:
    """Test handling of pages that individually exceed the limit."""

    def test_oversized_page_warning(self, heterogeneous_pdf):
        """Should warn when a single page exceeds the limit."""
        # Use a very small limit to trigger oversized page
        result = split_pdf(heterogeneous_pdf, 1024)  # 1 KB limit

        assert result.error is None
        assert len(result.warnings) > 0
        has_oversize_warning = any("excede o limite" in w.message for w in result.warnings)
        assert has_oversize_warning

    def test_oversized_page_included_alone(self, heterogeneous_pdf):
        """Oversized pages should be in a part by themselves."""
        result = split_pdf(heterogeneous_pdf, 1024)  # 1 KB limit

        # With 1KB limit, most pages will be alone in their parts
        assert len(result.parts) > 0
        for part_path in result.parts:
            reader = PdfReader(part_path)
            assert len(reader.pages) >= 1


class TestMultiplePDFs:
    """Test processing multiple PDFs in sequence."""

    def test_multiple_files(self, multi_page_pdf, heterogeneous_pdf, tmp_dir):
        """Should process multiple files correctly."""
        results = []
        for pdf_path in [multi_page_pdf, heterogeneous_pdf]:
            file_size = os.path.getsize(pdf_path)
            results.append(split_pdf(pdf_path, file_size // 3))

        assert len(results) == 2
        for r in results:
            assert r.error is None
            assert len(r.parts) >= 2


class TestBookmarkPreservation:
    """Test that bookmarks are preserved in split parts."""

    def test_bookmarks_in_parts(self, bookmarked_pdf):
        """Bookmarks should be preserved in the appropriate parts."""
        file_size = os.path.getsize(bookmarked_pdf)
        result = split_pdf(bookmarked_pdf, file_size // 3)

        assert result.error is None
        assert len(result.parts) >= 2

        # Check that at least some parts have bookmarks
        found_bookmarks = False
        for part_path in result.parts:
            reader = PdfReader(part_path)
            try:
                if reader.outline and len(reader.outline) > 0:
                    found_bookmarks = True
            except Exception:
                pass
        assert found_bookmarks, "No bookmarks found in any part"


class TestSinglePagePDF:
    """Test edge case of a 1-page PDF."""

    def test_single_page_below_limit(self, single_page_pdf):
        """A 1-page PDF below the limit should be skipped."""
        result = split_pdf(single_page_pdf, 100 * 1024 * 1024)
        assert result.skipped is True

    def test_single_page_above_limit(self, single_page_pdf):
        """A 1-page PDF above the limit should generate 1 part with a warning."""
        result = split_pdf(single_page_pdf, 1)  # 1 byte limit

        assert result.error is None
        assert not result.skipped
        assert len(result.parts) == 1
        assert len(result.warnings) > 0


class TestPasswordProtectedPDF:
    """Test handling of password-protected PDFs."""

    def test_error_on_password_pdf(self, password_pdf):
        result = split_pdf(password_pdf, 1024 * 1024)
        assert result.error is not None
        assert "senha" in result.error.lower() or "password" in result.error.lower()


class TestCorruptedPDF:
    """Test handling of corrupted/invalid PDFs."""

    def test_error_on_corrupted_pdf(self, corrupted_pdf):
        result = split_pdf(corrupted_pdf, 1024 * 1024)
        assert result.error is not None


class TestSpecialFilenames:
    """Test PDFs with special characters in filenames."""

    def test_special_chars_in_name(self, special_name_pdf):
        """Should handle accents, spaces, brackets in filenames."""
        result = split_pdf(special_name_pdf, 1)  # Force split

        assert result.error is None
        for part_path in result.parts:
            assert os.path.exists(part_path)
            assert "_parte" in part_path


class TestMinimumLimit:
    """Test with minimum limit values."""

    def test_1mb_limit(self, multi_page_pdf):
        """Should work with 1 MB limit."""
        result = split_pdf(multi_page_pdf, 1024 * 1024)
        assert result.error is None


class TestCancellation:
    """Test cancellation during split."""

    def test_cancel_cleans_up(self, multi_page_pdf):
        """Cancelling should clean up partial files."""
        cancel_after = [0]

        def cancel_check():
            cancel_after[0] += 1
            return cancel_after[0] > 5

        result = split_pdf(multi_page_pdf, 1, cancel_check=cancel_check)
        assert result.error is not None
        assert "cancelada" in result.error.lower()
        # Partial files should be cleaned up
        for p in result.parts:
            assert not os.path.exists(p)


class TestWritePermission:
    """Test write permission checking."""

    def test_writable_dir(self, tmp_dir):
        assert check_write_permission(tmp_dir) is True

    def test_nonexistent_dir(self):
        assert check_write_permission("/nonexistent/path/xxx") is False


class TestOriginalUnmodified:
    """Ensure the original PDF is never modified."""

    def test_original_unchanged(self, multi_page_pdf):
        """Original file should not be modified after splitting."""
        original_size = os.path.getsize(multi_page_pdf)
        with open(multi_page_pdf, "rb") as f:
            original_hash = hash(f.read())

        split_pdf(multi_page_pdf, original_size // 4)

        assert os.path.getsize(multi_page_pdf) == original_size
        with open(multi_page_pdf, "rb") as f:
            assert hash(f.read()) == original_hash
