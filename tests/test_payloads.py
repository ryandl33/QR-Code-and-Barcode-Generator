import pytest

import payloads


# ---------- URL ----------

def test_url_kept_as_is():
    assert payloads.build_url("https://github.com/ryandl33") == "https://github.com/ryandl33"


def test_url_adds_https():
    assert payloads.build_url("github.com") == "https://github.com"


@pytest.mark.parametrize("bad", ["", "not a url", "localhost", "ftp://files.example.com"])
def test_url_rejects_bad(bad):
    with pytest.raises(ValueError):
        payloads.build_url(bad)


# ---------- Wi-Fi ----------

def test_wifi_wpa():
    assert payloads.build_wifi("HomeNet", "password123") == "WIFI:T:WPA;S:HomeNet;P:password123;;"


def test_wifi_open_network_has_no_password():
    assert payloads.build_wifi("CoffeeShop", security="None") == "WIFI:T:nopass;S:CoffeeShop;;"


def test_wifi_hidden():
    assert payloads.build_wifi("Secret", "password123", hidden=True).endswith(";H:true;;")


def test_wifi_escapes_special_characters():
    # ; and : would otherwise end the field early
    result = payloads.build_wifi("My;Net", "pa:ss;word")
    assert "S:My\\;Net" in result
    assert "P:pa\\:ss\\;word" in result


def test_wifi_wpa_password_length():
    with pytest.raises(ValueError):
        payloads.build_wifi("HomeNet", "short")


def test_wifi_needs_ssid():
    with pytest.raises(ValueError):
        payloads.build_wifi("", "password123")


# ---------- contact ----------

def test_contact_full():
    card = payloads.build_contact("Ryan", "Lee", "+1 (775) 555-0100", "ryan@example.com", "UNR", "unr.edu")
    lines = card.split("\n")
    assert lines[0] == "BEGIN:VCARD" and lines[-1] == "END:VCARD"
    assert "N:Lee;Ryan;;;" in lines
    assert "FN:Ryan Lee" in lines
    assert "TEL:+17755550100" in lines
    assert "EMAIL:ryan@example.com" in lines
    assert "ORG:UNR" in lines
    assert "URL:https://unr.edu" in lines


def test_contact_only_needs_a_name():
    card = payloads.build_contact(first_name="Ryan")
    assert "TEL" not in card and "EMAIL" not in card


def test_contact_needs_a_name():
    with pytest.raises(ValueError):
        payloads.build_contact(phone="7755550100")


def test_contact_bad_email():
    with pytest.raises(ValueError):
        payloads.build_contact("Ryan", email="not-an-email")


# ---------- event ----------

def test_event_basic():
    event = payloads.build_event("Demo day", "2026-12-15", "14:30", location="UNR, Room 101")
    assert "SUMMARY:Demo day" in event
    assert "DTSTART:20261215T143000" in event
    assert "DTEND:20261215T153000" in event  # default 1 hour
    assert "LOCATION:UNR\\, Room 101" in event  # comma escaped


def test_event_custom_end():
    event = payloads.build_event("Trip", "2026-12-15", "09:00", "2026-12-17", "18:00")
    assert "DTEND:20261217T180000" in event


def test_event_end_before_start():
    with pytest.raises(ValueError):
        payloads.build_event("Oops", "2026-12-15", "14:00", end_time="13:00")


@pytest.mark.parametrize("date, time", [("12/15/2026", "14:00"), ("2026-12-15", "2pm"), ("2026-13-01", "10:00")])
def test_event_bad_date_format(date, time):
    with pytest.raises(ValueError):
        payloads.build_event("Bad", date, time)


# ---------- email, SMS, phone ----------

def test_email_with_subject_and_body():
    assert payloads.build_email("a@b.com", "Hi there", "See you") == "mailto:a@b.com?subject=Hi%20there&body=See%20you"


def test_email_address_only():
    assert payloads.build_email("a@b.com") == "mailto:a@b.com"


@pytest.mark.parametrize("bad", ["", "a@b", "no at sign.com", "a b@c.com"])
def test_email_rejects_bad(bad):
    with pytest.raises(ValueError):
        payloads.build_email(bad)


def test_sms():
    assert payloads.build_sms("775-555-0100", "Running late") == "SMSTO:7755550100:Running late"


def test_phone_keeps_plus():
    assert payloads.build_phone("+1 775 555 0100") == "tel:+17755550100"


@pytest.mark.parametrize("bad", ["", "123", "call me", "1" * 16])
def test_phone_rejects_bad(bad):
    with pytest.raises(ValueError):
        payloads.build_phone(bad)


# ---------- location ----------

def test_location():
    assert payloads.build_location("39.5296", "-119.8138") == "geo:39.5296,-119.8138"


@pytest.mark.parametrize("lat, lon", [("91", "0"), ("0", "181"), ("north", "0"), ("", "0")])
def test_location_rejects_bad(lat, lon):
    with pytest.raises(ValueError):
        payloads.build_location(lat, lon)


# ---------- the table the GUI uses ----------

def test_every_type_field_matches_its_builder():
    # if a field name doesn't match a builder argument, the GUI would crash
    import inspect
    for name, spec in payloads.QR_TYPES.items():
        if spec["builder"] is None:
            continue
        args = inspect.signature(spec["builder"]).parameters
        for field_name, label, kind in spec["fields"]:
            assert field_name in args, f"{name}: {field_name}"


def test_build_payload_dispatches():
    assert payloads.build_payload("Phone", {"phone": "7755550100"}) == "tel:7755550100"


def test_build_payload_unknown_type():
    with pytest.raises(ValueError):
        payloads.build_payload("Fax", {})
