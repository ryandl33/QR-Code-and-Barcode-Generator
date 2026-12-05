"""Functions that build QR code and barcode images.

Nothing in here touches tkinter, so it can be tested on its own. Each
function returns a Pillow image; saving is a separate step.
"""
import qrcode
from qrcode.exceptions import DataOverflowError
import os

import barcode
from barcode import Code128
from PIL import Image, ImageDraw, ImageFont

from validation import parse_color, check_contrast

# Defaults used when the user leaves a box blank
DEFAULT_BOX_SIZE = 10    # pixels per QR square
DEFAULT_BORDER = 4       # QR border in squares (4 is the standard minimum)
DEFAULT_BAR_WIDTH = 3    # width of the thinnest barcode bar, in pixels
DEFAULT_BAR_HEIGHT = 15  # barcode bar height, in millimetres
MIN_BAR_WIDTH = 2        # 1 pixel bars were misread during testing ("hello world" -> "ceb$o*wo4)C")
MAX_BAR_WIDTH = 6
PIXELS_PER_MM = 10       # bar height in mm -> pixels
QUIET_ZONE_BARS = 10     # blank space each side, in bar widths (scanners need this)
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


def make_barcode_image(data, bar_width=DEFAULT_BAR_WIDTH, bar_height=DEFAULT_BAR_HEIGHT,
                       foreground=DEFAULT_FOREGROUND, background=DEFAULT_BACKGROUND):
    """Make a Code128 barcode image.

    bar_width  - 2 to 6, width of the thinnest bar in pixels.
    bar_height - 5 to 50, height of the bars in mm.

    python-barcode works out the pattern of bars; we draw it ourselves.
    The library's own image writer draws at 300 dpi, so a 0.1 mm bar was
    1.18 pixels and got rounded to 1 or 2 pixels at random. That mangled
    the pattern badly enough to scan as the wrong text.
    """
    _check_text(data)
    try:
        data.encode("ascii")
    except UnicodeEncodeError:
        raise ValueError("Barcodes can only use standard keyboard characters (no emoji or accented letters).")
    if not MIN_BAR_WIDTH <= bar_width <= MAX_BAR_WIDTH:
        raise ValueError(f"Bar width must be from {MIN_BAR_WIDTH} to {MAX_BAR_WIDTH} pixels.")
    if not 5 <= bar_height <= 50:
        raise ValueError("Bar height must be from 5 to 50 mm.")
    fg, bg = _get_colors(foreground, background)

    bits = Code128(data).build()[0]  # a string like "11010010000..." where 1 = dark bar
    return draw_barcode(bits, data, bar_width, bar_height * PIXELS_PER_MM, fg, bg)


def _load_font(size):
    """The monospace font that ships with python-barcode, or Pillow's built-in one."""
    bundled = os.path.join(os.path.dirname(barcode.__file__), "fonts", "DejaVuSansMono.ttf")
    try:
        return ImageFont.truetype(bundled, size)
    except OSError:
        try:
            return ImageFont.load_default(size=size)  # Pillow 10.1+
        except TypeError:
            return ImageFont.load_default()


def _fit_font(draw, label, max_width, start_size):
    """Largest font (down to size 8) that fits the label inside max_width."""
    size = start_size
    while True:
        font = _load_font(size)
        left, top, right, bottom = draw.textbbox((0, 0), label, font=font)
        if right - left <= max_width or size <= 8:
            return font, (left, top, right, bottom)
        size -= 1


def draw_barcode(bits, label, bar_px, bar_height_px, fg, bg):
    """Draw a pattern of 1s and 0s as bars, with the label underneath.

    Every bar is exactly bar_px pixels wide, and the label font shrinks
    if needed so it never runs off the edge of the image.
    """
    quiet = QUIET_ZONE_BARS * bar_px
    width = len(bits) * bar_px + 2 * quiet
    top = quiet // 2
    gap = max(4, bar_height_px // 15)

    measure = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    font, (left, text_top, right, bottom) = _fit_font(measure, label, width - 2 * bar_px,
                                                       start_size=max(12, bar_height_px // 6))
    text_height = bottom - text_top
    height = top + bar_height_px + gap + text_height + top

    img = Image.new("RGB", (width, height), bg)
    draw = ImageDraw.Draw(img)
    for i, bit in enumerate(bits):
        if bit == "1":
            x = quiet + i * bar_px
            # rectangle() includes both end points, hence the -1
            draw.rectangle([x, top, x + bar_px - 1, top + bar_height_px - 1], fill=fg)

    text_x = (width - (right - left)) // 2 - left
    text_y = top + bar_height_px + gap - text_top
    draw.text((text_x, text_y), label, font=font, fill=fg)
    return img


def save_image(image, path):
    """Save a Pillow image as a PNG at the given path."""
    image.save(path, format="PNG")
