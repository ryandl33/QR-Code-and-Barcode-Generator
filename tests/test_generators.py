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
    thin = generators.make_barcode_image("ABC-123", bar_width=2)
    thick = generators.make_barcode_image("ABC-123", bar_width=5)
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


# ---------- customization (branch 2) ----------

from PIL import Image


def test_qr_uses_chosen_colors():
    img = generators.make_qr_image("hello", foreground="navy", background="#ffffe0")
    # (0, 0) is in the border, so it's background
    assert img.getpixel((0, 0)) == (255, 255, 224)
    # the top-left finder square starts right after the border
    corner = generators.DEFAULT_BORDER * generators.DEFAULT_BOX_SIZE
    assert img.getpixel((corner, corner)) == (0, 0, 128)


def test_qr_rejects_low_contrast():
    with pytest.raises(ValueError):
        generators.make_qr_image("hello", foreground="lightgray", background="white")


def test_qr_rejects_bad_color_name():
    with pytest.raises(ValueError):
        generators.make_qr_image("hello", foreground="blurple")


def test_higher_error_correction_needs_bigger_code():
    text = "x" * 60
    low = generators.make_qr_image(text, error_correction="L")
    high = generators.make_qr_image(text, error_correction="H")
    assert high.size[0] > low.size[0]


def test_bad_error_correction_level():
    with pytest.raises(ValueError):
        generators.make_qr_image("hello", error_correction="Z")


def make_test_logo(tmp_path, color=(255, 0, 0)):
    path = tmp_path / "logo.png"
    Image.new("RGB", (100, 100), color).save(path)
    return str(path)


def test_logo_is_in_the_centre(tmp_path):
    logo = make_test_logo(tmp_path)
    img = generators.make_qr_image("https://github.com", logo_path=logo)
    centre = (img.width // 2, img.height // 2)
    assert img.getpixel(centre) == (255, 0, 0)


def test_logo_forces_level_h(tmp_path):
    logo = make_test_logo(tmp_path)
    text = "https://github.com/ryandl33/QR-Code-and-Barcode-Generator"
    with_logo = generators.make_qr_image(text, error_correction="L", logo_path=logo)
    level_h = generators.make_qr_image(text, error_correction="H")
    assert with_logo.size == level_h.size


def test_logo_is_not_too_big(tmp_path):
    logo = make_test_logo(tmp_path)
    img = generators.make_qr_image("hello", logo_path=logo)
    # count red pixels: logo should cover well under 10% of the image
    red = sum(1 for p in img.getdata() if p == (255, 0, 0))
    assert red < 0.10 * img.width * img.height


def test_bad_logo_file(tmp_path):
    not_an_image = tmp_path / "notes.txt"
    not_an_image.write_text("hello")
    with pytest.raises(ValueError):
        generators.make_qr_image("hello", logo_path=str(not_an_image))


def test_barcode_uses_chosen_colors():
    img = generators.make_barcode_image("ITEM-441", foreground="darkgreen", background="#ffffe0")
    assert img.getpixel((0, 0)) == (255, 255, 224)
    colors = set(img.getdata())
    assert (0, 100, 0) in colors  # darkgreen


def test_barcode_rejects_low_contrast():
    with pytest.raises(ValueError):
        generators.make_barcode_image("ITEM-441", foreground="yellow", background="white")


# ---------- barcode drawing fixes (found while testing branches 2 and 4) ----------

def run_lengths(row):
    """[(color, length), ...] for consecutive runs of the same color in a row of pixels."""
    runs = []
    for p in row:
        if runs and runs[-1][0] == p:
            runs[-1][1] += 1
        else:
            runs.append([p, 1])
    return runs


def test_draw_barcode_bars_are_exact_pixel_widths():
    # branch 4 bug: bars were 1.18 px wide and rounded randomly, so
    # "hello world" scanned as "ceb$o*wo4)C"
    bits = "1101001000011001100110"
    for bar_px in (2, 3, 5):
        img = generators.draw_barcode(bits, "test", bar_px, 100, (0, 0, 0), (255, 255, 255))
        middle_of_bars = generators.QUIET_ZONE_BARS * bar_px // 2 + 50
        row = [img.getpixel((x, middle_of_bars)) for x in range(img.width)]
        inner_runs = run_lengths(row)[1:-1]  # skip the blank quiet zones at each end
        assert all(length % bar_px == 0 for color, length in inner_runs)
        dark_pixels = sum(length for color, length in inner_runs if color == (0, 0, 0))
        assert dark_pixels == bits.count("1") * bar_px


@pytest.mark.parametrize("label", ["hi", "hello world", "a much longer label than the bars are wide"])
def test_draw_barcode_label_never_cut_off(label):
    # branch 2 bug: the text ran past the edges of the image
    # Code128 uses 11 bars per character plus start/check/stop symbols
    bits = "10" * ((11 * (len(label) + 3)) // 2)
    img = generators.draw_barcode(bits, label, 2, 100, (0, 0, 0), (255, 255, 255))
    w, h = img.size
    edges = [img.getpixel((0, y)) for y in range(h)] + [img.getpixel((w - 1, y)) for y in range(h)]
    assert all(p == (255, 255, 255) for p in edges)


def test_draw_barcode_has_quiet_zone():
    img = generators.draw_barcode("1", "x", 3, 100, (0, 0, 0), (255, 255, 255))
    quiet = generators.QUIET_ZONE_BARS * 3
    row = [img.getpixel((x, quiet // 2 + 50)) for x in range(img.width)]
    assert row[:quiet] == [(255, 255, 255)] * quiet
    assert row[quiet] == (0, 0, 0)


@pytest.mark.parametrize("width", [1, 7])
def test_barcode_bar_width_limits(width):
    with pytest.raises(ValueError):
        generators.make_barcode_image("ITEM-441", bar_width=width)


@pytest.mark.parametrize("width", [2, 3, 6])
def test_barcode_label_not_cut_off(width):
    img = generators.make_barcode_image("hello world", bar_width=width, bar_height=50)
    w, h = img.size
    edges = [img.getpixel((0, y)) for y in range(h)] + [img.getpixel((w - 1, y)) for y in range(h)]
    assert all(p == (255, 255, 255) for p in edges)
