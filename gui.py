"""The tkinter window. Reads what the user typed, checks it with the helpers
in validation.py, then calls generators.py to make and save the image.

Same look as the original (DarkTurquoise, FiraMono), but the size options
now change depending on whether QR Code or Barcode is selected.
"""
import os
from tkinter import Tk, Frame, Label, Entry, Button, OptionMenu, StringVar, END, messagebox, filedialog

import generators
from validation import parse_int, build_output_path

BG = "DarkTurquoise"
LABEL_FONT = ("FiraMono", 14, "bold")
ENTRY_FONT = ("FiraMono", 14)
BUTTON_FONT = ("FiraMono", 13)


class App:
    def __init__(self, root):
        self.root = root
        root.title("QR Code and Barcode Generator")
        root.geometry("700x780")
        root.config(bg=BG)

        # The original started with no type selected, so clicking
        # Generate before choosing one did nothing at all.
        self.code_type = StringVar(value="QR Code")

        self.build_widgets()
        self.code_type.trace_add("write", lambda *args: self.show_size_options())
        self.show_size_options()

    # ---------- layout ----------

    def add_field(self, parent, label_text):
        """Add a label with an entry box under it and return the entry."""
        Label(parent, text=label_text, bg=BG, fg="azure", font=LABEL_FONT).pack(anchor="w", pady=(10, 2))
        entry = Entry(parent, font=ENTRY_FONT)
        entry.pack(fill="x")
        return entry

    def build_widgets(self):
        heading = Frame(self.root, bg="azure", bd=5)
        heading.pack(fill="x", padx=100, pady=20)
        Label(heading, text="Generate QR Code or Barcode", bg="azure", font=("Times", 20, "bold")).pack(pady=10)

        body = Frame(self.root, bg=BG)
        body.pack(fill="both", expand=True, padx=70)

        # code type
        type_row = Frame(body, bg=BG)
        type_row.pack(fill="x", pady=5)
        Label(type_row, text="Choose code type:", bg=BG, fg="azure", font=LABEL_FONT).pack(side="left")
        type_menu = OptionMenu(type_row, self.code_type, "QR Code", "Barcode")
        type_menu.config(font=("FiraMono", 12), width=10)
        type_menu.pack(side="right")

        self.text = self.add_field(body, "Enter the text/URL:")

        # save location + browse button on one row
        Label(body, text="Select location to save:", bg=BG, fg="azure", font=LABEL_FONT).pack(anchor="w", pady=(10, 2))
        loc_row = Frame(body, bg=BG)
        loc_row.pack(fill="x")
        self.loc = Entry(loc_row, font=ENTRY_FONT)
        self.loc.pack(side="left", fill="x", expand=True)
        Button(loc_row, text="Browse", command=self.browse_directory, font=("FiraMono", 12)).pack(side="right", padx=(8, 0))

        self.name = self.add_field(body, "Enter the name of the file:")

        # Only one of these two frames is shown at a time (see show_size_options)
        self.options_area = Frame(body, bg=BG)
        self.options_area.pack(fill="x")

        self.qr_options = Frame(self.options_area, bg=BG)
        self.version = self.add_field(self.qr_options, "QR version (1-40, blank = automatic):")
        self.box_size = self.add_field(self.qr_options, "Box size in pixels (1-50, default 10):")

        self.barcode_options = Frame(self.options_area, bg=BG)
        self.bar_width = self.add_field(self.barcode_options, "Bar width (1-5, default 2):")
        self.bar_height = self.add_field(self.barcode_options, "Bar height in mm (5-50, default 15):")

        buttons = Frame(self.root, bg=BG)
        buttons.pack(pady=25)
        Button(buttons, text="Generate", font=BUTTON_FONT, width=12, command=self.generate_code).pack(side="left", padx=20)
        Button(buttons, text="Clear All", font=BUTTON_FONT, width=12, command=self.clear_fields).pack(side="left", padx=20)

    def show_size_options(self):
        if self.code_type.get() == "QR Code":
            self.barcode_options.pack_forget()
            self.qr_options.pack(fill="x")
        else:
            self.qr_options.pack_forget()
            self.barcode_options.pack(fill="x")

    # ---------- button actions ----------

    def browse_directory(self):
        folder_selected = filedialog.askdirectory()
        if folder_selected:
            self.loc.delete(0, END)
            self.loc.insert(0, folder_selected)

    def clear_fields(self):
        for entry in (self.text, self.loc, self.name, self.version, self.box_size, self.bar_width, self.bar_height):
            entry.delete(0, END)

    def generate_code(self):
        try:
            path = build_output_path(self.loc.get(), self.name.get())
            data = self.text.get()

            if self.code_type.get() == "QR Code":
                version = parse_int(self.version.get(), "QR version", 1, 40, default=None)
                box_size = parse_int(self.box_size.get(), "Box size", 1, 50, default=generators.DEFAULT_BOX_SIZE)
                image = generators.make_qr_image(data, version=version, box_size=box_size)
            else:
                bar_width = parse_int(self.bar_width.get(), "Bar width", 1, 5, default=generators.DEFAULT_BAR_WIDTH)
                bar_height = parse_int(self.bar_height.get(), "Bar height", 5, 50, default=generators.DEFAULT_BAR_HEIGHT)
                image = generators.make_barcode_image(data, bar_width=bar_width, bar_height=bar_height)

            if len(data) > 20:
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
