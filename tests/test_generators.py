import os
import pytest

import generators
from validation import build_output_path


# A QR code of version v is (17 + 4v) squares across, plus the border
# on both sides. Each square is box_size pixels.
def expected_qr_pixels(version, box_size=10, border=4):
    return (17 + 4 * version + 2 * border) * box_size


# ---------- QR codes ----------

def test_qr_auto_version_short_text():
    img = generators.make_qr_image("hello")
    # short text fits in version 1
    assert img.size == (expected_qr_pixels(1), expected_qr_pixels(1))


def test_qr_box_size_changes_pixel_size():
    img = generators.make_qr_image("hello", box_size=5)
    assert img.size[0] == expected_qr_pixels(1, box_size=5)


def test_qr_version_is_actually_used():
    # original bug: version was always 1 no matter what was typed
    img = generators.make_qr_image("hello", version=5)
    assert img.size[0] == expected_qr_pixels(5)


def test_qr_text_too_long_for_version():
    with pytest.raises(ValueError):
        generators.make_qr_image("x" * 200, version=1)


def test_qr_auto_version_grows_for_long_text():
    img = generators.make_qr_image("x" * 200)
    assert img.size[0] > expected_qr_pixels(1)


@pytest.mark.parametrize("text", ["", "   ", None])
def test_qr_empty_text(text):
    with pytest.raises(ValueError):
        generators.make_qr_image(text)


@pytest.mark.parametrize("version", [0, 41])
def test_qr_bad_version(version):
    with pytest.raises(ValueError):
        generators.make_qr_image("hello", version=version)


# ---------- barcodes ----------

def test_barcode_makes_image():
    img = generators.make_barcode_image("ABC-123")
    assert img.size[0] > 0 and img.size[1] > 0


def test_barcode_bar_width_changes_width():
    # original bug: the size box did nothing for barcodes
    thin = generators.make_barcode_image("ABC-123", bar_width=1)
    thick = generators.make_barcode_image("ABC-123", bar_width=4)
    assert thick.size[0] > thin.size[0]


def test_barcode_bar_height_changes_height():
    short = generators.make_barcode_image("ABC-123", bar_height=5)
    tall = generators.make_barcode_image("ABC-123", bar_height=40)
    assert tall.size[1] > short.size[1]


def test_barcode_rejects_non_ascii():
    with pytest.raises(ValueError):
        generators.make_barcode_image("café")


def test_barcode_empty_text():
    with pytest.raises(ValueError):
        generators.make_barcode_image("")


# ---------- saving ----------

def test_save_has_single_png_extension(tmp_path):
    path = build_output_path(str(tmp_path), "barcode_test.png")
    generators.save_image(generators.make_barcode_image("ABC-123"), path)

    files = os.listdir(tmp_path)
    assert files == ["barcode_test.png"]  # not barcode_test.png.png


def test_saved_qr_can_be_reopened(tmp_path):
    from PIL import Image

    path = build_output_path(str(tmp_path), "qr_test")
    generators.save_image(generators.make_qr_image("https://github.com"), path)

    with Image.open(path) as img:
        assert img.format == "PNG"
