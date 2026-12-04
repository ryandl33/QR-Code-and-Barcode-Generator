"""Helpers for checking what the user typed before we try to make a code.

Keeping these separate from the GUI means they can be tested with pytest
without opening a window.
"""
import os

# Characters Windows won't allow in file names
INVALID_FILENAME_CHARS = '<>:"/\\|?*'


def parse_int(value, field_name, low, high, default=None):
    """Turn the text from an entry box into a whole number between low and high.

    A blank box returns `default`. Anything else that isn't a whole number in
    range raises ValueError with a message we can show to the user.
    """
    value = str(value).strip()
    if value == "":
        return default

    if not value.isdigit():
        raise ValueError(f"{field_name} must be a whole number from {low} to {high}.")

    number = int(value)
    if number < low or number > high:
        raise ValueError(f"{field_name} must be from {low} to {high} (you entered {number}).")
    return number


def clean_filename(name):
    """Return a safe file name ending in exactly one '.png'.

    The original app always added '.png', so typing 'test.png' gave
    'test.png.png'. Here we strip a '.png' the user already typed first.
    """
    name = name.strip()
    if name.lower().endswith(".png"):
        name = name[:-4].strip()

    if not name:
        raise ValueError("Please enter a file name.")

    for ch in INVALID_FILENAME_CHARS:
        if ch in name:
            raise ValueError(f"File names can't contain any of these characters: {INVALID_FILENAME_CHARS}")

    return name + ".png"


def parse_color(value, field_name):
    """Turn a color like 'black', 'navy' or '#1a2b3c' into an (r, g, b) tuple."""
    # imported here so the rest of this file still works without Pillow
    from PIL import ImageColor

    value = str(value).strip()
    if value == "":
        raise ValueError(f"Please choose a {field_name.lower()}.")
    try:
        return ImageColor.getrgb(value)[:3]
    except ValueError:
        raise ValueError(f"'{value}' isn't a color I recognize for {field_name.lower()}. Try a name like 'navy' or a code like '#1a2b3c'.")


def _luminance(rgb):
    # relative luminance formula from the WCAG accessibility guidelines
    channels = []
    for c in rgb:
        c = c / 255
        channels.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    r, g, b = channels
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(color1, color2):
    """How different two colors look, from 1 (identical) to 21 (black vs white)."""
    lighter, darker = sorted((_luminance(color1), _luminance(color2)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


MIN_CONTRAST = 3.0  # below this, phones had trouble reading codes in testing


def check_contrast(foreground, background):
    """Raise ValueError if the two colors are too similar to scan reliably."""
    ratio = contrast_ratio(foreground, background)
    if ratio < MIN_CONTRAST:
        raise ValueError(
            f"Those colors are too similar to scan reliably (contrast {ratio:.1f}, need at least {MIN_CONTRAST}). "
            "Use a dark foreground on a light background."
        )


def build_output_path(folder, name):
    """Combine the save folder and file name into a full path, checking both."""
    folder = folder.strip()
    if not folder:
        raise ValueError("Please choose a location to save the file.")
    if not os.path.isdir(folder):
        raise ValueError(f"The folder '{folder}' doesn't exist.")

    return os.path.join(folder, clean_filename(name))
