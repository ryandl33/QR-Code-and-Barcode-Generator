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


def build_output_path(folder, name):
    """Combine the save folder and file name into a full path, checking both."""
    folder = folder.strip()
    if not folder:
        raise ValueError("Please choose a location to save the file.")
    if not os.path.isdir(folder):
        raise ValueError(f"The folder '{folder}' doesn't exist.")

    return os.path.join(folder, clean_filename(name))
