"""Makes many codes at once from a CSV file.

The CSV needs a header row with at least these columns:
    filename  - name for the image (".png" is added if missing)
    data      - the text or URL to encode
and can have:
    type      - "qr" or "barcode" (blank = whatever is chosen in the app)

Example:
    filename,data,type
    item-001,ITEM-001,barcode
    website,https://github.com/ryandl33,qr

One bad row doesn't stop the whole batch: it's skipped and reported.
Rows that save fine but might not scan (long barcodes, or codes the
scanner can't read back) are saved and listed as warnings.
This file doesn't know how to draw codes. The GUI passes in a
make_image(code_type, data) function that uses the current settings
(colors, sizes, etc.), so batch codes look like single ones.
"""
import csv
import os

from validation import clean_filename

MAX_ROWS = 500  # keeps the window from freezing on a huge file
LONG_BARCODE = 20  # same limit as the warning in the GUI

TYPE_NAMES = {
    "qr": "QR Code",
    "qr code": "QR Code",
    "qrcode": "QR Code",
    "barcode": "Barcode",
    "bar code": "Barcode",
}


class BatchResult:
    def __init__(self):
        self.made = []      # paths of the files that were saved
        self.errors = []    # (CSV line number, message) for rows that were skipped
        self.warnings = []  # (CSV line number, message) for rows saved but maybe hard to scan

    def summary(self, max_lines=10):
        text = f"Made {len(self.made)} code(s)."
        for title, items in ((f"Skipped {len(self.errors)} row(s):", self.errors),
                             (f"Saved with warnings ({len(self.warnings)}):", self.warnings)):
            if items:
                text += "\n\n" + title
                for line_no, message in items[:max_lines]:
                    text += f"\n  line {line_no}: {message}"
                if len(items) > max_lines:
                    text += f"\n  ...and {len(items) - max_lines} more"
        return text


def read_rows(csv_path):
    """Return a list of (line number, row dict) with lower-case column names."""
    try:
        # utf-8-sig handles the hidden marker Excel puts at the start of CSV files
        with open(csv_path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            if not reader.fieldnames:
                raise ValueError("That CSV file is empty.")
            headers = [h.strip().lower() for h in reader.fieldnames if h]
            if "filename" not in headers or "data" not in headers:
                raise ValueError("The CSV needs a header row with 'filename' and 'data' columns.")

            rows = []
            for line_no, row in enumerate(reader, start=2):  # line 1 is the header
                clean = {}
                for key, value in row.items():
                    if key is None:  # extra values with no column header
                        continue
                    clean[key.strip().lower()] = (value or "").strip()
                if any(clean.values()):  # skip blank lines
                    rows.append((line_no, clean))
    except UnicodeDecodeError:
        raise ValueError("Couldn't read that file. Save it as 'CSV UTF-8' and try again.")
    except OSError as e:
        raise ValueError(f"Couldn't open the CSV file: {e}")

    if len(rows) > MAX_ROWS:
        raise ValueError(f"That CSV has {len(rows)} rows. The limit is {MAX_ROWS} at a time.")
    return rows


def generate_from_csv(csv_path, output_folder, make_image, default_type="QR Code", overwrite=False,
                      verify=None):
    """Make one image per CSV row and save it in output_folder.

    verify - optional verify(image, text) function (scanner.verify). If it
             returns False the file is still saved, but listed as a warning.
    """
    if not os.path.isdir(output_folder):
        raise ValueError(f"The folder '{output_folder}' doesn't exist.")

    result = BatchResult()
    used_names = set()

    for line_no, row in read_rows(csv_path):
        try:
            filename = clean_filename(row.get("filename", ""))
            if filename.lower() in used_names:
                raise ValueError(f"'{filename}' is used more than once in the CSV.")
            used_names.add(filename.lower())

            type_text = row.get("type", "").lower()
            if type_text == "":
                code_type = default_type
            elif type_text in TYPE_NAMES:
                code_type = TYPE_NAMES[type_text]
            else:
                raise ValueError(f"Unknown type '{row['type']}'. Use 'qr' or 'barcode'.")

            path = os.path.join(output_folder, filename)
            if os.path.exists(path) and not overwrite:
                raise ValueError(f"'{filename}' already exists in the output folder.")

            data = row.get("data", "")
            image = make_image(code_type, data)
            image.save(path, format="PNG")
            result.made.append(path)

            if code_type == "Barcode" and len(data) > LONG_BARCODE:
                result.warnings.append((line_no, f"{filename}: {len(data)} characters is long for a barcode; "
                                                 "phones may not scan it. Consider a QR code."))
            if verify is not None and verify(image, data) is False:
                result.warnings.append((line_no, f"{filename}: the app couldn't read this code back. Test it before using it."))

        except ValueError as e:
            result.errors.append((line_no, str(e)))

    return result
