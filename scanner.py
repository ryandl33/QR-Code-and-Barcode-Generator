"""Reads QR codes and barcodes from images.

Uses the zxing-cpp library, which reads both QR codes and Code128
barcodes. (The proposal planned pyzbar/OpenCV, but pyzbar needs extra
DLLs on Windows and OpenCV's detector can't read Code128.)

If zxing-cpp isn't installed, the rest of the app still works; only
scanning and the "verified" check after saving are turned off.
"""
from PIL import Image

try:
    import zxingcpp
except ImportError:
    zxingcpp = None


def is_available():
    return zxingcpp is not None


def _format_name(fmt):
    # e.g. BarcodeFormat.QRCode -> "QRCode"
    name = getattr(fmt, "name", str(fmt))
    return name.replace("BarcodeFormat.", "")


def decode_image(image):
    """Find every code in a Pillow image.

    Returns a list of {"format": ..., "text": ...}, empty if none were found.
    """
    if zxingcpp is None:
        raise RuntimeError("Scanning needs the zxing-cpp package. Run: pip install zxing-cpp")
    gray = image.convert("L")  # black and white is all the reader needs
    results = zxingcpp.read_barcodes(gray)
    return [{"format": _format_name(r.format), "text": r.text} for r in results]


def scan_file(path):
    """Open an image file and decode any codes in it."""
    try:
        with Image.open(path) as img:
            img.load()
            image = img.copy()
    except (OSError, ValueError):
        raise ValueError(f"Couldn't open that file as an image: {path}")
    return decode_image(image)


def verify(image, expected_text):
    """Check that a generated image scans back to the text we put in.

    Returns True or False, or None if scanning isn't available.
    """
    if zxingcpp is None:
        return None
    return any(result["text"] == expected_text for result in decode_image(image))
