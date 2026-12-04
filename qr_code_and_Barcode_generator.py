"""Starts the QR Code and Barcode Generator.

The code used to all live in this file. It's now split into:
    gui.py         - the tkinter window
    generators.py  - makes the QR code / barcode images
    validation.py  - checks user input
This file is kept so `python qr_code_and_Barcode_generator.py` still works.
"""
from gui import main

if __name__ == "__main__":
    main()
