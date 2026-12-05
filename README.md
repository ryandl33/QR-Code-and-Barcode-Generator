# QR Code and Barcode Generator (Extended)

A Python app for making, customizing, scanning and batch-creating QR codes and barcodes.

This is a fork of [AlbinMath/QR-Code-and-Barcode-Generator](https://github.com/AlbinMath/QR-Code-and-Barcode-Generator), extended for my BAN 701 project at UNR.

- **Original author:** Albin Mathew ([@AlbinMath](https://github.com/AlbinMath/))
- **Extended by:** [@ryandl33](https://github.com/ryandl33)

---

## The original project

The original app was one Python file (about 100 lines) with a simple window. You picked QR Code or Barcode, typed some text or a URL, chose a folder and file name, and it saved a PNG image.

Problems I found in the original:
- The size box said "1 to 40", but it was actually being used as the pixel size, and the QR version was always 1
- Barcodes ignored the size box completely
- Files got saved as `name.png.png`
- If you clicked Generate without picking a code type, nothing happened
- It overwrote existing files without asking
- The README said to run `app.py`, which doesn't exist

---

## What I added

I did each improvement on its own branch and merged it with a pull request.

**1. Cleanup and bug fixes** (`feature/refactor-and-fixes`)
- Split the one big file into smaller files (see "Project files" below)
- Fixed all the problems listed above
- QR version and box size are now separate settings, and barcodes have their own width and height settings
- Clear error messages when something is typed wrong
- Asks before replacing a file
- Warns you if barcode text is over 20 characters (added after my long URL barcode wouldn't scan)

**2. Colors, logo and live preview** (`feature/qr-customization`)
- Pick foreground and background colors
- Blocks color combos that are too faint to scan (like light gray on white)
- Error correction setting (L, M, Q, H): higher means the code still scans even if part of it is damaged
- Add a logo to the middle of a QR code
- A live preview that updates as you type

**3. Smart QR types** (`feature/smart-qr-types`)

Pick a "QR content" type and the app shows the right boxes to fill in:
- **URL:** opens a website
- **Wi-Fi:** phone offers to join the network
- **Contact:** phone offers to save the contact
- **Event:** phone offers to add it to the calendar
- **Email / SMS:** opens a draft message
- **Phone:** offers to call the number
- **Location:** opens the spot in maps

Each type checks your input (for example, Wi-Fi passwords need 8+ characters and dates need to look like `2026-12-15`).

**4. Scanning and batch mode** (`feature/scan-and-batch`)
- **Scan Image:** reads a QR code or barcode from any picture
- **Auto-check:** after saving, the app scans the code itself and tells you if it reads correctly
- **Batch from CSV:** makes lots of codes at once from a spreadsheet; bad rows get skipped and listed
- Fixed barcodes coming out unreadable at small sizes (see "Bugs found while testing")

---

## Changes from my proposal

- **Scanning library:** I planned to use pyzbar/OpenCV but switched to **zxing-cpp**. pyzbar needs extra files on Windows that often don't load, and OpenCV can't read the type of barcode this app makes. zxing-cpp installs with pip and reads both.
- **Webcam scanning:** this was a stretch goal and I didn't get to it. I spent that time fixing the barcode problems I found while testing.
- **Bar width:** changed from 1–5 to 2–6 pixels, because width 1 made barcodes scan as the wrong text.
- **Added:** the auto-check after saving, which came out of my testing.

---

## How to install

You need Python 3.9 or newer.

```bash
git clone https://github.com/ryandl33/QR-Code-and-Barcode-Generator.git
cd QR-Code-and-Barcode-Generator
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

(On Mac, use `source venv/bin/activate` instead of the activate line.)

## How to run

```bash
python qr_code_and_Barcode_generator.py
```

- **One code:** pick QR Code or Barcode, fill in the boxes, choose a folder and file name, and click **Generate**.
- **Scan:** click **Scan Image...** and pick a picture.
- **Batch:** click **Batch from CSV...**, pick a CSV file, then pick a folder to save into.

The CSV needs these columns (`type` can be `qr`, `barcode`, or blank to use the app's setting):

```csv
filename,data,type
item-001,ITEM-001,barcode
repo-link,https://github.com/ryandl33/QR-Code-and-Barcode-Generator,qr
```

There's an example file at `examples/sample_batch.csv`. It has two bad rows on purpose so you can see the error report.

## How to run the tests

```bash
pytest
```

All **142 tests** should pass.

---

## Testing I did

**Automated tests:** 142 pytest tests check things like input checking, file names, colors, every QR type's format, batch CSV handling, and scanning codes back to make sure they read correctly.

**Phone testing** (on [your phone model]):
- QR codes on auto version scanned every time
- Low versions (1, 2, 5) with a long URL gave a "too long" error, which is correct
- All box sizes and versions scanned; version 40 was slow to scan
- Short barcodes like `ITEM-441` scanned; a long URL barcode didn't
- Faint color combos were blocked; dark on light worked
- QR codes with a logo scanned
- Wi-Fi, contact, event, URL, email, SMS, phone and location codes all did the right thing on my phone
- Bad input (short Wi-Fi password, a date like `12/10/2026`, an email with no `@`) showed an error
- Scan Image read my saved codes [add: and a photo of a real barcode, if you tested one]
- Batch mode made all the good rows, listed the bad ones, and flagged the long barcode

## Bugs found while testing

- **Long barcodes wouldn't scan:** added a warning for barcodes over 20 characters
- **Barcode text got cut off** at small widths: the text now shrinks to fit
- **"hello world" barcode scanned as `ceb$o*wo4)C`:** the bars were 1.18 pixels wide, so they got rounded unevenly. Now every bar is a whole number of pixels, and the minimum width is 2.
- **Batch items 001 and 002 didn't scan:** same cause as above
- **Batch didn't warn about a long barcode:** it now lists long or unreadable codes as warnings

## Known limitations

- Barcodes can't be scanned off the preview (it's shrunk too much). Scan the saved file instead.
- Barcodes are only good for short text. Use a QR code for links.
- High QR versions like 40 are slow to scan.
- Different phones handle some QR types (especially events) differently.
- Batch mode only does plain text and links, uses the same settings for every row, and has a 500-row limit.
- The Wi-Fi password shows in plain text.
- No webcam scanning.
- The window is pretty big. On small screens, maximize it.

---

## Project files

```
qr_code_and_Barcode_generator.py   starts the app
gui.py                             the window and buttons
generators.py                      makes the QR code and barcode images
payloads.py                        builds the Wi-Fi, contact, event, etc. formats
scanner.py                         reads codes from images
batch.py                           makes codes from a CSV file
validation.py                      checks what the user typed
tests/                             the pytest tests
examples/sample_batch.csv          example file for batch mode
```

---

## Use of generative AI

I used **Claude** throughout this project. To be specific about who did what:

**What Claude did**
- Suggested improvements and helped me write the Part 1 proposal
- Wrote the first drafts of most of the code: the module structure, the generator and payload functions, the GUI changes, and most of the pytest tests. I relied on Claude most in branches 3 and 4 (smart QR types, scanning and batch).
- Diagnosed the bugs I reported and wrote the code that fixed them
- Walked me through the Git and GitHub workflow: forking and branches.
- Drafted this README which I then edited

**What I did**
- Forked the repository, and created every branch, commit, pull request and merge myself
- Ran the app and the tests after every change, and scanned the results with my phone
- Found the bugs listed in [Bugs found through testing](#bugs-found-through-testing); several of the fixes exist only because of problems I reported
- Was most hands-on in branches 1 and 2, where I wrote code changes myself: the long-barcode warning (branch 1) and the preview status notes for the logo lock and barcode preview (branch 2)
- Reviewed the code before committing and asked about parts I didn't understand
- Decided which suggestions to use; I didn't accept every one

**How I checked the AI's work**
I didn't assume the code worked because it was generated. Every feature was tested by hand on a real phone, and the automated tests had to pass before each merge. Testing caught real problems in the AI-written code, most notably the barcode bug, which the first version of the code didn't handle.

## Reflection

I learned to use virtual environments (venv), how forking and branching work in Git, and the limitations of both QR codes and barcodes, as well as how much they can be customized and expanded on. The garbled barcode is a good example of the program "working" but failing a real-world scan: the bars weren't drawn cleanly enough, and scanners need a crystal-clear image to read codes accurately.

I used AI to guide me through the process, especially when I hit a roadblock. Claude helped with ideas and suggestions on what to implement. I didn't agree with every suggestion; I considered them and chose what to use. I believe AI falls short at understanding issues and bugs without being able to test the program itself, which is why my own testing mattered.

Next time I would update the UI, since it looks a bit outdated, and possibly add saving in other file formats, not just PNG.

---

## Credits

- Original project by Albin Mathew: [AlbinMath/QR-Code-and-Barcode-Generator](https://github.com/AlbinMath/QR-Code-and-Barcode-Generator)
- Libraries used: qrcode, python-barcode, Pillow, zxing-cpp, pytest