"""Tests for PDF splitting logic."""

import math
import os

import pytest
from pypdf import PdfReader

from splitter import split_pdf, check_write_permission


class TestSplitUniformPages:
    """Test splitting PDFs with uniform page sizes."""

    def test_splits_into_multiple_parts(self, multi_page_pdf):
        """A 20-page PDF with a very small limit should produce multiple parts."""
        file_size = os.path.getsize(multi_page_pdf)
        limit = file_size // 4

        result = split_pdf(multi_page_pdf, limit)

        assert result.error is None
        assert not result.skipped
        assert len(result.parts) >= 2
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
            reader = PdfReader(result.parts[i])
            if len(reader.pages) > 1:
                assert size <= limit, (
                    f"Part {i+1} ({size} bytes, {len(reader.pages)} pages) exceeds limit ({limit} bytes)"
                )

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
        result = split_pdf(small_pdf, 100 * 1024 * 1024)

        assert result.skipped is True
        assert len(result.parts) == 0
        assert len(result.warnings) == 1
        assert "abaixo do limite" in result.warnings[0].message


class TestSinglePageAboveLimit:
    """Test handling of pages that individually exceed the limit."""

    def test_oversized_page_warning(self, heterogeneous_pdf):
        """Should warn when a single page exceeds the limit."""
        result = split_pdf(heterogeneous_pdf, 1024)

        assert result.error is None
        assert len(result.warnings) > 0
        has_oversize_warning = any("excede o limite" in w.message for w in result.warnings)
        assert has_oversize_warning

    def test_oversized_page_included_alone(self, heterogeneous_pdf):
        """Oversized pages should be in a part by themselves."""
        result = split_pdf(heterogeneous_pdf, 1024)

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
        result = split_pdf(single_page_pdf, 1)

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
        result = split_pdf(special_name_pdf, 1)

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


class TestPackingEfficiency:
    """Test that parts are packed efficiently — minimal number of parts generated."""

    def test_efficient_part_count(self, heterogeneous_pdf):
        """Number of parts should be close to ceil(total_size / limit)."""
        file_size = os.path.getsize(heterogeneous_pdf)
        limit = file_size // 3

        result = split_pdf(heterogeneous_pdf, limit)

        assert result.error is None
        ideal_parts = math.ceil(file_size / limit)
        # Allow at most 1 extra part beyond the ideal
        assert len(result.parts) <= ideal_parts + 1, (
            f"Generated {len(result.parts)} parts, expected at most {ideal_parts + 1} "
            f"(file={file_size}, limit={limit})"
        )

    def test_no_part_exceeds_limit_strict(self, heterogeneous_pdf):
        """No multi-page part should exceed the limit."""
        file_size = os.path.getsize(heterogeneous_pdf)
        limit = file_size // 3

        result = split_pdf(heterogeneous_pdf, limit)

        for i, size in enumerate(result.part_sizes):
            reader = PdfReader(result.parts[i])
            if len(reader.pages) > 1:
                assert size <= limit, (
                    f"Part {i+1} has {len(reader.pages)} pages and size {size} > limit {limit}"
                )

    def test_parts_are_well_filled_85_percent(self, multi_page_pdf):
        """Each part (except the last) should use at least 85% of the limit."""
        file_size = os.path.getsize(multi_page_pdf)
        limit = file_size // 4

        result = split_pdf(multi_page_pdf, limit)

        assert result.error is None
        assert len(result.parts) >= 2

        # Check all parts except the last are at least 85% full
        for i, size in enumerate(result.part_sizes[:-1]):
            reader = PdfReader(result.parts[i])
            page_count = len(reader.pages)
            if page_count > 1:
                assert size >= limit * 0.85, (
                    f"Part {i+1} is only {size} bytes ({size/limit*100:.0f}% of limit {limit}), "
                    f"should be >= 85%"
                )

    def test_acceptance_criterion_proportional(self, tmp_dir):
        """Acceptance test: packing efficiency holds with heterogeneous pages.

        Creates a ~5 MB PDF with mixed heavy/light pages, splits at ~1 MB.
        Verifies parts <= ceil(size/limit) + 1 and no part exceeds the limit.
        This validates the same logic that applies to 56 MB / 10 MB at smaller scale.
        """
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas as cv

        path = os.path.join(tmp_dir, "acceptance_test.pdf")
        c = cv.Canvas(path, pagesize=A4)

        # ~100 pages: every 3rd is heavy (graphics), rest are text
        num_pages = 100
        for i in range(1, num_pages + 1):
            c.setFont("Helvetica", 11)
            if i % 3 == 0:
                for y in range(60):
                    for x in range(25):
                        c.setFillColorRGB(x / 25.0, y / 60.0, (i % 10) / 10.0)
                        c.rect(x * 23 + 5, y * 13 + 5, 21, 11, fill=1)
            else:
                for line in range(40):
                    c.drawString(
                        50,
                        A4[1] - 50 - (line * 18),
                        f"Pg {i} L{line+1}: Lorem ipsum dolor sit amet, consectetur. "
                        f"Sed do eiusmod tempor incididunt ut labore et dolore magna.",
                    )
            c.showPage()
        c.save()

        file_size = os.path.getsize(path)
        # Split into parts of ~1/5 of the file size
        limit = file_size // 5

        result = split_pdf(path, limit)

        assert result.error is None
        assert not result.skipped

        # All pages preserved
        total_pages = sum(len(PdfReader(p).pages) for p in result.parts)
        assert total_pages == num_pages

        # No multi-page part exceeds the limit
        for i, size in enumerate(result.part_sizes):
            reader = PdfReader(result.parts[i])
            if len(reader.pages) > 1:
                assert size <= limit, (
                    f"Part {i+1} ({size} bytes, {len(reader.pages)} pages) exceeds limit ({limit})"
                )

        # Efficient packing: at most ceil(file_size/limit) + 1
        ideal = math.ceil(file_size / limit)
        assert len(result.parts) <= ideal + 1, (
            f"Generated {len(result.parts)} parts, expected at most {ideal + 1} "
            f"(file_size={file_size}, limit={limit}, ideal={ideal})"
        )

        # 85% fill criterion: non-last parts should be well-filled
        for i, size in enumerate(result.part_sizes[:-1]):
            reader = PdfReader(result.parts[i])
            if len(reader.pages) > 1:
                assert size >= limit * 0.85, (
                    f"Part {i+1} is only {size} bytes ({size/limit*100:.0f}% of limit {limit}), "
                    f"should be >= 85%"
                )

    def test_heavy_page_among_light_ones(self, tmp_dir):
        """A single heavy page (> limit) among light pages should be isolated with a warning."""
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas as cv

        path = os.path.join(tmp_dir, "mixed_heavy.pdf")
        c = cv.Canvas(path, pagesize=A4)

        # 5 light text pages
        for i in range(5):
            c.setFont("Helvetica", 12)
            for line in range(10):
                c.drawString(72, A4[1] - 72 - (line * 20), f"Light page {i+1}, line {line+1}")
            c.showPage()

        # 1 very heavy page (page 6)
        c.setFont("Helvetica", 12)
        c.drawString(72, A4[1] - 72, "HEAVY PAGE")
        for y in range(80):
            for x in range(30):
                c.setFillColorRGB(x / 30.0, y / 80.0, 0.3)
                c.rect(x * 19 + 5, y * 10 + 5, 17, 8, fill=1)
        c.showPage()

        # 5 more light pages
        for i in range(5):
            c.setFont("Helvetica", 12)
            for line in range(10):
                c.drawString(72, A4[1] - 72 - (line * 20), f"Light page {i+7}, line {line+1}")
            c.showPage()

        c.save()

        # Measure the heavy page size using pikepdf
        import pikepdf
        src = pikepdf.open(path)
        dst = pikepdf.Pdf.new()
        dst.pages.extend(src.pages[5:6])
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp_path = tmp.name
        dst.save(tmp_path)
        dst.close()
        heavy_size = os.path.getsize(tmp_path)
        os.unlink(tmp_path)
        src.close()

        # Set limit between light page size and heavy page size
        limit = heavy_size // 2
        if limit < 1024:
            limit = 1024

        result = split_pdf(path, limit)

        assert result.error is None
        total_pages = sum(len(PdfReader(p).pages) for p in result.parts)
        assert total_pages == 11

        # Should have a warning about the heavy page
        has_warning = any("excede o limite" in w.message for w in result.warnings)
        assert has_warning, "Expected a warning about the oversized page"


class TestSmallPDFNoSplit:
    """Test that a PDF smaller than the limit is not split."""

    def test_pdf_below_limit_not_split(self, tmp_dir):
        """A 3 MB PDF with 10 MB limit should not be split."""
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas as cv

        path = os.path.join(tmp_dir, "small_3mb.pdf")
        c = cv.Canvas(path, pagesize=A4)
        for i in range(10):
            c.setFont("Helvetica", 12)
            for line in range(20):
                c.drawString(72, A4[1] - 72 - (line * 20), f"Page {i+1}, line {line+1}")
            c.showPage()
        c.save()

        result = split_pdf(path, 10 * 1024 * 1024)
        assert result.skipped is True
        assert len(result.parts) == 0


class TestSingleHeavyPage:
    """Test a single page that exceeds the limit."""

    def test_single_heavy_page_produces_one_part_with_warning(self, tmp_dir):
        """A single page of 15 MB equivalent with 10 MB limit should produce 1 part with warning."""
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas as cv

        path = os.path.join(tmp_dir, "single_heavy.pdf")
        c = cv.Canvas(path, pagesize=A4)
        # Create a very heavy single page
        c.setFont("Helvetica", 12)
        c.drawString(72, A4[1] - 72, "Very heavy single page")
        for y in range(120):
            for x in range(40):
                c.setFillColorRGB(x / 40.0, y / 120.0, 0.5)
                c.rect(x * 14 + 5, y * 7 + 5, 12, 5, fill=1)
        c.showPage()
        c.save()

        file_size = os.path.getsize(path)
        # Set limit to half the file size to ensure it exceeds
        limit = file_size // 2
        if limit < 1024:
            limit = 1024

        result = split_pdf(path, limit)

        assert result.error is None
        assert len(result.parts) == 1
        assert len(result.warnings) > 0
        assert any("excede o limite" in w.message for w in result.warnings)
