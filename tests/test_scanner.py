"""Round-trip tests: make a code with generators.py, then read it back.
Skipped automatically if zxing-cpp isn't installed."""
import pytest
from PIL import Image

import generators
import payloads
import scanner

pytestmark = pytest.mark.skipif(not scanner.is_available(), reason="zxing-cpp not installed")


@pytest.mark.parametrize("text", [
    "hello",
    "https://github.com/ryandl33/QR-Code-and-Barcode-Generator",
    payloads.build_wifi("HomeNet", "password123"),
    payloads.build_contact("Ryan", "Lee", "7755550100"),
])
def test_qr_round_trip(text):
    results = scanner.decode_image(generators.make_qr_image(text))
    assert results[0]["text"] == text
    assert results[0]["format"] == "QRCode"


def test_qr_with_colors_and_logo_still_scans(tmp_path):
    logo = tmp_path / "logo.png"
    Image.new("RGB", (100, 100), "red").save(logo)
    text = "https://github.com"
    img = generators.make_qr_image(text, foreground="navy", background="#ffffe0", logo_path=str(logo))
    assert scanner.verify(img, text)


@pytest.mark.parametrize("bar_width", [2, 3])
def test_barcode_round_trip(bar_width):
    img = generators.make_barcode_image("ITEM-441", bar_width=bar_width)
    results = scanner.decode_image(img)
    assert results[0]["text"] == "ITEM-441"
    assert results[0]["format"] == "Code128"


def test_blank_image_finds_nothing():
    assert scanner.decode_image(Image.new("RGB", (200, 200), "white")) == []


def test_verify_wrong_text():
    assert scanner.verify(generators.make_qr_image("hello"), "goodbye") is False


def test_scan_file(tmp_path):
    path = tmp_path / "code.png"
    generators.save_image(generators.make_qr_image("from a file"), str(path))
    assert scanner.scan_file(str(path))[0]["text"] == "from a file"


def test_scan_file_not_an_image(tmp_path):
    path = tmp_path / "notes.txt"
    path.write_text("hello")
    with pytest.raises(ValueError):
        scanner.scan_file(str(path))
