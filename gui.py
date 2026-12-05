"""The tkinter window. Reads what the user typed, checks it with the helpers
in validation.py, then calls generators.py to make and save the image.

Layout: the form is on the left and a live preview is on the right. The
size options change depending on whether QR Code or Barcode is selected,
and for QR codes the input fields change with the QR content type
(Wi-Fi, contact, event...), using the field lists in payloads.py.
Scan Image reads codes from a picture (scanner.py) and Batch from CSV
makes many codes at once (batch.py).
"""
import os
from tkinter import (Tk, Frame, Label, Entry, Button, OptionMenu, Checkbutton, StringVar,
                     BooleanVar, END, messagebox, filedialog, colorchooser)

from PIL import ImageTk

import batch
import generators
import payloads
import scanner
from validation import parse_int, build_output_path

BG = "DarkTurquoise"
LABEL_FONT = ("FiraMono", 13, "bold")
ENTRY_FONT = ("FiraMono", 13)
BUTTON_FONT = ("FiraMono", 13)
SMALL_FONT = ("FiraMono", 11)
PREVIEW_SIZE = 360       # preview box is this many pixels square
PREVIEW_DELAY_MS = 400   # wait this long after typing stops before redrawing


class App:
    def __init__(self, root):
        self.root = root
        root.title("QR Code and Barcode Generator")
        root.geometry("1150x950")
        root.config(bg=BG)

        # The original started with no type selected, so clicking
        # Generate before choosing one did nothing at all.
        self.code_type = StringVar(value="QR Code")
        self.error_correction = StringVar(value=generators.DEFAULT_ERROR_CORRECTION)
        self.content_type = StringVar(value="Text")

        self.preview_photo = None   # tkinter needs us to keep a reference to the image
        self.preview_job = None     # the pending after() call, so we can cancel it

        self.build_widgets()
        self.code_type.trace_add("write", lambda *args: self.on_type_change())
        self.error_correction.trace_add("write", lambda *args: self.schedule_preview())
        self.content_type.trace_add("write", lambda *args: self.on_type_change())
        self.on_type_change()

    # ---------- layout ----------

    def add_field(self, parent, label_text, default=""):
        """Add a label with an entry box under it and return the entry."""
        Label(parent, text=label_text, bg=BG, fg="azure", font=LABEL_FONT).pack(anchor="w", pady=(8, 2))
        entry = Entry(parent, font=ENTRY_FONT)
        entry.insert(0, default)
        entry.pack(fill="x")
        # redraw the preview whenever this box changes
        entry.bind("<KeyRelease>", lambda event: self.schedule_preview())
        return entry

    def add_color_field(self, parent, label_text, default):
        """A color box with a 'Pick' button that opens the color chooser."""
        Label(parent, text=label_text, bg=BG, fg="azure", font=LABEL_FONT).pack(anchor="w", pady=(8, 2))
        row = Frame(parent, bg=BG)
        row.pack(fill="x")
        entry = Entry(row, font=ENTRY_FONT)
        entry.insert(0, default)
        entry.pack(side="left", fill="x", expand=True)
        entry.bind("<KeyRelease>", lambda event: self.schedule_preview())
        Button(row, text="Pick", font=SMALL_FONT,
               command=lambda: self.pick_color(entry)).pack(side="right", padx=(8, 0))
        return entry

    def build_widgets(self):
        heading = Frame(self.root, bg="azure", bd=5)
        heading.pack(fill="x", padx=250, pady=15)
        Label(heading, text="Generate QR Code or Barcode", bg="azure", font=("Times", 20, "bold")).pack(pady=8)

        main = Frame(self.root, bg=BG)
        main.pack(fill="both", expand=True, padx=30)

        form = Frame(main, bg=BG)
        form.pack(side="left", fill="both", expand=True, padx=(0, 30))

        # ----- left column: the form -----

        type_row = Frame(form, bg=BG)
        type_row.pack(fill="x", pady=4)
        Label(type_row, text="Choose code type:", bg=BG, fg="azure", font=LABEL_FONT).pack(side="left")
        type_menu = OptionMenu(type_row, self.code_type, "QR Code", "Barcode")
        type_menu.config(font=("FiraMono", 12), width=10)
        type_menu.pack(side="right")

        # What gets encoded. Children are swapped in and out by show_data_fields().
        self.data_area = Frame(form, bg=BG)
        self.data_area.pack(fill="x")

        self.content_row = Frame(self.data_area, bg=BG)
        Label(self.content_row, text="QR content:", bg=BG, fg="azure", font=LABEL_FONT).pack(side="left")
        content_menu = OptionMenu(self.content_row, self.content_type, *payloads.QR_TYPES.keys())
        content_menu.config(font=("FiraMono", 12), width=10)
        content_menu.pack(side="right")

        self.text_frame = Frame(self.data_area, bg=BG)
        self.text = self.add_field(self.text_frame, "Enter the text/URL:")

        # one frame of fields per QR type, built from payloads.QR_TYPES
        self.type_frames = {}
        self.type_inputs = {}   # {type: {argument name: function that returns its value}}
        self.type_resets = []   # functions that put every type field back to its default
        for type_name, spec in payloads.QR_TYPES.items():
            if spec["fields"]:
                self.type_frames[type_name] = self.build_type_frame(type_name, spec["fields"])

        # QR-only and barcode-only options. Only one frame shows at a time.
        self.options_area = Frame(form, bg=BG)
        self.options_area.pack(fill="x")

        self.qr_options = Frame(self.options_area, bg=BG)
        size_row = Frame(self.qr_options, bg=BG)
        size_row.pack(fill="x")
        left = Frame(size_row, bg=BG)
        left.pack(side="left", fill="x", expand=True, padx=(0, 10))
        right = Frame(size_row, bg=BG)
        right.pack(side="left", fill="x", expand=True)
        self.version = self.add_field(left, "QR version (1-40, blank = auto):")
        self.box_size = self.add_field(right, "Box size px (1-50, default 10):")

        ec_row = Frame(self.qr_options, bg=BG)
        ec_row.pack(fill="x", pady=(8, 0))
        Label(ec_row, text="Error correction:", bg=BG, fg="azure", font=LABEL_FONT).pack(side="left")
        ec_menu = OptionMenu(ec_row, self.error_correction, "L", "M", "Q", "H")
        ec_menu.config(font=("FiraMono", 12), width=3)
        ec_menu.pack(side="left", padx=10)
        Label(ec_row, text="L=7%  M=15%  Q=25%  H=30% damage-proof", bg=BG, fg="azure",
              font=SMALL_FONT).pack(side="left")

        Label(self.qr_options, text="Logo in center (optional, forces H):", bg=BG, fg="azure",
              font=LABEL_FONT).pack(anchor="w", pady=(8, 2))
        logo_row = Frame(self.qr_options, bg=BG)
        logo_row.pack(fill="x")
        self.logo = Entry(logo_row, font=ENTRY_FONT)
        self.logo.pack(side="left", fill="x", expand=True)
        self.logo.bind("<KeyRelease>", lambda event: self.schedule_preview())
        Button(logo_row, text="Browse", font=SMALL_FONT, command=self.browse_logo).pack(side="left", padx=(8, 0))
        Button(logo_row, text="Remove", font=SMALL_FONT, command=self.remove_logo).pack(side="left", padx=(4, 0))

        self.barcode_options = Frame(self.options_area, bg=BG)
        bar_row = Frame(self.barcode_options, bg=BG)
        bar_row.pack(fill="x")
        left = Frame(bar_row, bg=BG)
        left.pack(side="left", fill="x", expand=True, padx=(0, 10))
        right = Frame(bar_row, bg=BG)
        right.pack(side="left", fill="x", expand=True)
        self.bar_width = self.add_field(left, "Bar width px (2-6, default 3):")
        self.bar_height = self.add_field(right, "Bar height mm (5-50, default 15):")

        # colors apply to both code types
        color_row = Frame(form, bg=BG)
        color_row.pack(fill="x")
        left = Frame(color_row, bg=BG)
        left.pack(side="left", fill="x", expand=True, padx=(0, 10))
        right = Frame(color_row, bg=BG)
        right.pack(side="left", fill="x", expand=True)
        self.foreground = self.add_color_field(left, "Foreground color:", generators.DEFAULT_FOREGROUND)
        self.background = self.add_color_field(right, "Background color:", generators.DEFAULT_BACKGROUND)

        # save location + browse button on one row
        Label(form, text="Select location to save:", bg=BG, fg="azure", font=LABEL_FONT).pack(anchor="w", pady=(8, 2))
        loc_row = Frame(form, bg=BG)
        loc_row.pack(fill="x")
        self.loc = Entry(loc_row, font=ENTRY_FONT)
        self.loc.pack(side="left", fill="x", expand=True)
        Button(loc_row, text="Browse", command=self.browse_directory, font=SMALL_FONT).pack(side="right", padx=(8, 0))

        self.name = self.add_field(form, "Enter the name of the file:")

        buttons = Frame(form, bg=BG)
        buttons.pack(pady=(20, 5))
        Button(buttons, text="Generate", font=BUTTON_FONT, width=12, command=self.generate_code).pack(side="left", padx=10)
        Button(buttons, text="Clear All", font=BUTTON_FONT, width=12, command=self.clear_fields).pack(side="left", padx=10)

        extra_buttons = Frame(form, bg=BG)
        extra_buttons.pack(pady=(5, 10))
        Button(extra_buttons, text="Scan Image...", font=BUTTON_FONT, width=14, command=self.scan_image).pack(side="left", padx=10)
        Button(extra_buttons, text="Batch from CSV...", font=BUTTON_FONT, width=16, command=self.batch_from_csv).pack(side="left", padx=10)

        # ----- right column: live preview -----

        preview_col = Frame(main, bg=BG)
        preview_col.pack(side="right", fill="y")
        Label(preview_col, text="Preview", bg=BG, fg="azure", font=LABEL_FONT).pack(pady=(4, 6))
        # fixed-size box so the window doesn't jump around as the preview changes
        preview_box = Frame(preview_col, bg="azure", width=PREVIEW_SIZE, height=PREVIEW_SIZE)
        preview_box.pack_propagate(False)
        preview_box.pack()
        self.preview_label = Label(preview_box, bg="azure")
        self.preview_label.pack(expand=True)
        self.preview_status = Label(preview_col, text="", bg=BG, fg="azure", font=SMALL_FONT,
                                    wraplength=PREVIEW_SIZE, justify="center")
        self.preview_status.pack(pady=8)

    def build_type_frame(self, type_name, fields):
        """Make the input fields for one QR type, two per row."""
        frame = Frame(self.data_area, bg=BG)
        frame.columnconfigure(0, weight=1, uniform="col")
        frame.columnconfigure(1, weight=1, uniform="col")
        inputs = {}

        for i, (key, label, kind) in enumerate(fields):
            cell = Frame(frame, bg=BG)
            cell.grid(row=i // 2, column=i % 2, sticky="ew", padx=(0, 10) if i % 2 == 0 else 0)

            if kind == "entry":
                entry = self.add_field(cell, label)
                inputs[key] = entry.get
                self.type_resets.append(lambda e=entry: e.delete(0, END))

            elif kind == "check":
                var = BooleanVar(value=False)
                Checkbutton(cell, text=label, variable=var, bg=BG, fg="black", activebackground=BG,
                            font=LABEL_FONT, command=self.schedule_preview).pack(anchor="w", pady=(30, 0))
                inputs[key] = var.get
                self.type_resets.append(lambda v=var: v.set(False))

            else:  # a list of choices -> dropdown
                Label(cell, text=label, bg=BG, fg="azure", font=LABEL_FONT).pack(anchor="w", pady=(8, 2))
                var = StringVar(value=kind[0])
                menu = OptionMenu(cell, var, *kind)
                menu.config(font=("FiraMono", 12))
                menu.pack(anchor="w")
                var.trace_add("write", lambda *args: self.schedule_preview())
                inputs[key] = var.get
                self.type_resets.append(lambda v=var, d=kind[0]: v.set(d))

        self.type_inputs[type_name] = inputs
        return frame

    def uses_text_box(self):
        """True when the plain text box is what gets encoded."""
        return self.code_type.get() == "Barcode" or self.content_type.get() == "Text"

    def show_data_fields(self):
        for child in self.data_area.winfo_children():
            child.pack_forget()
        if self.code_type.get() == "QR Code":
            self.content_row.pack(fill="x", pady=4)
        if self.uses_text_box():
            self.text_frame.pack(fill="x")
        else:
            self.type_frames[self.content_type.get()].pack(fill="x")

    def on_type_change(self):
        self.show_data_fields()
        if self.code_type.get() == "QR Code":
            self.barcode_options.pack_forget()
            self.qr_options.pack(fill="x")
        else:
            self.qr_options.pack_forget()
            self.barcode_options.pack(fill="x")
        self.schedule_preview()

    # ---------- building the image ----------

    def get_qr_data(self):
        """The text that goes inside the QR code, built from whichever fields are showing."""
        qr_type = self.content_type.get()
        if qr_type == "Text":
            return self.text.get()
        values = {key: get() for key, get in self.type_inputs[qr_type].items()}
        return payloads.build_payload(qr_type, values)

    def get_data(self):
        """Whatever text the current form will encode."""
        if self.code_type.get() == "QR Code":
            return self.get_qr_data()
        return self.text.get()

    def build_image(self):
        """Read the form and return a Pillow image. Raises ValueError for bad input.
        Used by both the preview and the Generate button."""
        return self.make_image_for(self.code_type.get(), self.get_data())

    def make_image_for(self, code_type, data):
        """Make a code from `data` using the current size/color/logo settings.
        Batch from CSV uses this too, so batch codes match single ones."""
        fg = self.foreground.get()
        bg = self.background.get()

        if code_type == "QR Code":
            version = parse_int(self.version.get(), "QR version", 1, 40, default=None)
            box_size = parse_int(self.box_size.get(), "Box size", 1, 50, default=generators.DEFAULT_BOX_SIZE)
            logo = self.logo.get().strip() or None
            return generators.make_qr_image(data, version=version, box_size=box_size,
                                            foreground=fg, background=bg,
                                            error_correction=self.error_correction.get(),
                                            logo_path=logo)
        else:
            bar_width = parse_int(self.bar_width.get(), "Bar width", generators.MIN_BAR_WIDTH,
                                  generators.MAX_BAR_WIDTH, default=generators.DEFAULT_BAR_WIDTH)
            bar_height = parse_int(self.bar_height.get(), "Bar height", 5, 50, default=generators.DEFAULT_BAR_HEIGHT)
            return generators.make_barcode_image(data, bar_width=bar_width, bar_height=bar_height,
                                                 foreground=fg, background=bg)

    # ---------- live preview ----------

    def schedule_preview(self):
        """Redraw the preview shortly after the user stops typing.
        Without the delay, a long URL would rebuild the code on every key."""
        if self.preview_job is not None:
            self.root.after_cancel(self.preview_job)
        self.preview_job = self.root.after(PREVIEW_DELAY_MS, self.update_preview)

    def update_preview(self):
        self.preview_job = None
        if self.uses_text_box() and self.text.get().strip() == "":
            self.preview_label.config(image="")
            self.preview_status.config(text="Type some text to see a preview.")
            return
        try:
            image = self.build_image()
        except ValueError as e:
            # show problems under the preview instead of popping up a box on every keystroke
            self.preview_label.config(image="")
            self.preview_status.config(text=str(e))
            return

        full_w, full_h = image.size
        image = image.copy()
        image.thumbnail((PREVIEW_SIZE, PREVIEW_SIZE))
        self.preview_photo = ImageTk.PhotoImage(image)
        self.preview_label.config(image=self.preview_photo)
        message = f"Actual size: {full_w} x {full_h} px"
        if self.code_type.get() == "QR Code" and self.logo.get().strip():
            message += "\nError correction locked to H because of the logo."
        if self.code_type.get() == "Barcode":
            message += "\nPreview is scaled down; scan the saved file, not the screen."
        if not self.uses_text_box():
            # show what is actually inside the code (handy for checking the format)
            encoded = self.get_qr_data()
            if len(encoded) > 120:
                encoded = encoded[:117] + "..."
            message += "\n\nEncodes:\n" + encoded
        self.preview_status.config(text=message)

    # ---------- button actions ----------

    def verify_note(self, image):
        """Read the new code back and say whether it matches what we encoded."""
        try:
            ok = scanner.verify(image, self.get_data())
        except Exception:
            ok = False
        if ok is None:
            return ""  # zxing-cpp not installed, so we can't check
        if ok:
            return "\n\nVerified: the code reads back correctly."
        return ("\n\nWarning: the app couldn't read this code back. It may still work on a phone, "
                "but test it before using it. (Thin barcodes and low-contrast colors are the usual cause.)")

    def scan_image(self):
        if not scanner.is_available():
            messagebox.showerror("Scanning not available", "Scanning needs the zxing-cpp package.\nRun: pip install zxing-cpp")
            return
        path = filedialog.askopenfilename(
            title="Choose an image with a QR code or barcode",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.gif *.bmp"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            results = scanner.scan_file(path)
        except ValueError as e:
            messagebox.showerror("Couldn't scan", str(e))
            return

        if not results:
            messagebox.showinfo("Scan result", "No QR code or barcode was found in that image.")
            return
        lines = [f"Found {len(results)} code(s):"]
        for r in results:
            text = r["text"] if len(r["text"]) <= 500 else r["text"][:497] + "..."
            lines.append(f"\n[{r['format']}]\n{text}")
        messagebox.showinfo("Scan result", "\n".join(lines))

    def batch_from_csv(self):
        csv_path = filedialog.askopenfilename(
            title="Choose a CSV file (columns: filename, data, type)",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if not csv_path:
            return
        out_folder = filedialog.askdirectory(title="Choose a folder to save the codes in")
        if not out_folder:
            return
        overwrite = messagebox.askyesno("Existing files", "If a file with the same name already exists, replace it?")

        self.root.config(cursor="watch")
        self.root.update()
        try:
            result = batch.generate_from_csv(csv_path, out_folder, self.make_image_for,
                                             default_type=self.code_type.get(), overwrite=overwrite,
                                             verify=scanner.verify if scanner.is_available() else None)
        except ValueError as e:
            messagebox.showerror("Batch failed", str(e))
            return
        finally:
            self.root.config(cursor="")

        if result.errors or result.warnings:
            messagebox.showwarning("Batch finished with problems", result.summary())
        else:
            messagebox.showinfo("Batch finished", result.summary() + f"\nSaved in:\n{out_folder}")

    def pick_color(self, entry):
        rgb, hex_code = colorchooser.askcolor(color=entry.get() or None, title="Choose a color")
        if hex_code:
            entry.delete(0, END)
            entry.insert(0, hex_code)
            self.schedule_preview()

    def browse_logo(self):
        path = filedialog.askopenfilename(
            title="Choose a logo image",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.gif *.bmp"), ("All files", "*.*")],
        )
        if path:
            self.logo.delete(0, END)
            self.logo.insert(0, path)
            self.schedule_preview()

    def remove_logo(self):
        self.logo.delete(0, END)
        self.schedule_preview()

    def browse_directory(self):
        folder_selected = filedialog.askdirectory()
        if folder_selected:
            self.loc.delete(0, END)
            self.loc.insert(0, folder_selected)

    def clear_fields(self):
        for entry in (self.text, self.loc, self.name, self.version, self.box_size,
                      self.bar_width, self.bar_height, self.logo):
            entry.delete(0, END)
        for entry, default in ((self.foreground, generators.DEFAULT_FOREGROUND),
                               (self.background, generators.DEFAULT_BACKGROUND)):
            entry.delete(0, END)
            entry.insert(0, default)
        self.error_correction.set(generators.DEFAULT_ERROR_CORRECTION)
        for reset in self.type_resets:
            reset()
        self.content_type.set("Text")
        self.schedule_preview()

    def generate_code(self):
        try:
            path = build_output_path(self.loc.get(), self.name.get())
            image = self.build_image()

            # Warn about long barcodes (found during testing in branch 1)
            if self.code_type.get() == "Barcode" and len(self.text.get()) > 20:
                messagebox.showwarning("Long barcode", "Barcodes with more than about 20 characters can be hard to scan. A QR code works better for links.")

            # The original overwrote existing files without asking
            if os.path.exists(path):
                if not messagebox.askyesno("File already exists", f"{path}\nalready exists. Replace it?"):
                    return

            generators.save_image(image, path)
            messagebox.showinfo("Saved", f"{self.code_type.get()} saved to:\n{path}" + self.verify_note(image))

        except ValueError as e:
            # our own messages from validation.py / generators.py
            messagebox.showerror("Please check your input", str(e))
        except OSError as e:
            messagebox.showerror("Couldn't save the file", str(e))


def main():
    root = Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
