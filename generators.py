"""Functions that build QR code and barcode images.

Nothing in here touches tkinter, so it can be tested on its own. Each
function returns a Pillow image; saving is a separate step.
"""
import qrcode
from qrcode.exceptions import DataOverflowError
from barcode import Code128
from barcode.writer import ImageWriter
from PIL import Image

from validation import parse_color, check_contrast

# Defaults used when the user leaves a box blank
DEFAULT_BOX_SIZE = 10    # pixels per QR square
DEFAULT_BORDER = 4       # QR border in squares (4 is the standard minimum)
DEFAULT_BAR_WIDTH = 2    # barcode bar thickness, in tenths of a millimetre
DEFAULT_BAR_HEIGHT = 15  # barcode bar height, in millimetres
DEFAULT_FOREGROUND = "black"
DEFAULT_BACKGROUND = "white"
DEFAULT_ERROR_CORRECTION = "M"

# How much of the QR code can be damaged/covered and still scan
ERROR_CORRECTION_LEVELS = {
    "L": qrcode.constants.ERROR_CORRECT_L,  # ~7%
    "M": qrcode.constants.ERROR_CORRECT_M,  # ~15%
    "Q": qrcode.constants.ERROR_CORRECT_Q,  # ~25%
    "H": qrcode.constants.ERROR_CORRECT_H,  # ~30%
}

# Logo width as a fraction of the QR code width. Kept small so level H
# error correction can still recover the squares the logo covers.
LOGO_SCALE = 0.22


def _check_text(data):
    if data is None or data.strip() == "":
        raise ValueError("Please enter some text or a URL to encode.")


def _get_colors(foreground, background):
    fg = parse_color(foreground, "Foreground color")
    bg = parse_color(background, "Background color")
    check_contrast(fg, bg)
    return fg, bg


def make_qr_image(data, version=None, box_size=DEFAULT_BOX_SIZE, border=DEFAULT_BORDER,
                  foreground=DEFAULT_FOREGROUND, background=DEFAULT_BACKGROUND,
                  error_correction=DEFAULT_ERROR_CORRECTION, logo_path=None):
    """Make a QR code image.

    version          - 1 to 40 (how many squares across), or None to pick the
                       smallest one that fits the text.
    box_size         - how many pixels each square is.
    error_correction - "L", "M", "Q" or "H". Higher = more damage-proof but
                       needs a bigger code for the same text.
    logo_path        - optional image to put in the middle. Forces level H.
    """
    _check_text(data)
    if version is not None and not 1 <= version <= 40:
        raise ValueError("QR version must be from 1 to 40.")
    if not 1 <= box_size <= 50:
        raise ValueError("Box size must be from 1 to 50 pixels.")
    if error_correction not in ERROR_CORRECTION_LEVELS:
        raise ValueError("Error correction must be L, M, Q or H.")
    fg, bg = _get_colors(foreground, background)

    if logo_path:
        error_correction = "H"  # the logo hides part of the code

    qr = qrcode.QRCode(
        version=version,
        error_correction=ERROR_CORRECTION_LEVELS[error_correction],
        box_size=box_size,
        border=border,
    )
    qr.add_data(data)
    try:
        # fit=True lets qrcode choose the version; fit=False keeps the
        # user's version and errors if the text doesn't fit.
        qr.make(fit=version is None)
    except DataOverflowError:
        raise ValueError(
            f"That text is too long for QR version {version} at error correction {error_correction}. "
            "Try a higher version, a lower error correction, or leave the version blank."
        )

    img = qr.make_image(fill_color=fg, back_color=bg).get_image().convert("RGB")

    if logo_path:
        img = add_logo(img, logo_path, bg)
    return img


def add_logo(qr_img, logo_path, background=(255, 255, 255)):
    """Paste a logo in the centre of a QR code image, on a small padded box."""
    try:
        logo = Image.open(logo_path).convert("RGBA")
    except (OSError, ValueError):
        raise ValueError(f"Couldn't open the logo file: {logo_path}")

    max_size = int(qr_img.width * LOGO_SCALE)
    logo.thumbnail((max_size, max_size))  # keeps the logo's proportions

    # a plain box behind the logo so it doesn't blend into the squares
    pad = max(2, max_size // 10)
    box = Image.new("RGB", (logo.width + pad * 2, logo.height + pad * 2), background)
    box.paste(logo, (pad, pad), logo)  # 3rd argument uses the logo's transparency

    x = (qr_img.width - box.width) // 2
    y = (qr_img.height - box.height) // 2
    result = qr_img.copy()
    result.paste(box, (x, y))
    return result


def barcode_font_size(bar_width):
    """Font size for the text under a barcode.

    The library's default (10) is about as wide per character as the bars
    at width 2. At width 1 the bars are half as wide but the text wasn't,
    so the label got cut off at the edges. Scaling the font with the bar
    width keeps the text inside the image.
    """
    return min(10, 5 * bar_width)


def make_barcode_image(data, bar_width=DEFAULT_BAR_WIDTH, bar_height=DEFAULT_BAR_HEIGHT,
                       foreground=DEFAULT_FOREGROUND, background=DEFAULT_BACKGROUND):
    """Make a Code128 barcode image.

    bar_width  - 1 to 5, thickness of the thinnest bar in tenths of a mm.
    bar_height - 5 to 50, height of the bars in mm.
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
    fg, bg = _get_colors(foreground, background)

    code = Code128(data, writer=ImageWriter())
    options = {
        "module_width": bar_width / 10,
        "module_height": bar_height,
        "font_size": barcode_font_size(bar_width),
        "foreground": "#%02x%02x%02x" % fg,
        "background": "#%02x%02x%02x" % bg,
    }
    # render() gives us the image instead of saving a file. code.save()
    # adds its own ".png", which caused the "name.png.png" bug.
    return code.render(writer_options=options).convert("RGB")


def save_image(image, path):
    """Save a Pillow image as a PNG at the given path."""
    image.save(path, format="PNG")
