#!/usr/bin/env python3
"""Desktop workspace for the source and installed Chwezi document tools."""

from __future__ import annotations

import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from ui_icons import IconStore
from ui_theme import BODY_FONT, apply_ttk_theme, load_theme, save_theme
from window_geometry import centered_geometry

SOURCE_DIR = Path(__file__).resolve().parent

TOOLS = [
    {
        "title": "Organize PDFs",
        "description": "Review filenames and categories before moving PDFs to your library.",
        "action": "Open organizer",
        "icon": "app-pdf-organizer",
        "script": "organize_batch.py",
        "executable": "ChweziOrganizer",
        "args": [],
    },
    {
        "title": "Sign PDFs",
        "description": "Place a signature image on selected pages of a file or a folder of PDFs.",
        "action": "Open signer",
        "icon": "app-pdf-signer",
        "script": "pdf_signature.py",
        "executable": "ChweziSigner",
        "args": [],
    },
    {
        "title": "Convert to Markdown",
        "description": "Extract structured text from PDF, Word, EPUB and PowerPoint documents.",
        "action": "Open converter",
        "icon": "app-documents-to-markdown",
        "script": "documents_to_markdown.py",
        "executable": "ChweziMarkdown",
        "args": ["--gui"],
    },
]


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def installed_directory() -> Path:
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return SOURCE_DIR


def command_for(tool: dict) -> list[str]:
    if is_frozen():
        suffix = ".exe" if sys.platform == "win32" else ""
        target = installed_directory() / f"{tool['executable']}{suffix}"
        return [str(target), *tool["args"]]
    return [sys.executable, str(SOURCE_DIR / tool["script"]), *tool["args"]]


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.withdraw()
        self.title("Chwezi PDF Suite")
        self.icons = IconStore()
        self.icons.apply_window_icon(self, "app-chwezi-document-suite")
        self.mode = load_theme()
        self.buttons = []
        self.marks = []
        self.processes = {}
        self.status = tk.StringVar(value="Choose a tool to begin.")
        self._apply_theme()

        workspace = ttk.Frame(self, style="App.TFrame", padding=(24, 18))
        workspace.pack(fill="both", expand=True)
        workspace.columnconfigure(0, weight=1)
        header = ttk.Frame(workspace, style="App.TFrame")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        ttk.Label(header, text="Chwezi PDF Suite", style="Title.TLabel").pack(side="left")
        self.theme = ttk.Button(header, command=self._toggle_theme)
        self.theme.pack(side="right")
        self._update_theme_label()

        for index, tool in enumerate(TOOLS):
            card = ttk.Frame(workspace, style="Card.TFrame", padding=(16, 10))
            card.grid(row=index + 1, column=0, sticky="nsew", pady=3)
            workspace.rowconfigure(index + 1, weight=1)
            card.columnconfigure(1, weight=1)
            card.rowconfigure(0, weight=1)
            mark = ttk.Label(card, style="Card.TLabel")
            mark.grid(row=0, column=0, padx=(0, 16))
            self.marks.append(mark)

            copy = ttk.Frame(card, style="Card.TFrame")
            copy.grid(row=0, column=1, sticky="ew")
            ttk.Label(copy, text=tool["title"], style="Tool.TLabel").pack(anchor="w")
            hint = ttk.Label(copy, text=tool["description"], style="Muted.TLabel", wraplength=340)
            hint.pack(anchor="w", pady=(3, 0))
            copy.bind(
                "<Configure>",
                lambda event, label=hint: label.configure(wraplength=max(80, event.width - 4)),
            )
            button = ttk.Button(
                card, text=tool["action"], width=15, command=lambda i=index: self._launch(i)
            )
            button.grid(row=0, column=2, padx=(12, 0))
            self.buttons.append(button)
        self._set_icons()
        ttk.Label(workspace, textvariable=self.status, style="Subtitle.TLabel").grid(
            row=len(TOOLS) + 1, column=0, sticky="w", pady=(12, 0)
        )

        self.update_idletasks()
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        width = min(816, sw - 24)
        height = min(max(420, self.winfo_reqheight()), sh - 72)
        self.minsize(min(520, width), min(390, height))
        self.geometry(centered_geometry(width, height, sw, sh))
        self.deiconify()
        self.buttons[0].focus_set()

    def _apply_theme(self):
        palette = apply_ttk_theme(self, self.mode)
        ttk.Style(self).configure(
            "Tool.TLabel",
            background=palette.surface_raised,
            foreground=palette.text_primary,
            font=(BODY_FONT, 13, "bold"),
        )

    def _set_icons(self):
        for mark, tool in zip(self.marks, TOOLS, strict=True):
            mark.configure(image=self.icons.tk("apps", tool["icon"], 42, self.mode) or "")

    def _update_theme_label(self):
        self.theme.configure(text="Light mode" if self.mode == "dark" else "Dark mode")

    def _toggle_theme(self):
        self.mode = "light" if self.mode == "dark" else "dark"
        self._apply_theme()
        self._set_icons()
        self._update_theme_label()
        save_theme(self.mode)

    def _launch(self, index):
        if index in self.processes:
            return
        tool = TOOLS[index]
        try:
            process = subprocess.Popen(  # noqa: S603 - the command is a declared suite tool.
                command_for(tool),
                cwd=installed_directory(),
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
            )
        except OSError as exc:
            messagebox.showerror("Could not open tool", str(exc), parent=self)
            return
        self.processes[index] = process
        self.buttons[index].configure(text="Open", state="disabled")
        self.status.set(f"{tool['title']} opened in a separate window.")
        self.after(500, self._poll, index)

    def _poll(self, index):
        code = self.processes[index].poll()
        if code is None:
            self.after(500, self._poll, index)
            return
        del self.processes[index]
        tool = TOOLS[index]
        self.buttons[index].configure(text=tool["action"], state="normal")
        self.status.set(
            f"{tool['title']} closed."
            if code == 0
            else f"{tool['title']} exited with code {code}. Open it again to retry."
        )


if __name__ == "__main__":
    App().mainloop()
