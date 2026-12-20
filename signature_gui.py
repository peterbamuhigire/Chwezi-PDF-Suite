"""The themed desktop interface for visual PDF signing."""

from __future__ import annotations

import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import TYPE_CHECKING, Any, ClassVar

from PIL import Image, ImageTk

from signature_placement import A4_HEIGHT, A4_WIDTH, fit_signature, from_corner
from ui_icons import IconStore
from ui_theme import (
    BODY_FONT,
    MONO_FONT,
    apply_ttk_theme,
    load_theme,
    save_theme,
    style_text_widget,
)
from window_geometry import centered_geometry

if TYPE_CHECKING:
    from pdf_signature import PDFSignature


class SignatureApp:
    POSITIONS: ClassVar[tuple[tuple[str, str, int, int], ...]] = (
        ("NW", "top-left", 0, 0),
        ("NE", "top-right", 0, 1),
        ("SW", "bottom-left", 1, 0),
        ("SE", "bottom-right", 1, 1),
    )

    def __init__(self, root: tk.Tk, signature_factory: type[PDFSignature]):
        self.root = root
        self.signature_factory = signature_factory
        self.icons = IconStore()
        self._icon_targets: list[tuple[Any, str, str, int, str]] = []
        self.icons.apply_window_icon(root, "app-pdf-signer")
        self.root.title("PDF Signer · Chwezi PDF Suite")
        # Keep the primary signing action and activity log reachable on a
        # 1366x768 desktop while allowing larger windows to breathe.
        self.root.minsize(900, 680)
        self.theme = load_theme()
        self.palette = apply_ttk_theme(root, self.theme)

        self.sig_path = tk.StringVar()
        self.input_path = tk.StringVar()
        self.output_path = tk.StringVar()
        self.batch_mode = tk.BooleanVar(value=False)
        self.pages_var = tk.StringVar(value="all")
        self.range_var = tk.StringVar()
        self.skip_var = tk.StringVar(value="")
        self.position = tk.StringVar(value="bottom-left")
        self.scale = tk.DoubleVar(value=25)
        self.x_offset = tk.DoubleVar(value=0.5)
        self.y_offset = tk.DoubleVar(value=0.5)
        self.opacity = tk.DoubleVar(value=100)
        self.rotation = tk.IntVar(value=0)
        self.landscape = tk.BooleanVar(value=False)
        self._thumbnail = None
        self._margin_controls = []
        self._pos_buttons: dict[str, tk.Button] = {}
        self._signing = False
        self.sign_button = None

        self._build()
        self._apply_theme()
        self._update_preview()

    def _build(self) -> None:
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main = ttk.Frame(self.root, padding=24, style="App.TFrame")
        main.grid(row=0, column=0, sticky="nsew")
        main.columnconfigure(0, weight=3)
        main.columnconfigure(1, weight=2)
        main.rowconfigure(1, weight=1)

        header = ttk.Frame(main, style="App.TFrame")
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 18))
        header.columnconfigure(0, weight=1)
        title_label = ttk.Label(header, text="PDF Signer", style="Title.TLabel")
        title_label.grid(row=0, column=0, sticky="w")
        self._bind_icon(title_label, "apps", "app-pdf-signer", 30)
        ttk.Label(
            header,
            text="Place a visual signature precisely, without sending the document online.",
            style="Subtitle.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(4, 0))
        self.theme_btn = ttk.Button(header, command=self._toggle_theme)
        self.theme_btn.grid(row=0, column=1, rowspan=2, sticky="e")

        notebook = ttk.Notebook(main)
        notebook.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(0, 10))
        files_tab = ttk.Frame(notebook, padding=12, style="App.TFrame")
        placement_tab = ttk.Frame(notebook, padding=12, style="App.TFrame")
        activity_tab = ttk.Frame(notebook, padding=12, style="App.TFrame")
        notebook.add(files_tab, text="Files")
        notebook.add(placement_tab, text="Placement")
        notebook.add(activity_tab, text="Activity")
        self.notebook = notebook

        files = ttk.LabelFrame(files_tab, text="Files", style="Card.TLabelframe")
        files.pack(fill="x", expand=False)
        files.columnconfigure(1, weight=1)
        self._file_row(
            files,
            0,
            "Signature PNG",
            self.sig_path,
            self._browse_signature,
            ("actions", "image-up"),
        )
        self._file_row(
            files,
            1,
            "PDF or folder",
            self.input_path,
            self._browse_input,
            ("navigation", "folder-open"),
        )
        self._file_row(
            files,
            2,
            "Save signed copy",
            self.output_path,
            self._browse_output,
            ("actions", "folder-down"),
        )
        batch_check = ttk.Checkbutton(
            files,
            text="Batch mode · sign every PDF in the selected folder",
            variable=self.batch_mode,
            command=self._on_batch_toggle,
            style="Card.TCheckbutton",
        )
        batch_check.grid(row=3, column=0, columnspan=3, sticky="w", pady=(6, 0))
        self._bind_icon(batch_check, "actions", "copy", 16)

        placement_tab.columnconfigure(0, weight=1)
        placement_tab.columnconfigure(1, weight=0)
        placement_tab.rowconfigure(0, weight=1)
        config = ttk.LabelFrame(placement_tab, text="Placement", style="Card.TLabelframe")
        config.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        config.columnconfigure(1, weight=1)

        pages_label = ttk.Label(config, text="Pages", style="Card.TLabel")
        pages_label.grid(row=0, column=0, sticky="w")
        self._bind_icon(pages_label, "actions", "layers", 16)
        pages = ttk.Combobox(
            config,
            textvariable=self.pages_var,
            state="readonly",
            values=["all", "first", "last", "odd", "even", "Sign only"],
            width=12,
        )
        pages.grid(row=0, column=1, sticky="w", padx=8)
        pages.bind("<<ComboboxSelected>>", self._on_pages_change)
        ttk.Label(config, text="Sign only", style="Card.TLabel").grid(row=1, column=0, sticky="w")
        self._range_entry = ttk.Entry(config, textvariable=self.range_var)
        self._range_entry.grid(row=1, column=1, sticky="ew", padx=8, pady=3)
        self.range_var.trace_add("write", self._on_only_change)
        ttk.Label(config, text="3 or 1,5,9-12", style="Muted.TLabel").grid(
            row=1, column=2, sticky="w"
        )

        exempt_label = ttk.Label(config, text="Skip pages", style="Card.TLabel")
        exempt_label.grid(row=2, column=0, sticky="w", pady=3)
        self._bind_icon(exempt_label, "actions", "file-minus", 16)
        self._skip_entry = ttk.Entry(config, textvariable=self.skip_var)
        self._skip_entry.grid(row=2, column=1, sticky="ew", padx=8)
        ttk.Label(config, text="Always skipped", style="Muted.TLabel").grid(
            row=2, column=2, sticky="w"
        )

        ttk.Label(config, text="Position", style="Card.TLabel").grid(
            row=3, column=0, sticky="nw", pady=(10, 2)
        )
        positions = ttk.Frame(config, style="Card.TFrame")
        positions.grid(row=3, column=1, columnspan=2, sticky="w", padx=8, pady=(8, 4))
        for _code, position, row, column in self.POSITIONS:
            button = tk.Button(
                positions,
                text=position.replace("-", " ").title(),
                # Tk interprets width/height as pixels once an image is attached.
                width=145,
                height=30,
                relief="flat",
                font=(BODY_FONT, 8, "bold"),
                cursor="hand2",
                command=lambda value=position: self._select_position(value),
            )
            button.grid(row=row, column=column, padx=3, pady=3)
            self._pos_buttons[position] = button
            direction = position.replace("top", "up").replace("bottom", "down")
            self._bind_icon(button, "actions", f"move-{direction}", 15)

        sliders = [
            ("Size · % of A4 width", self.scale, 10, 100, 1, "expand"),
            (
                "Horizontal margin · inches",
                self.x_offset,
                0,
                A4_WIDTH / 72,
                0.01,
                "move-horizontal",
            ),
            ("Vertical margin · inches", self.y_offset, 0, A4_HEIGHT / 72, 0.01, "move-vertical"),
            ("Opacity · %", self.opacity, 10, 100, 1, "blend"),
            ("Rotation · degrees", self.rotation, 0, 360, 1, "rotate-cw"),
        ]
        for row, (label, variable, low, high, resolution, icon_name) in enumerate(sliders, start=5):
            slider_label = ttk.Label(config, text=label, style="Card.TLabel")
            slider_label.grid(row=row, column=0, sticky="w", pady=3)
            self._bind_icon(slider_label, "actions", icon_name, 15)
            value_label = ttk.Label(config, width=5, anchor="e", style="Card.TLabel")
            value_label.grid(row=row, column=2, padx=(4, 0))
            scale = ttk.Scale(
                config,
                from_=low,
                to=high,
                variable=variable,
                orient="horizontal",
            )
            scale.grid(row=row, column=1, sticky="ew", padx=8)
            if resolution < 1:
                self._margin_controls.append((scale, variable, value_label))
                for key, delta in (("Left", -resolution), ("Right", resolution)):
                    scale.bind(
                        f"<{key}>",
                        lambda event, step=delta: self._nudge_margin(event.widget, step),
                    )
            else:
                value_label.configure(text=str(round(variable.get())))
                variable.trace_add(
                    "write",
                    lambda *_, var=variable, label=value_label: label.configure(
                        text=str(round(var.get()))
                    ),
                )

        preview = ttk.LabelFrame(placement_tab, text="A4 preview", style="Card.TLabelframe")
        preview.grid(row=0, column=1, sticky="nsew")
        ttk.Checkbutton(
            preview, text="Landscape preview", variable=self.landscape, style="Card.TCheckbutton"
        ).pack(anchor="w", pady=(0, 4))
        self.canvas = tk.Canvas(
            preview, width=260, height=210, highlightthickness=1, cursor="crosshair"
        )
        self.canvas.pack(fill="both", expand=True)
        ttk.Label(preview, text="Click or drag to place the signature.", style="Card.TLabel").pack(
            pady=(4, 0)
        )
        self.canvas.bind("<Configure>", lambda _: self._update_preview())
        self.canvas.bind("<Button-1>", self._place_signature)
        self.canvas.bind("<B1-Motion>", self._place_signature)
        self.sig_path.trace_add("write", self._load_thumbnail)

        for variable in (
            self.position,
            self.scale,
            self.x_offset,
            self.y_offset,
            self.opacity,
            self.rotation,
            self.landscape,
        ):
            variable.trace_add("write", lambda *_: self._update_preview())

        actions = ttk.Frame(main, style="App.TFrame")
        actions.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        sign_button = ttk.Button(
            actions,
            text="Sign selected PDF files",
            command=self._sign,
            style="Primary.TButton",
        )
        self.sign_button = sign_button
        sign_button.pack(side="left")
        self._bind_icon(sign_button, "actions", "pen-line", 17)
        ttk.Label(
            actions,
            text="A new file is created; the original is not overwritten.",
            style="Subtitle.TLabel",
        ).pack(side="left", padx=(14, 0))

        activity = ttk.LabelFrame(activity_tab, text="Activity", style="Card.TLabelframe")
        activity.pack(fill="both", expand=True)
        activity.columnconfigure(0, weight=1)
        self.log = tk.Text(
            activity,
            height=3,
            state="disabled",
            font=(MONO_FONT, 9),
            padx=12,
            pady=10,
            wrap="word",
        )
        self.log.grid(row=0, column=0, sticky="nsew")

    def _file_row(self, parent, row, label, variable, command, icon) -> None:
        ttk.Label(parent, text=label, style="Card.TLabel").grid(
            row=row, column=0, sticky="w", padx=(0, 12), pady=5
        )
        ttk.Entry(parent, textvariable=variable).grid(
            row=row, column=1, sticky="ew", padx=(0, 8), pady=5
        )
        button = ttk.Button(parent, text="Browse…", command=command)
        button.grid(row=row, column=2, pady=5)
        self._bind_icon(button, icon[0], icon[1], 15)

    def _bind_icon(
        self,
        widget: Any,
        group: str,
        name: str,
        size: int,
        compound: str = "left",
    ) -> None:
        self._icon_targets.append((widget, group, name, size, compound))

    def _apply_icons(self) -> None:
        for widget, group, name, size, compound in self._icon_targets:
            image = self.icons.tk(group, name, size, self.theme)
            if image is not None:
                widget.configure(image=image, compound=compound)
        theme_name = "sun" if self.theme == "dark" else "moon"
        theme_icon = self.icons.tk("navigation", theme_name, 15, self.theme)
        if theme_icon is not None:
            self.theme_btn.configure(image=theme_icon, compound="left")

    def _apply_theme(self) -> None:
        self.palette = apply_ttk_theme(self.root, self.theme)
        style_text_widget(self.log, self.palette)
        self.canvas.configure(
            bg=self.palette.surface_sunken,
            highlightbackground=self.palette.border,
            highlightcolor=self.palette.focus,
        )
        self.theme_btn.configure(text="Light mode" if self.theme == "dark" else "Dark mode")
        self._apply_icons()
        self._select_position(self.position.get())
        self._update_preview()

    def _toggle_theme(self) -> None:
        self.theme = "light" if self.theme == "dark" else "dark"
        save_theme(self.theme)
        self._apply_theme()

    def _browse_signature(self) -> None:
        selected = filedialog.askopenfilename(
            title="Select signature PNG", filetypes=[("PNG image", "*.png")]
        )
        if selected:
            self.sig_path.set(selected)

    def _browse_input(self) -> None:
        if self.batch_mode.get():
            selected = filedialog.askdirectory(title="Select folder of PDFs")
        else:
            selected = filedialog.askopenfilename(title="Select PDF", filetypes=[("PDF", "*.pdf")])
        if selected:
            self.input_path.set(selected)
            self._auto_output(selected)

    def _browse_output(self) -> None:
        if self.batch_mode.get():
            selected = filedialog.askdirectory(title="Select output folder")
        else:
            selected = filedialog.asksaveasfilename(
                title="Save signed PDF as",
                defaultextension=".pdf",
                filetypes=[("PDF", "*.pdf")],
            )
        if selected:
            self.output_path.set(selected)

    def _auto_output(self, input_value: str) -> None:
        source = Path(input_value)
        if self.batch_mode.get():
            self.output_path.set(str(source / "signed"))
        else:
            self.output_path.set(str(source.parent / f"{source.stem}_signed.pdf"))

    def _on_batch_toggle(self) -> None:
        if self.input_path.get():
            self._auto_output(self.input_path.get())

    def _on_only_change(self, *_args) -> None:
        if self.range_var.get():
            self.pages_var.set("Sign only")

    def _on_pages_change(self, _event=None) -> None:
        if self.pages_var.get() == "Sign only":
            self._range_entry.focus_set()
        else:
            self.range_var.set("")

    def _select_position(self, position: str) -> None:
        self.position.set(position)
        for value, button in self._pos_buttons.items():
            selected = value == position
            button.configure(
                bg=self.palette.accent if selected else self.palette.surface_sunken,
                activebackground=(
                    self.palette.accent_hover if selected else self.palette.surface_hover
                ),
                fg=self.palette.accent_text if selected else self.palette.text_primary,
                activeforeground=(
                    self.palette.accent_text if selected else self.palette.text_primary
                ),
                highlightthickness=1,
                highlightbackground=(self.palette.accent if selected else self.palette.border),
            )

    @staticmethod
    def _nudge_margin(slider, step) -> str:
        slider.set(min(float(slider["to"]), max(0, slider.get() + step)))
        return "break"

    def _load_thumbnail(self, *_args) -> None:
        self._thumbnail = None
        try:
            with Image.open(self.sig_path.get().strip(), formats=["PNG"]) as image:
                self._image_ratio = image.height / image.width
                image.thumbnail((800, 800))
                self._thumbnail = image.convert("RGBA")
        except (OSError, ValueError, Image.DecompressionBombError):
            # A path being typed may be incomplete. Signing validates the full image.
            pass
        self._update_preview()

    def _place_signature(self, event) -> None:
        # The pointer marks the centre. Convert back to distances from the chosen corner.
        left, top, ppi, page_w, page_h, box_w, box_h = self._preview_geometry
        if event.type == tk.EventType.ButtonPress and not (
            left <= event.x <= left + page_w and top <= event.y <= top + page_h
        ):
            return
        x, y = event.x - left, event.y - top
        position = self.position.get()
        if position.endswith("right"):
            x = page_w - x
        if position.startswith("bottom"):
            y = page_h - y
        self.x_offset.set(max(0, (x - box_w / 2) / ppi))
        self.y_offset.set(max(0, (y - box_h / 2) / ppi))

    def _update_preview(self) -> None:
        canvas = self.canvas
        canvas.delete("all")
        width, height = max(30, canvas.winfo_width()), max(30, canvas.winfo_height())
        sheet_w, sheet_h = (A4_HEIGHT, A4_WIDTH) if self.landscape.get() else (A4_WIDTH, A4_HEIGHT)
        zoom = min((width - 24) / sheet_w, (height - 24) / sheet_h)
        page_w, page_h = sheet_w * zoom, sheet_h * zoom
        left, top = (width - page_w) / 2, (height - page_h) / 2
        canvas.create_rectangle(
            left,
            top,
            left + page_w,
            top + page_h,
            fill="white",
            outline=self.palette.border,
            width=2,
        )

        ppi = 72 * zoom
        requested = A4_WIDTH * zoom * self.scale.get() / 100
        ratio = self._image_ratio if self._thumbnail is not None else 0.4
        rotation = self.rotation.get()
        sig_w, sig_h, box_w, box_h = fit_signature(
            page_w, page_h, requested, requested * ratio, rotation
        )
        self._preview_geometry = left, top, ppi, page_w, page_h, box_w, box_h
        max_x, max_y = max(0, page_w - box_w), max(0, page_h - box_h)
        for (slider, variable, label), travel in zip(
            self._margin_controls, (max_x, max_y), strict=True
        ):
            limit = travel / ppi
            slider.configure(to=limit)
            if variable.get() > limit:
                variable.set(limit)
            label.configure(text=f"{variable.get():.2f}")

        x, y = from_corner(
            self.position.get(), max_x, max_y, self.x_offset.get() * ppi, self.y_offset.get() * ppi
        )
        cx, cy = left + x + box_w / 2, top + page_h - y - box_h / 2
        image = self._thumbnail or Image.new("RGBA", (1, 1), self.palette.accent)
        image = image.resize((max(1, round(sig_w)), max(1, round(sig_h))), Image.Resampling.LANCZOS)
        opacity = self.opacity.get() / 100
        image.putalpha(image.getchannel("A").point(lambda alpha: round(alpha * opacity)))
        if rotation:
            image = image.rotate(rotation, expand=True, resample=Image.Resampling.BICUBIC)
        self._preview_image = ImageTk.PhotoImage(image, master=canvas)
        canvas.create_image(cx, cy, image=self._preview_image)

    def _write_log(self, message: str) -> None:
        def append() -> None:
            self.log.configure(state="normal")
            self.log.insert("end", message + "\n")
            self.log.see("end")
            self.log.configure(state="disabled")

        self.root.after(0, append)

    def _sign(self) -> None:
        if self._signing:
            return
        signature = self.sig_path.get().strip()
        source = self.input_path.get().strip()
        output = self.output_path.get().strip()
        pages = self.pages_var.get()
        skip_pages = self.skip_var.get().strip()
        field = self._range_entry
        try:
            if pages == "Sign only":
                pages = self.range_var.get().strip()
                self.signature_factory.parse_page_list(pages)
            field = self._skip_entry
            if skip_pages:
                self.signature_factory.parse_page_list(skip_pages)
        except ValueError as error:
            self.notebook.select(1)
            messagebox.showerror("Check page numbers", str(error))
            field.focus_set()
            return

        if not signature:
            messagebox.showerror("Signature needed", "Select a PNG signature image first.")
            return
        if not source:
            messagebox.showerror("PDF needed", "Select an input PDF or folder first.")
            return
        if not output:
            messagebox.showerror("Output needed", "Choose where the signed copy should be saved.")
            return

        # Read Tk variables on the UI thread. Tkinter variables are not safe
        # to read from the worker while the user is changing a control.
        batch_mode = self.batch_mode.get()
        position = self.position.get()
        scale = self.scale.get() / 100
        x_offset = self.x_offset.get()
        y_offset = self.y_offset.get()
        opacity = self.opacity.get() / 100
        rotation = self.rotation.get()
        self._signing = True
        if self.sign_button is not None:
            self.sign_button.configure(state="disabled")

        def run() -> None:
            try:
                signer = self.signature_factory(
                    signature_image_path=signature,
                    position=position,
                    scale=scale,
                    x_offset=x_offset,
                    y_offset=y_offset,
                    opacity=opacity,
                    rotation=rotation,
                    pages=pages,
                    skip_pages=skip_pages,
                )
                if batch_mode:
                    self._write_log(f"Signing folder: {source}")
                    result = signer.batch_sign_pdfs(source, output)
                    self._write_log(
                        f"Finished · {result['successful']} signed · {result['failed']} failed"
                    )
                else:
                    self._write_log(f"Signing: {source}")
                    result = signer.add_signature_to_pdf(source, output)
                    if result["success"]:
                        self._write_log(
                            "Finished · "
                            f"{result['pages_signed']}/{result['total_pages']} pages · "
                            f"{result['output_path']}"
                        )
                    else:
                        self._write_log(f"Could not sign PDF · {result['error']}")
            except Exception as exc:  # The worker reports third-party PDF failures in the UI.
                self._write_log(f"Could not sign PDF · {exc}")
            finally:
                self.root.after(0, self._finish_signing)

        threading.Thread(target=run, daemon=True).start()

    def _finish_signing(self) -> None:
        self._signing = False
        if self.sign_button is not None:
            self.sign_button.configure(state="normal")


def launch_signature_gui(signature_factory: type[PDFSignature]) -> None:
    root = tk.Tk()
    SignatureApp(root, signature_factory)
    root.update_idletasks()
    width = max(root.winfo_reqwidth(), 980)
    available_height = max(680, root.winfo_screenheight() - 40)
    height = min(max(root.winfo_reqheight(), 680), available_height)
    root.geometry(
        centered_geometry(
            width,
            height,
            root.winfo_screenwidth(),
            root.winfo_screenheight(),
        )
    )
    root.mainloop()
