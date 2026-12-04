"""Builds the special text formats that phones recognize inside QR codes.

A QR code just stores text. But if that text follows certain formats,
the phone's camera offers an action instead of just showing it:

    WIFI:T:WPA;S:MyNetwork;P:secret;;          -> join the Wi-Fi network
    BEGIN:VCARD ... END:VCARD                   -> save a contact
    BEGIN:VEVENT ... END:VEVENT                 -> add a calendar event
    mailto:, SMSTO:, tel:, geo:                 -> email, text, call, map

Each build_* function checks its inputs and returns the finished string.
QR_TYPES at the bottom tells the GUI which fields to show for each type.
No tkinter or image code in here, so it is easy to test.
"""
import re
from datetime import datetime, timedelta
from urllib.parse import urlparse, quote

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_ALLOWED = set("+0123456789 -().")


# ---------- small helpers ----------

def _required(value, field_name):
    value = str(value).strip()
    if not value:
        raise ValueError(f"Please enter {field_name}.")
    return value


def _escape(text, special):
    """Put a backslash before each special character (and before backslashes)."""
    text = text.replace("\\", "\\\\")
    for ch in special:
        text = text.replace(ch, "\\" + ch)
    return text


def clean_phone(value, field_name="a phone number"):
    """Check a phone number and strip formatting: '+1 (775) 555-0100' -> '+17755550100'."""
    value = _required(value, field_name)
    if any(ch not in PHONE_ALLOWED for ch in value):
        raise ValueError(f"Phone numbers can only contain digits, spaces, +, -, ( and ).")
    digits = "".join(ch for ch in value if ch.isdigit())
    if not 7 <= len(digits) <= 15:
        raise ValueError("Phone numbers need between 7 and 15 digits.")
    return ("+" if value.startswith("+") else "") + digits


def check_email(value):
    value = _required(value, "an email address")
    if not EMAIL_PATTERN.match(value):
        raise ValueError(f"'{value}' doesn't look like an email address.")
    return value


# ---------- one builder per QR type ----------

def build_url(url):
    url = _required(url, "a URL")
    if " " in url:
        raise ValueError("URLs can't contain spaces.")
    if "://" not in url:
        url = "https://" + url  # people usually type "github.com", not "https://github.com"
    parts = urlparse(url)
    if parts.scheme not in ("http", "https") or "." not in parts.netloc:
        raise ValueError(f"'{url}' doesn't look like a web address. Example: https://github.com")
    return url


def build_wifi(ssid, password="", security="WPA", hidden=False):
    ssid = _required(ssid, "the network name (SSID)")
    if security not in ("WPA", "WEP", "None"):
        raise ValueError("Security must be WPA, WEP or None.")

    special = '\\;,":'
    parts = [f"WIFI:T:{'nopass' if security == 'None' else security}", f"S:{_escape(ssid, special)}"]

    if security != "None":
        if not password:
            raise ValueError(f"A {security} network needs a password.")
        if security == "WPA" and not 8 <= len(password) <= 63:
            raise ValueError("WPA passwords are 8 to 63 characters long.")
        parts.append(f"P:{_escape(password, special)}")

    if hidden:
        parts.append("H:true")
    return ";".join(parts) + ";;"


def build_contact(first_name="", last_name="", phone="", email="", organization="", website=""):
    first_name, last_name = first_name.strip(), last_name.strip()
    if not first_name and not last_name:
        raise ValueError("Please enter a first or last name for the contact.")

    def esc(text):
        return _escape(text.strip(), ",;").replace("\n", "\\n")

    lines = [
        "BEGIN:VCARD",
        "VERSION:3.0",
        f"N:{esc(last_name)};{esc(first_name)};;;",
        f"FN:{esc((first_name + ' ' + last_name).strip())}",
    ]
    if organization.strip():
        lines.append(f"ORG:{esc(organization)}")
    if phone.strip():
        lines.append(f"TEL:{clean_phone(phone)}")
    if email.strip():
        lines.append(f"EMAIL:{check_email(email)}")
    if website.strip():
        lines.append(f"URL:{build_url(website)}")
    lines.append("END:VCARD")
    return "\n".join(lines)


def _parse_datetime(date_text, time_text, label):
    date_text = _required(date_text, f"the {label} date")
    time_text = time_text.strip() or "00:00"
    try:
        return datetime.strptime(f"{date_text} {time_text}", "%Y-%m-%d %H:%M")
    except ValueError:
        raise ValueError(f"The {label} date/time should look like 2026-12-15 and 14:30.")


def build_event(title, start_date, start_time="", end_date="", end_time="", location=""):
    title = _required(title, "an event title")
    start = _parse_datetime(start_date, start_time, "start")

    if end_date.strip() or end_time.strip():
        end = _parse_datetime(end_date.strip() or start_date, end_time, "end")
    else:
        end = start + timedelta(hours=1)  # default length if no end is given
    if end <= start:
        raise ValueError("The event has to end after it starts.")

    def esc(text):
        return _escape(text.strip(), ",;").replace("\n", "\\n")

    fmt = "%Y%m%dT%H%M%S"
    lines = ["BEGIN:VEVENT", f"SUMMARY:{esc(title)}", f"DTSTART:{start.strftime(fmt)}", f"DTEND:{end.strftime(fmt)}"]
    if location.strip():
        lines.append(f"LOCATION:{esc(location)}")
    lines.append("END:VEVENT")
    return "\n".join(lines)


def build_email(to, subject="", body=""):
    to = check_email(to)
    params = []
    if subject.strip():
        params.append("subject=" + quote(subject.strip()))
    if body.strip():
        params.append("body=" + quote(body.strip()))
    return f"mailto:{to}" + ("?" + "&".join(params) if params else "")


def build_sms(phone, message=""):
    return f"SMSTO:{clean_phone(phone)}:{message.strip()}"


def build_phone(phone):
    return f"tel:{clean_phone(phone)}"


def build_location(latitude, longitude):
    try:
        lat = float(_required(latitude, "a latitude"))
        lon = float(_required(longitude, "a longitude"))
    except ValueError as e:
        if "Please enter" in str(e):
            raise
        raise ValueError("Latitude and longitude must be numbers, like 39.5296 and -119.8138.")
    if not -90 <= lat <= 90:
        raise ValueError("Latitude must be between -90 and 90.")
    if not -180 <= lon <= 180:
        raise ValueError("Longitude must be between -180 and 180.")
    return f"geo:{lat},{lon}"


# ---------- what the GUI shows for each type ----------
# Each field is (argument name, label, kind). kind is "entry", "check",
# or a list of choices for a dropdown. "Text" has no builder: the GUI uses
# the plain text box, same as before this feature.

QR_TYPES = {
    "Text": {"builder": None, "fields": []},
    "URL": {"builder": build_url, "fields": [
        ("url", "Website URL:", "entry"),
    ]},
    "Wi-Fi": {"builder": build_wifi, "fields": [
        ("ssid", "Network name (SSID):", "entry"),
        ("password", "Password:", "entry"),
        ("security", "Security:", ["WPA", "WEP", "None"]),
        ("hidden", "Hidden network", "check"),
    ]},
    "Contact": {"builder": build_contact, "fields": [
        ("first_name", "First name:", "entry"),
        ("last_name", "Last name:", "entry"),
        ("phone", "Phone:", "entry"),
        ("email", "Email:", "entry"),
        ("organization", "Company:", "entry"),
        ("website", "Website:", "entry"),
    ]},
    "Event": {"builder": build_event, "fields": [
        ("title", "Event title:", "entry"),
        ("location", "Location:", "entry"),
        ("start_date", "Start date (YYYY-MM-DD):", "entry"),
        ("start_time", "Start time (HH:MM, 24h):", "entry"),
        ("end_date", "End date (blank = same day):", "entry"),
        ("end_time", "End time (blank = +1 hour):", "entry"),
    ]},
    "Email": {"builder": build_email, "fields": [
        ("to", "Send to:", "entry"),
        ("subject", "Subject:", "entry"),
        ("body", "Message:", "entry"),
    ]},
    "SMS": {"builder": build_sms, "fields": [
        ("phone", "Phone number:", "entry"),
        ("message", "Message:", "entry"),
    ]},
    "Phone": {"builder": build_phone, "fields": [
        ("phone", "Phone number:", "entry"),
    ]},
    "Location": {"builder": build_location, "fields": [
        ("latitude", "Latitude:", "entry"),
        ("longitude", "Longitude:", "entry"),
    ]},
}


def build_payload(qr_type, values):
    """Build the QR text for a type, given a dict of {argument name: value}."""
    if qr_type not in QR_TYPES or QR_TYPES[qr_type]["builder"] is None:
        raise ValueError(f"Unknown QR type: {qr_type}")
    return QR_TYPES[qr_type]["builder"](**values)
