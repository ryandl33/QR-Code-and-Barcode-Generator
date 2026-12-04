"""Functions that build QR code and barcode images.

Nothing in here touches tkinter, so it can be tested on its own. Each
function returns a Pillow image; saving is a separate step.
"""
import qrcode
from qrcode.exceptions import DataOverflowError
from barcode import Code128
from barcode.writer import ImageWriter

# Defaults used when the user leaves a size box blank
DEFAULT_BOX_SIZE = 10    # pixels per QR square
DEFAULT_BORDER = 4       # QR border in squares (4 is the standard minimum)
DEFAULT_BAR_WIDTH = 2    # barcode bar thickness, in tenths of a millimetre
DEFAULT_BAR_HEIGHT = 15  # barcode bar height, in millimetres


def _check_text(data):
    if data is None or data.strip() == "":
        raise ValueError("Please enter some text or a URL to encode.")


def make_qr_image(data, version=None, box_size=DEFAULT_BOX_SIZE, border=DEFAULT_BORDER):
    """Make a QR code image.

    version  - 1 to 40 (how many squares across), or None to pick the
               smallest one that fits the text. The original app always
               used version 1 and passed the "1 to 40" box to box_size.
    box_size - how many pixels each square is.
    """
    _check_text(data)
    if version is not None and not 1 <= version <= 40:
        raise ValueError("QR version must be from 1 to 40.")
    if not 1 <= box_size <= 50:
        raise ValueError("Box size must be from 1 to 50 pixels.")

    qr = qrcode.QRCode(version=version, box_size=box_size, border=border)
    qr.add_data(data)
    try:
        # fit=True lets qrcode choose the version; fit=False keeps the
        # user's version and errors if the text doesn't fit.
        qr.make(fit=version is None)
    except DataOverflowError:
        raise ValueError(
            f"That text is too long for QR version {version}. "
            "Try a higher version, or leave it blank to choose automatically."
        )

    img = qr.make_image(fill_color="black", back_color="white")
    return img.get_image()


def make_barcode_image(data, bar_width=DEFAULT_BAR_WIDTH, bar_height=DEFAULT_BAR_HEIGHT):
    """Make a Code128 barcode image.

    bar_width  - 1 to 5, thickness of the thinnest bar in tenths of a mm.
    bar_height - 5 to 50, height of the bars in mm.
    The original app ignored the size box for barcodes.
    """
    _check_text(data)
    try:
        data.encode("ascii")
    except UnicodeEncodeError:
        raise ValueError("Barcodes can only use standard keyboard characters (no emoji or accented letters).")
    if not 1 <= bar_width <= 5:
        raise ValueError("Bar width must be from 1 to 5.")
    if not 5 <= bar_height <= 50:
        raise ValueError("Bar height must be from 5 to 50 mm.")

    code = Code128(data, writer=ImageWriter())
    options = {"module_width": bar_width / 10, "module_height": bar_height}
    # render() gives us the image instead of saving a file. code.save()
    # adds its own ".png", which caused the "name.png.png" bug.
    return code.render(writer_options=options)


def save_image(image, path):
    """Save a Pillow image as a PNG at the given path."""
    image.save(path, format="PNG")
