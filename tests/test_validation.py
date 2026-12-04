import os
import pytest

from validation import parse_int, clean_filename, build_output_path


# ---------- parse_int ----------

def test_parse_int_normal_value():
    assert parse_int("12", "Box size", 1, 50) == 12


def test_parse_int_strips_spaces():
    assert parse_int("  7 ", "Box size", 1, 50) == 7


def test_parse_int_blank_uses_default():
    assert parse_int("", "Box size", 1, 50, default=10) == 10
    assert parse_int("   ", "QR version", 1, 40, default=None) is None


@pytest.mark.parametrize("bad", ["abc", "-3", "2.5", "10px"])
def test_parse_int_rejects_non_numbers(bad):
    with pytest.raises(ValueError):
        parse_int(bad, "Box size", 1, 50)


@pytest.mark.parametrize("bad", ["0", "41", "999"])
def test_parse_int_rejects_out_of_range(bad):
    with pytest.raises(ValueError):
        parse_int(bad, "QR version", 1, 40)


def test_parse_int_allows_edges():
    assert parse_int("1", "QR version", 1, 40) == 1
    assert parse_int("40", "QR version", 1, 40) == 40


# ---------- clean_filename ----------

def test_clean_filename_adds_png():
    assert clean_filename("my_code") == "my_code.png"


@pytest.mark.parametrize("typed", ["my_code.png", "my_code.PNG", " my_code.png "])
def test_clean_filename_no_double_extension(typed):
    # original bug: typing "my_code.png" saved "my_code.png.png"
    assert clean_filename(typed) == "my_code.png"


@pytest.mark.parametrize("bad", ["", "   ", ".png"])
def test_clean_filename_rejects_empty(bad):
    with pytest.raises(ValueError):
        clean_filename(bad)


@pytest.mark.parametrize("bad", ["a/b", "what?", "x:y", 'quote"d'])
def test_clean_filename_rejects_bad_characters(bad):
    with pytest.raises(ValueError):
        clean_filename(bad)


# ---------- build_output_path ----------

def test_build_output_path(tmp_path):
    path = build_output_path(str(tmp_path), "test.png")
    assert path == os.path.join(str(tmp_path), "test.png")


def test_build_output_path_needs_folder():
    with pytest.raises(ValueError):
        build_output_path("", "test")


def test_build_output_path_folder_must_exist(tmp_path):
    with pytest.raises(ValueError):
        build_output_path(str(tmp_path / "not_a_folder"), "test")


# ---------- colors (branch 2) ----------

from validation import parse_color, contrast_ratio, check_contrast


@pytest.mark.parametrize("text, rgb", [
    ("black", (0, 0, 0)),
    ("white", (255, 255, 255)),
    ("#ff0000", (255, 0, 0)),
    ("  navy ", (0, 0, 128)),
])
def test_parse_color(text, rgb):
    assert parse_color(text, "Foreground color") == rgb


@pytest.mark.parametrize("bad", ["", "notacolor", "#12"])
def test_parse_color_rejects_bad(bad):
    with pytest.raises(ValueError):
        parse_color(bad, "Foreground color")


def test_contrast_black_white_is_max():
    assert round(contrast_ratio((0, 0, 0), (255, 255, 255))) == 21


def test_contrast_same_color_is_min():
    assert contrast_ratio((120, 40, 200), (120, 40, 200)) == pytest.approx(1)


def test_check_contrast_allows_dark_on_light():
    check_contrast((0, 0, 128), (255, 255, 224))  # navy on light yellow, no error


def test_check_contrast_rejects_similar_colors():
    with pytest.raises(ValueError):
        check_contrast((200, 200, 200), (255, 255, 255))  # light gray on white
