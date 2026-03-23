"""GUI for the PDF Splitter application using CustomTkinter."""

import os
import threading
import tkinter as tk
from tkinter import filedialog

import customtkinter as ctk
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from splitter import split_pdf, check_write_permission, SplitResult
from utils import (
    format_size,
    convert_to_bytes,
    validate_limit,
    open_folder,
    UNIT_CONFIG,
)

# Colors
BG_COLOR = "#eeebe2"
NEUTRAL = "#8e8985"
GREEN_PETROL = "#395b5c"
GREEN_DARK = "#1c5a59"
BLUE_INSTITUTIONAL = "#104064"
BLUE_PRIMARY = "#003e63"
BLUE_DARKER = "#19374f"
ERROR_COLOR = "#cc0000"
WARNING_COLOR = "#b87c00"
WHITE = "#ffffff"
FIELD_BG = "#ffffff"

FONT_FAMILY = "Segoe UI"


class PDFFileInfo:
    """Stores info about a selected PDF."""

    def __init__(self, path: str, size: int, pages: int):
        self.path = path
        self.size = size
        self.pages = pages
        self.name = os.path.basename(path)


class App(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Divisor de PDF — Ricardo Passos Advocacia")
        self.geometry("800x700")
        self.minsize(700, 600)
        self.configure(fg_color=BG_COLOR)

        self.files: list[PDFFileInfo] = []
        self._cancel_flag = False
        self._splitting = False

        self._build_ui()

    def _build_ui(self):
        # Header
        header = ctk.CTkFrame(self, fg_color=BLUE_PRIMARY, corner_radius=0, height=70)
        header.pack(fill="x")
        header.pack_propagate(False)

        header_inner = ctk.CTkFrame(header, fg_color="transparent")
        header_inner.place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(
            header_inner,
            text="Divisor de PDF",
            font=(FONT_FAMILY, 22, "bold"),
            text_color=WHITE,
        ).pack()
        ctk.CTkLabel(
            header_inner,
            text="Ricardo Passos Advocacia",
            font=(FONT_FAMILY, 12),
            text_color=WHITE,
        ).pack()

        # Main content frame
        content = ctk.CTkFrame(self, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=20, pady=15)

        # -- File selection section --
        file_section = ctk.CTkFrame(content, fg_color="transparent")
        file_section.pack(fill="x")

        ctk.CTkLabel(
            file_section,
            text="Arquivos PDF",
            font=(FONT_FAMILY, 14, "bold"),
            text_color=BLUE_DARKER,
        ).pack(anchor="w")

        btn_row = ctk.CTkFrame(file_section, fg_color="transparent")
        btn_row.pack(fill="x", pady=(5, 5))

        ctk.CTkButton(
            btn_row,
            text="Selecionar PDF(s)",
            fg_color=BLUE_PRIMARY,
            hover_color=GREEN_DARK,
            font=(FONT_FAMILY, 13, "bold"),
            command=self._select_files,
        ).pack(side="left")

        ctk.CTkButton(
            btn_row,
            text="Limpar lista",
            fg_color=GREEN_PETROL,
            hover_color=GREEN_DARK,
            font=(FONT_FAMILY, 12),
            command=self._clear_list,
        ).pack(side="left", padx=(10, 0))

        # File list
        self.file_list_frame = ctk.CTkScrollableFrame(
            content, fg_color=FIELD_BG, border_color=NEUTRAL, border_width=1, height=150
        )
        self.file_list_frame.pack(fill="x", pady=(5, 10))

        self.empty_label = ctk.CTkLabel(
            self.file_list_frame,
            text="Nenhum arquivo selecionado",
            text_color=NEUTRAL,
            font=(FONT_FAMILY, 12),
        )
        self.empty_label.pack(pady=20)

        # -- Limit configuration --
        limit_section = ctk.CTkFrame(content, fg_color="transparent")
        limit_section.pack(fill="x", pady=(5, 10))

        ctk.CTkLabel(
            limit_section,
            text="Tamanho máximo por parte",
            font=(FONT_FAMILY, 14, "bold"),
            text_color=BLUE_DARKER,
        ).pack(anchor="w")

        limit_row = ctk.CTkFrame(limit_section, fg_color="transparent")
        limit_row.pack(fill="x", pady=(5, 0))

        self.limit_var = tk.StringVar(value="25")
        self.limit_entry = ctk.CTkEntry(
            limit_row,
            textvariable=self.limit_var,
            width=100,
            fg_color=FIELD_BG,
            border_color=NEUTRAL,
            text_color=BLUE_PRIMARY,
            font=(FONT_FAMILY, 13),
        )
        self.limit_entry.pack(side="left")

        self.unit_var = tk.StringVar(value="MB")
        self.unit_dropdown = ctk.CTkOptionMenu(
            limit_row,
            values=["KB", "MB", "GB"],
            variable=self.unit_var,
            fg_color=BLUE_PRIMARY,
            button_color=BLUE_PRIMARY,
            button_hover_color=GREEN_DARK,
            dropdown_fg_color=FIELD_BG,
            dropdown_text_color=BLUE_PRIMARY,
            dropdown_hover_color=GREEN_DARK,
            font=(FONT_FAMILY, 12),
            width=70,
            command=self._on_unit_change,
        )
        self.unit_dropdown.pack(side="left", padx=(8, 0))

        self.limit_error_label = ctk.CTkLabel(
            limit_section,
            text="",
            text_color=ERROR_COLOR,
            font=(FONT_FAMILY, 11),
        )
        self.limit_error_label.pack(anchor="w", pady=(2, 0))

        # -- Split button --
        self.split_btn = ctk.CTkButton(
            content,
            text="Dividir",
            fg_color=BLUE_PRIMARY,
            hover_color=GREEN_DARK,
            font=(FONT_FAMILY, 15, "bold"),
            height=40,
            command=self._start_split,
        )
        self.split_btn.pack(fill="x", pady=(5, 10))

        # -- Progress section --
        self.progress_frame = ctk.CTkFrame(content, fg_color="transparent")
        self.progress_frame.pack(fill="x")

        self.progress_label = ctk.CTkLabel(
            self.progress_frame,
            text="",
            font=(FONT_FAMILY, 12),
            text_color=BLUE_PRIMARY,
        )
        self.progress_label.pack(anchor="w")

        self.progress_bar = ctk.CTkProgressBar(
            self.progress_frame,
            fg_color=NEUTRAL,
            progress_color=GREEN_DARK,
            height=14,
        )
        self.progress_bar.pack(fill="x", pady=(3, 5))
        self.progress_bar.set(0)
        self.progress_frame.pack_forget()

        # -- Results section --
        self.results_frame = ctk.CTkScrollableFrame(
            content, fg_color=FIELD_BG, border_color=NEUTRAL, border_width=1, height=180
        )
        # Hidden initially, shown after split

    def _select_files(self):
        if self._splitting:
            return
        paths = filedialog.askopenfilenames(
            title="Selecionar PDFs",
            filetypes=[("Arquivos PDF", "*.pdf")],
        )
        for path in paths:
            if any(f.path == path for f in self.files):
                continue
            try:
                reader = PdfReader(path)
                pages = len(reader.pages)
            except (PdfReadError, Exception):
                pages = 0  # Will be caught during split
            size = os.path.getsize(path)
            self.files.append(PDFFileInfo(path, size, pages))
        self._refresh_file_list()

    def _remove_file(self, idx: int):
        if self._splitting:
            return
        if 0 <= idx < len(self.files):
            self.files.pop(idx)
            self._refresh_file_list()

    def _clear_list(self):
        if self._splitting:
            return
        self.files.clear()
        self._refresh_file_list()

    def _refresh_file_list(self):
        for widget in self.file_list_frame.winfo_children():
            widget.destroy()

        if not self.files:
            self.empty_label = ctk.CTkLabel(
                self.file_list_frame,
                text="Nenhum arquivo selecionado",
                text_color=NEUTRAL,
                font=(FONT_FAMILY, 12),
            )
            self.empty_label.pack(pady=20)
            return

        for idx, f in enumerate(self.files):
            row = ctk.CTkFrame(self.file_list_frame, fg_color="transparent")
            row.pack(fill="x", padx=5, pady=2)

            ctk.CTkLabel(
                row,
                text=f.name,
                font=(FONT_FAMILY, 12),
                text_color=BLUE_PRIMARY,
                anchor="w",
            ).pack(side="left", fill="x", expand=True)

            info_text = f"{format_size(f.size)} • {f.pages} pág."
            ctk.CTkLabel(
                row,
                text=info_text,
                font=(FONT_FAMILY, 11),
                text_color=NEUTRAL,
            ).pack(side="left", padx=(10, 5))

            ctk.CTkButton(
                row,
                text="✕",
                width=28,
                height=28,
                fg_color=GREEN_PETROL,
                hover_color=GREEN_DARK,
                font=(FONT_FAMILY, 12),
                command=lambda i=idx: self._remove_file(i),
            ).pack(side="right")

    def _on_unit_change(self, new_unit: str):
        default = UNIT_CONFIG[new_unit]["default"]
        if new_unit == "GB":
            self.limit_var.set(str(float(default)))
        else:
            self.limit_var.set(str(default))
        self.limit_error_label.configure(text="")

    def _validate_and_get_limit(self) -> int | None:
        """Validate the limit input and return bytes, or None if invalid."""
        unit = self.unit_var.get()
        value_str = self.limit_var.get().strip()
        is_valid, error_msg, value = validate_limit(value_str, unit)

        if not is_valid:
            self.limit_error_label.configure(text=error_msg)
            return None

        self.limit_error_label.configure(text="")
        return convert_to_bytes(value, unit)

    def _start_split(self):
        if self._splitting:
            return

        if not self.files:
            self.limit_error_label.configure(text="Selecione ao menos um arquivo PDF.")
            return

        max_bytes = self._validate_and_get_limit()
        if max_bytes is None:
            return

        # Check write permissions
        for f in self.files:
            directory = os.path.dirname(f.path)
            if not check_write_permission(directory):
                self.limit_error_label.configure(
                    text=f"Sem permissão de escrita em: {directory}"
                )
                return

        self._splitting = True
        self._cancel_flag = False
        self.split_btn.configure(state="disabled", text="Dividindo...")
        self.progress_frame.pack(fill="x")
        self.progress_bar.set(0)

        # Hide old results
        self.results_frame.pack_forget()

        thread = threading.Thread(
            target=self._run_split, args=(max_bytes,), daemon=True
        )
        thread.start()

    def _run_split(self, max_bytes: int):
        results: list[SplitResult] = []
        total_files = len(self.files)

        for file_idx, file_info in enumerate(self.files):
            if self._cancel_flag:
                break

            self.after(
                0,
                lambda idx=file_idx, name=file_info.name: self._update_progress_text(
                    f"Processando ({idx + 1}/{total_files}): {name}"
                ),
            )

            def progress_cb(current, total, status):
                overall = (file_idx + current / max(total, 1)) / total_files
                self.after(0, lambda v=overall: self.progress_bar.set(v))
                self.after(
                    0,
                    lambda s=status, idx=file_idx: self._update_progress_text(
                        f"({idx + 1}/{total_files}) {file_info.name}: {s}"
                    ),
                )

            result = split_pdf(
                file_info.path,
                max_bytes,
                progress_callback=progress_cb,
                cancel_check=lambda: self._cancel_flag,
            )
            results.append(result)

        self.after(0, lambda: self._show_results(results))

    def _update_progress_text(self, text: str):
        self.progress_label.configure(text=text)

    def _show_results(self, results: list[SplitResult]):
        self._splitting = False
        self.split_btn.configure(state="normal", text="Dividir")
        self.progress_bar.set(1.0)
        self.progress_label.configure(text="Concluído!")

        # Clear old results
        for widget in self.results_frame.winfo_children():
            widget.destroy()

        self.results_frame.pack(fill="both", expand=True, pady=(10, 0))

        unit = self.unit_var.get()
        open_dirs = set()

        for r in results:
            frame = ctk.CTkFrame(self.results_frame, fg_color="transparent")
            frame.pack(fill="x", padx=5, pady=(8, 3))

            # File name header
            ctk.CTkLabel(
                frame,
                text=os.path.basename(r.original_path),
                font=(FONT_FAMILY, 13, "bold"),
                text_color=BLUE_DARKER,
                anchor="w",
            ).pack(anchor="w")

            if r.error:
                ctk.CTkLabel(
                    frame,
                    text=f"Erro: {r.error}",
                    font=(FONT_FAMILY, 11),
                    text_color=ERROR_COLOR,
                    anchor="w",
                ).pack(anchor="w", padx=(10, 0))
                continue

            if r.skipped:
                for w in r.warnings:
                    ctk.CTkLabel(
                        frame,
                        text=w.message,
                        font=(FONT_FAMILY, 11),
                        text_color=WARNING_COLOR,
                        anchor="w",
                    ).pack(anchor="w", padx=(10, 0))
                continue

            # Parts info
            ctk.CTkLabel(
                frame,
                text=f"Partes geradas: {len(r.parts)}",
                font=(FONT_FAMILY, 11),
                text_color=BLUE_PRIMARY,
                anchor="w",
            ).pack(anchor="w", padx=(10, 0))

            for i, (part_path, part_size) in enumerate(zip(r.parts, r.part_sizes)):
                ctk.CTkLabel(
                    frame,
                    text=f"  Parte {i + 1}: {format_size(part_size, unit)}",
                    font=(FONT_FAMILY, 11),
                    text_color=BLUE_PRIMARY,
                    anchor="w",
                ).pack(anchor="w", padx=(15, 0))

            for w in r.warnings:
                ctk.CTkLabel(
                    frame,
                    text=f"⚠ {w.message}",
                    font=(FONT_FAMILY, 11),
                    text_color=WARNING_COLOR,
                    anchor="w",
                    wraplength=600,
                ).pack(anchor="w", padx=(10, 0))

            if r.parts:
                open_dirs.add(os.path.dirname(r.parts[0]))

        # Open folder buttons
        if open_dirs:
            btn_frame = ctk.CTkFrame(self.results_frame, fg_color="transparent")
            btn_frame.pack(fill="x", padx=5, pady=(10, 5))
            for d in open_dirs:
                ctk.CTkButton(
                    btn_frame,
                    text=f"Abrir pasta: {os.path.basename(d) or d}",
                    fg_color=GREEN_PETROL,
                    hover_color=GREEN_DARK,
                    font=(FONT_FAMILY, 12),
                    command=lambda folder=d: open_folder(folder),
                ).pack(side="left", padx=(0, 8))

    def destroy(self):
        """Override destroy to signal cancellation."""
        self._cancel_flag = True
        super().destroy()
