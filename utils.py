"""Utility functions for the PDF Splitter application."""

import os
import platform
import subprocess


# Unit configuration: (default_value, min_value, max_value, allows_decimal)
UNIT_CONFIG = {
    "KB": {"default": 25000, "min": 500, "max": 500000, "decimal": False},
    "MB": {"default": 25, "min": 1, "max": 500, "decimal": False},
    "GB": {"default": 1, "min": 1, "max": 2, "decimal": True},
}

BYTES_PER_UNIT = {
    "KB": 1024,
    "MB": 1024 * 1024,
    "GB": 1024 * 1024 * 1024,
}


def format_size(size_bytes: int, unit: str = None) -> str:
    """Format a size in bytes to a human-readable string.

    If unit is specified, format in that unit.
    Otherwise, auto-detect: KB for < 1 MB, MB for < 1 GB, GB above.
    """
    if unit:
        value = size_bytes / BYTES_PER_UNIT[unit]
        if unit == "GB":
            return f"{value:.1f} {unit}"
        else:
            return f"{value:.0f} {unit}"

    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.0f} KB"
    elif size_bytes < 1024 * 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.1f} MB"
    else:
        return f"{size_bytes / (1024 * 1024 * 1024):.2f} GB"


def convert_to_bytes(value: float, unit: str) -> int:
    """Convert a value with unit to bytes."""
    return int(value * BYTES_PER_UNIT[unit])


def validate_limit(value_str: str, unit: str) -> tuple[bool, str, float | None]:
    """Validate the size limit input.

    Returns (is_valid, error_message, parsed_value).
    """
    config = UNIT_CONFIG[unit]

    if not value_str or value_str.strip() == "":
        return False, f"Informe um valor entre {config['min']} e {config['max']} {unit}.", None

    try:
        value = float(value_str)
    except ValueError:
        return False, "Valor inválido. Informe um número.", None

    if not config["decimal"] and value != int(value):
        return False, f"Para {unit}, informe apenas valores inteiros.", None

    if value < config["min"] or value > config["max"]:
        return (
            False,
            f"Valor fora do intervalo permitido para {unit}: {config['min']} a {config['max']}.",
            None,
        )

    return True, "", value


def open_folder(path: str) -> None:
    """Open a folder in the system's file explorer."""
    folder = os.path.dirname(path) if os.path.isfile(path) else path
    system = platform.system()
    if system == "Windows":
        os.startfile(folder)  # noqa: S606
    elif system == "Darwin":
        subprocess.Popen(["open", folder])
    else:
        subprocess.Popen(["xdg-open", folder])


def generate_output_filename(original_path: str, part_number: int) -> str:
    """Generate the output filename for a part.

    Pattern: {name_without_extension}_parte{N}.pdf
    """
    directory = os.path.dirname(original_path)
    basename = os.path.splitext(os.path.basename(original_path))[0]
    return os.path.join(directory, f"{basename}_parte{part_number}.pdf")
