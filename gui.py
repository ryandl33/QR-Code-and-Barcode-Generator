"""The tkinter window. Reads what the user typed, checks it with the helpers
in validation.py, then calls generators.py to make and save the image.

Layout: the form is on the left and a live preview is on the right. The
size options change depending on whether QR Code or Barcode is selected.
"""
import os
from tkinter import (Tk, Frame, Label, Entry, Button, OptionMenu, StringVar, END,
                     messagebox, filedialog, colorchooser)

from PIL import ImageTk

import generators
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
        root.geometry("1150x820")
        root.config(bg=BG)

        # The original started with no type selected, so clicking
        # Generate before choosing one did nothing at all.
        self.code_type = StringVar(value="QR Code")
        self.error_correction = StringVar(value=generators.DEFAULT_ERROR_CORRECTION)

        self.preview_photo = None   # tkinter needs us to keep a reference to the image
        self.preview_job = None     # the pending after() call, so we can cancel it

        self.build_widgets()
        self.code_type.trace_add("write", lambda *args: self.on_type_change())
        self.error_correction.trace_add("write", lambda *args: self.schedule_preview())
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

        self.text = self.add_field(form, "Enter the text/URL:")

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
        self.bar_width = self.add_field(left, "Bar width (1-5, default 2):")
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
        buttons.pack(pady=20)
        Button(buttons, text="Generate", font=BUTTON_FONT, width=12, command=self.generate_code).pack(side="left", padx=15)
        Button(buttons, text="Clear All", font=BUTTON_FONT, width=12, command=self.clear_fields).pack(side="left", padx=15)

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

    def on_type_change(self):
        if self.code_type.get() == "QR Code":
            self.barcode_options.pack_forget()
            self.qr_options.pack(fill="x")
        else:
            self.qr_options.pack_forget()
            self.barcode_options.pack(fill="x")
        self.schedule_preview()

    # ---------- building the image ----------

    def build_image(self):
        """Read the form and return a Pillow image. Raises ValueError for bad input.
        Used by both the preview and the Generate button."""
        data = self.text.get()
        fg = self.foreground.get()
        bg = self.background.get()

        if self.code_type.get() == "QR Code":
            version = parse_int(self.version.get(), "QR version", 1, 40, default=None)
            box_size = parse_int(self.box_size.get(), "Box size", 1, 50, default=generators.DEFAULT_BOX_SIZE)
            logo = self.logo.get().strip() or None
            return generators.make_qr_image(data, version=version, box_size=box_size,
                                            foreground=fg, background=bg,
                                            error_correction=self.error_correction.get(),
                                            logo_path=logo)
        else:
            bar_width = parse_int(self.bar_width.get(), "Bar width", 1, 5, default=generators.DEFAULT_BAR_WIDTH)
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
        if self.text.get().strip() == "":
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
        self.preview_status.config(text=f"Actual size: {full_w} x {full_h} px")

    # ---------- button actions ----------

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
        self.schedule_preview()

    def generate_code(self):
        try:
            path = build_output_path(self.loc.get(), self.name.get())
            image = self.build_image()

            # >>> your long-barcode warning from branch 1 goes here <<<
            if self.code_type.get() == "Barcode" and len(self.text.get()) > 20:
                messagebox.showwarning("Long barcode", "Barcodes with more than about 20 characters can be hard to scan. A QR code works better for links.")

            # The original overwrote existing files without asking
            if os.path.exists(path):
                if not messagebox.askyesno("File already exists", f"{path}\nalready exists. Replace it?"):
                    return

            generators.save_image(image, path)
            messagebox.showinfo("Saved", f"{self.code_type.get()} saved to:\n{path}")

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
