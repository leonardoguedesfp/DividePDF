"""Tests for utility functions."""

import pytest
from utils import (
    format_size,
    convert_to_bytes,
    validate_limit,
    generate_output_filename,
    UNIT_CONFIG,
)


class TestFormatSize:
    def test_auto_kb(self):
        assert "500 KB" == format_size(500 * 1024)

    def test_auto_mb(self):
        result = format_size(25 * 1024 * 1024)
        assert "MB" in result
        assert "25" in result

    def test_auto_gb(self):
        result = format_size(2 * 1024 * 1024 * 1024)
        assert "GB" in result

    def test_forced_unit_kb(self):
        result = format_size(1024 * 1024, "KB")
        assert "1024 KB" == result

    def test_forced_unit_mb(self):
        result = format_size(1024 * 1024, "MB")
        assert "1 MB" == result

    def test_forced_unit_gb(self):
        result = format_size(1024 * 1024 * 1024, "GB")
        assert "1.0 GB" == result


class TestConvertToBytes:
    def test_kb(self):
        assert convert_to_bytes(1, "KB") == 1024

    def test_mb(self):
        assert convert_to_bytes(1, "MB") == 1024 * 1024

    def test_gb(self):
        assert convert_to_bytes(1, "GB") == 1024 * 1024 * 1024

    def test_unit_equivalence(self):
        """1 MB and 1024 KB should convert to exactly the same bytes."""
        mb_bytes = convert_to_bytes(1, "MB")
        kb_bytes = convert_to_bytes(1024, "KB")

        assert mb_bytes == kb_bytes
        assert mb_bytes == 1024 * 1024


class TestValidateLimit:
    def test_valid_mb(self):
        valid, msg, val = validate_limit("25", "MB")
        assert valid is True
        assert val == 25

    def test_valid_kb(self):
        valid, msg, val = validate_limit("500", "KB")
        assert valid is True
        assert val == 500

    def test_valid_gb_decimal(self):
        valid, msg, val = validate_limit("1.5", "GB")
        assert valid is True
        assert val == 1.5

    def test_mb_no_decimal(self):
        valid, msg, val = validate_limit("1.5", "MB")
        assert valid is False
        assert "inteiros" in msg

    def test_kb_no_decimal(self):
        valid, msg, val = validate_limit("500.5", "KB")
        assert valid is False

    def test_below_min_mb(self):
        valid, msg, val = validate_limit("0", "MB")
        assert valid is False
        assert "intervalo" in msg

    def test_above_max_mb(self):
        valid, msg, val = validate_limit("501", "MB")
        assert valid is False

    def test_below_min_kb(self):
        valid, msg, val = validate_limit("499", "KB")
        assert valid is False

    def test_above_max_kb(self):
        valid, msg, val = validate_limit("500001", "KB")
        assert valid is False

    def test_below_min_gb(self):
        valid, msg, val = validate_limit("0.5", "GB")
        assert valid is False

    def test_above_max_gb(self):
        valid, msg, val = validate_limit("3", "GB")
        assert valid is False

    def test_empty_string(self):
        valid, msg, val = validate_limit("", "MB")
        assert valid is False

    def test_not_a_number(self):
        valid, msg, val = validate_limit("abc", "MB")
        assert valid is False
        assert "inválido" in msg.lower() or "número" in msg.lower()

    def test_boundary_min_mb(self):
        valid, _, val = validate_limit("1", "MB")
        assert valid is True
        assert val == 1

    def test_boundary_max_mb(self):
        valid, _, val = validate_limit("500", "MB")
        assert valid is True
        assert val == 500

    def test_boundary_max_gb(self):
        valid, _, val = validate_limit("2", "GB")
        assert valid is True
        assert val == 2


class TestUnitDefaults:
    """Test that default values are correctly defined for each unit."""

    def test_kb_default(self):
        assert UNIT_CONFIG["KB"]["default"] == 25000

    def test_mb_default(self):
        assert UNIT_CONFIG["MB"]["default"] == 25

    def test_gb_default(self):
        assert UNIT_CONFIG["GB"]["default"] == 1


class TestGenerateOutputFilename:
    def test_basic(self):
        result = generate_output_filename("/path/to/document.pdf", 1)
        assert result == "/path/to/document_parte1.pdf"

    def test_part_number(self):
        result = generate_output_filename("/path/to/document.pdf", 5)
        assert result == "/path/to/document_parte5.pdf"

    def test_special_chars(self):
        result = generate_output_filename("/path/to/relatório (cópia).pdf", 1)
        assert result == "/path/to/relatório (cópia)_parte1.pdf"
