"""Desktop review and apply workflow for the batch PDF organizer."""

from __future__ import annotations

import json
import threading
import tkinter as tk
from pathlib import Path
from queue import Empty, Queue
from tkinter import filedialog, messagebox, scrolledtext, simpledialog, ttk

from ui_icons import IconStore
from ui_theme import MONO_FONT, apply_ttk_theme, load_theme, save_theme, style_text_widget


class OrganizerApp:
    def __init__(self, root, organizer_factory, settings_file=None):
        self.root = root
        self.factory = organizer_factory
        self.settings_file = settings_file or Path.home() / ".pdf_organizer_settings.json"
        self.mode = load_theme()
        self.palette = apply_ttk_theme(root, self.mode)
        self.icons = IconStore()
        self.icons.apply_window_icon(root, "app-pdf-organizer")
        root.title("Organize PDFs — Chwezi PDF Suite")
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        root.geometry(f"{min(940, sw - 32)}x{min(660, sh - 80)}")
        root.minsize(min(620, sw - 32), min(480, sh - 80))
        self.source = tk.StringVar(value=str(Path.home() / "Downloads"))
        self.library = tk.StringVar()
        self.provider = tk.StringVar(value="local")
        self.key = tk.StringVar()
        self.template = tk.StringVar()
        self.content = tk.BooleanVar()
        self.status = tk.StringVar(value="Choose the source folder and destination library.")
        self.progress = tk.DoubleVar()
        self.queue = Queue()
        self.busy = False
        self.rows = {}
        self.config_widgets = []
        self._load()
        self._build()
        self.active_provider = self.provider.get()
        for var in (
            self.source,
            self.library,
            self.provider,
            self.key,
            self.template,
            self.content,
        ):
            var.trace_add("write", self._settings_changed)
        self._sync_controls()
        root.protocol("WM_DELETE_WINDOW", self._close)

    def _load(self):
        from organize_batch import DEFAULT_MODELS, saved_content_analysis_consent

        try:
            settings = json.loads(self.settings_file.read_text(encoding="utf-8"))
            self.source.set(settings.get("downloads_path") or self.source.get())
            self.library.set(settings.get("ebooks_path") or "")
            provider = settings.get("provider", "local")
            self.provider.set(provider if provider in DEFAULT_MODELS else "local")
            self.key.set(settings.get("api_key") or "")
            self.template.set(settings.get("category_template") or "")
            self.content.set(saved_content_analysis_consent(settings))
        except FileNotFoundError:
            pass
        except (AttributeError, ValueError, OSError, tk.TclError):
            self.status.set("Saved settings could not be read. Choose your folders to continue.")

    def _save(self):
        from organize_batch import CONSENT_VERSION

        settings = {
            "downloads_path": self.source.get(),
            "ebooks_path": self.library.get(),
            "provider": self.provider.get(),
            "api_key": self.key.get(),
            "category_template": self.template.get(),
            "use_content_analysis": self.content.get(),
            "consent_version": CONSENT_VERSION,
        }
        try:
            self.settings_file.write_text(json.dumps(settings, indent=2), encoding="utf-8")
        except OSError as exc:
            messagebox.showwarning("Settings", str(exc), parent=self.root)
            return
        self.status.set("Settings saved.")

    def _build(self):
        shell = ttk.Frame(self.root, style="App.TFrame", padding=16)
        shell.pack(fill="both", expand=True)
        header = ttk.Frame(shell, style="App.TFrame")
        header.pack(fill="x", pady=(0, 10))
        ttk.Label(header, text="Organize PDFs", style="Title.TLabel").pack(side="left")
        self.theme_button = ttk.Button(header, command=self._toggle_theme)
        self.theme_button.pack(side="right")
        self.tabs = ttk.Notebook(shell)
        self.tabs.pack(fill="both", expand=True)
        review = ttk.Frame(self.tabs, padding=12, style="Card.TFrame")
        settings = ttk.Frame(self.tabs, padding=14, style="Card.TFrame")
        activity = ttk.Frame(self.tabs, padding=10, style="Card.TFrame")
        for frame, text in (
            (review, "Review files"),
            (settings, "Settings"),
            (activity, "Activity"),
        ):
            self.tabs.add(frame, text=text)
        review.columnconfigure(1, weight=1)
        self._path_row(review, 0, "Source folder", self.source)
        self._path_row(review, 1, "Destination library", self.library)
        bar = ttk.Frame(review, style="Card.TFrame")
        bar.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(8, 8))
        self.preview = ttk.Button(bar, text="Preview files", command=self._preview)
        self.preview.pack(side="left")
        self.rename = ttk.Button(bar, text="Edit name…", command=self._edit)
        self.rename.pack(side="left", padx=8)
        self.change_folder = ttk.Button(
            bar, text="Edit folder…", command=lambda: self._edit("category")
        )
        self.change_folder.pack(side="left")
        self.apply = ttk.Button(bar, command=self._apply, style="Primary.TButton")
        self.apply.pack(side="right")
        grid = ttk.Frame(review)
        grid.grid(row=3, column=0, columnspan=3, sticky="nsew")
        review.rowconfigure(3, weight=1)
        grid.columnconfigure(0, weight=1)
        grid.rowconfigure(0, weight=1)
        self.tree = ttk.Treeview(
            grid,
            columns=("source", "name", "category"),
            show="headings",
            selectmode="extended",
            height=7,
        )
        for col, title in (
            ("source", "Original file"),
            ("name", "Destination name"),
            ("category", "Category folder"),
        ):
            self.tree.heading(col, text=title, anchor="w")
            self.tree.column(col, width=205, minwidth=120)
        self.tree.grid(row=0, column=0, sticky="nsew")
        for orientation, axis in (("horizontal", "x"), ("vertical", "y")):
            scroll = ttk.Scrollbar(
                grid, orient=orientation, command=getattr(self.tree, axis + "view")
            )
            self.tree.configure(**{axis + "scrollcommand": scroll.set})
            if axis == "x":
                scroll.grid(row=1, column=0, sticky="ew")
            else:
                scroll.grid(row=0, column=1, sticky="ns")
        self.tree.bind("<<TreeviewSelect>>", lambda _event: self._selection_changed())
        self.tree.bind("<F2>", lambda _event: self._edit())
        self.tree.bind("<F3>", lambda _event: self._edit("category"))
        self.tree.bind("<Control-a>", self._select_all)
        self.tree.bind("<Double-Button-1>", self._double_click)
        settings.columnconfigure(1, weight=1)
        ttk.Label(settings, text="Categorize with", style="Card.TLabel").grid(
            row=0,
            column=0,
            sticky="w",
        )
        box = ttk.Combobox(
            settings,
            textvariable=self.provider,
            state="readonly",
            values=("local", "deepseek", "gemini", "anthropic"),
        )
        box.grid(row=0, column=1, sticky="w", padx=8, pady=5)
        self.config_widgets.append((box, "readonly"))
        self.provider_hint = ttk.Label(settings, style="Muted.TLabel", wraplength=410)
        self.provider_hint.grid(row=1, column=1, columnspan=2, sticky="w", padx=8)
        ttk.Label(settings, text="Provider API key", style="Card.TLabel").grid(
            row=2,
            column=0,
            sticky="w",
        )
        self.key_entry = ttk.Entry(settings, textvariable=self.key, show="*")
        self.key_entry.grid(row=2, column=1, sticky="ew", padx=8, pady=8)
        self.key_button = ttk.Button(settings, text="Show key", command=self._toggle_key)
        self.key_button.grid(row=2, column=2)
        self.content_option = ttk.Checkbutton(
            settings, variable=self.content, style="Card.TCheckbutton"
        )
        self.content_option.grid(row=3, column=0, columnspan=3, sticky="w")
        self._path_row(settings, 4, "Category template", self.template, template=True)
        ttk.Button(settings, text="Save settings", command=self._save).grid(
            row=5,
            column=0,
            sticky="w",
            pady=8,
        )
        ttk.Label(
            settings,
            text="Saving settings remembers the provider key on this computer.",
            style="Muted.TLabel",
            wraplength=400,
        ).grid(row=5, column=1, sticky="w")
        self.log = scrolledtext.ScrolledText(
            activity, height=5, font=(MONO_FONT, 10), wrap="word", state="disabled"
        )
        self.log.pack(fill="both", expand=True)
        ttk.Button(activity, text="View library log", command=self._view_log).pack(
            anchor="w", pady=4
        )
        ttk.Progressbar(shell, variable=self.progress, maximum=100).pack(fill="x", pady=(10, 4))
        ttk.Label(shell, textvariable=self.status, style="Subtitle.TLabel", wraplength=570).pack(
            anchor="w"
        )
        self._refresh_theme()

    def _path_row(self, frame, row, label, variable, template=False):
        ttk.Label(frame, text=label, style="Card.TLabel").grid(row=row, column=0, sticky="w")
        entry = ttk.Entry(frame, textvariable=variable)
        entry.grid(row=row, column=1, sticky="ew", padx=8, pady=3)

        def browse():
            if template:
                path = filedialog.askopenfilename(
                    parent=self.root, title=label, filetypes=[("JSON templates", "*.json")]
                )
            else:
                path = filedialog.askdirectory(parent=self.root, title=label)
            if path:
                variable.set(path)

        button = ttk.Button(frame, text="Browse…", command=browse)
        button.grid(row=row, column=2)
        self.config_widgets.extend([(entry, "normal"), (button, "normal")])

    def _toggle_key(self):
        reveal = bool(self.key_entry.cget("show"))
        self.key_entry.configure(show="" if reveal else "*")
        self.key_button.configure(text="Hide key" if reveal else "Show key")

    def _toggle_theme(self):
        self.mode = "light" if self.mode == "dark" else "dark"
        self.palette = apply_ttk_theme(self.root, self.mode)
        self._refresh_theme()
        save_theme(self.mode)

    def _refresh_theme(self):
        style_text_widget(self.log, self.palette)
        self.theme_button.configure(text="Light mode" if self.mode == "dark" else "Dark mode")

    def _settings_changed(self, *_):
        if self.provider.get() != self.active_provider:
            self.active_provider = self.provider.get()
            self.key.set("")
            self.content.set(False)
        if self.rows:
            self._clear_rows()
            self.status.set("Settings changed. Preview files again.")
        self._sync_controls()

    def _clear_rows(self):
        self.tree.delete(*self.tree.get_children())
        self.rows.clear()

    def _selection_changed(self):
        count = len(self.tree.selection())
        self.apply.configure(
            text=f"Move selected ({count})",
            state="normal" if count and not self.busy else "disabled",
        )
        for button in (self.rename, self.change_folder):
            button.configure(state="normal" if count == 1 and not self.busy else "disabled")

    def _sync_controls(self):
        for widget, enabled in self.config_widgets:
            widget.configure(state="disabled" if self.busy else enabled)
        local = self.provider.get() == "local"
        for widget in (self.key_entry, self.key_button):
            widget.configure(state="disabled" if self.busy or local else "normal")
        self.content_option.configure(
            text=(
                "Read opening pages for unclear filenames"
                if local
                else "Send opening text of unclear PDFs to the provider"
            ),
            state="disabled" if self.busy else "normal",
        )
        self.provider_hint.configure(
            text="Names and documents stay on this computer."
            if local
            else "Filenames, titles and authors are sent to this provider."
        )
        self.preview.configure(state="disabled" if self.busy else "normal")
        self._selection_changed()

    def _select_all(self, _event):
        self.tree.selection_set(self.tree.get_children())
        return "break"

    def _double_click(self, event):
        if self.tree.identify_row(event.y):
            self._edit("category" if self.tree.identify_column(event.x) == "#3" else "name")

    def _edit(self, column="name"):
        from organize_batch import safe_category_path, safe_pdf_filename

        selected = self.tree.selection()
        if self.busy or len(selected) != 1:
            return
        row = self.rows[selected[0]]
        editing_folder = column == "category"
        value = simpledialog.askstring(
            "Edit category folder" if editing_folder else "Edit destination name",
            "Folder inside the library (e.g. History/Africa)" if editing_folder else "Save PDF as",
            initialvalue=self.tree.set(selected[0], column),
            parent=self.root,
        )
        if value and value.strip():
            if editing_folder:
                row["category"] = safe_category_path(value).as_posix()
                self.tree.set(selected[0], column, row["category"])
            else:
                row["rename_to"] = safe_pdf_filename(value, row["filename"])
                self.tree.set(selected[0], column, row["rename_to"])

    def _options(self):
        return {
            "downloads_folder": self.source.get().strip(),
            "ebooks_folder": self.library.get().strip(),
            "provider": self.provider.get(),
            "api_key": self.key.get().strip(),
            "category_template": self.template.get().strip() or None,
            "use_content_analysis": self.content.get(),
        }

    def _preview(self):
        if self.busy:
            return
        options = self._options()
        if not options["downloads_folder"] or not Path(options["downloads_folder"]).is_dir():
            messagebox.showerror(
                "Source folder", "Choose an existing source folder.", parent=self.root
            )
            return
        if not options["ebooks_folder"]:
            messagebox.showerror(
                "Destination library", "Choose a library folder.", parent=self.root
            )
            return
        if options["provider"] != "local" and not options["api_key"]:
            self.tabs.select(1)
            self.key_entry.focus_set()
            self.status.set("Enter a provider key or choose local categorization.")
            return
        self._clear_rows()
        self._start(options, None)

    def _apply(self):
        selection = [self.rows[item] for item in self.tree.selection()]
        if self.busy or not selection:
            return
        if messagebox.askyesno(
            "Move reviewed files",
            f"Move {len(selection)} selected PDF(s) into {self.library.get()}?",
            parent=self.root,
        ):
            self._start(self._options(), selection)

    def _start(self, options, selected):
        if selected is not None:
            options = {**options, "provider": "local", "api_key": ""}
        self.busy = True
        self._sync_controls()
        self.progress.set(0)
        self.status.set("Preparing preview…" if selected is None else "Moving selected files…")
        threading.Thread(target=self._process, args=(options, selected), daemon=True).start()
        self.root.after(40, self._drain)

    def _process(self, options, selected):
        def report(current, total, message):
            self.queue.put(("progress", (current, total, message)))

        try:
            with self.factory(
                **options,
                dry_run=selected is None,
                logger=lambda line: self.queue.put(("log", line)),
                progress_callback=report,
            ) as organizer:
                if selected is None:
                    self.queue.put(("preview", organizer.organize_pdfs()))
                else:
                    organizer.apply_results(selected)
                    self.queue.put(("applied", (selected, organizer.summary)))
        except Exception as exc:
            self.queue.put(("error", str(exc)))

    def _drain(self):
        from organize_batch import safe_category_path, safe_pdf_filename

        try:
            for _ in range(200):
                kind, data = self.queue.get_nowait()
                if kind == "log":
                    self._append_log(data)
                elif kind == "progress":
                    current, total, message = data
                    self.progress.set(100 * current / max(total, 1))
                    self.status.set(message)
                elif kind == "preview":
                    for row in data:
                        source = Path(row["source"]).relative_to(Path(self.source.get().strip()))
                        name = safe_pdf_filename(
                            row.get("rename_to") or row["filename"], row["filename"]
                        )
                        item = self.tree.insert(
                            "",
                            "end",
                            values=(str(source), name, str(safe_category_path(row["category"]))),
                        )
                        self.rows[item] = row
                    self.tree.selection_set(self.tree.get_children())
                    self._finish(
                        f"{len(data)} PDFs ready. Select rows to move or edit a destination."
                        if data
                        else "No PDFs found. Choose another source folder."
                    )
                elif kind == "applied":
                    selected, summary = data
                    failed = {row["source"] for row in summary.get("failed", [])}
                    moved = {row["source"] for row in selected} - failed
                    for item, row in list(self.rows.items()):
                        if row["source"] in moved:
                            self.tree.delete(item)
                            del self.rows[item]
                    status = f"Moved {len(moved)} PDF(s)."
                    if failed:
                        status += f" {len(failed)} failed. See Activity for details."
                    self._finish(status)
                elif kind == "error":
                    self._append_log(data)
                    self._clear_rows()
                    self._finish(f"Could not finish. {data}", success=False)
        except Empty:
            pass
        if self.busy:
            self.root.after(40, self._drain)

    def _finish(self, message, success=True):
        self.busy = False
        self.progress.set(100 if success else 0)
        self.status.set(message)
        self._sync_controls()

    def _append_log(self, line):
        self.log.configure(state="normal")
        self.log.insert("end", line + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _view_log(self):
        if not self.library.get().strip():
            self.status.set("Choose a destination library to view its log.")
            return
        try:
            path = Path(self.library.get().strip()) / "organization_log.json"
            self._append_log(path.read_text(encoding="utf-8"))
        except OSError as exc:
            self.status.set(f"Could not open library log. {exc}")

    def _close(self):
        if self.busy:
            self.status.set("Wait for the current operation to finish before closing.")
        else:
            self.root.destroy()
