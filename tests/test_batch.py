import os
import pytest
from PIL import Image

import batch


def fake_make_image(code_type, data):
    """Stands in for the real generators so these tests only check the CSV logic."""
    if not data:
        raise ValueError("Please enter some text or a URL to encode.")
    color = "black" if code_type == "QR Code" else "gray"
    return Image.new("RGB", (10, 10), color)


def write_csv(tmp_path, text, name="input.csv", encoding="utf-8"):
    path = tmp_path / name
    path.write_text(text, encoding=encoding)
    return str(path)


@pytest.fixture
def out_dir(tmp_path):
    folder = tmp_path / "out"
    folder.mkdir()
    return str(folder)


def test_basic_batch(tmp_path, out_dir):
    csv_path = write_csv(tmp_path, "filename,data\na,hello\nb,world\n")
    result = batch.generate_from_csv(csv_path, out_dir, fake_make_image)
    assert len(result.made) == 2
    assert result.errors == []
    assert sorted(os.listdir(out_dir)) == ["a.png", "b.png"]


def test_type_column(tmp_path, out_dir):
    csv_path = write_csv(tmp_path, "filename,data,type\nq,hello,qr\nb,ITEM-1,Barcode\nd,default,\n")
    seen = []

    def record(code_type, data):
        seen.append(code_type)
        return fake_make_image(code_type, data)

    batch.generate_from_csv(csv_path, out_dir, record, default_type="Barcode")
    assert seen == ["QR Code", "Barcode", "Barcode"]


def test_bad_rows_are_skipped_not_fatal(tmp_path, out_dir):
    csv_path = write_csv(tmp_path, "filename,data,type\ngood,hello,qr\nempty,,qr\nweird,hi,fax\n,no name,qr\n")
    result = batch.generate_from_csv(csv_path, out_dir, fake_make_image)
    assert len(result.made) == 1
    assert [line for line, msg in result.errors] == [3, 4, 5]


def test_duplicate_filenames(tmp_path, out_dir):
    csv_path = write_csv(tmp_path, "filename,data\nsame,one\nSAME.png,two\n")
    result = batch.generate_from_csv(csv_path, out_dir, fake_make_image)
    assert len(result.made) == 1
    assert "more than once" in result.errors[0][1]


def test_existing_files_not_overwritten_by_default(tmp_path, out_dir):
    Image.new("RGB", (5, 5), "red").save(os.path.join(out_dir, "a.png"))
    csv_path = write_csv(tmp_path, "filename,data\na,hello\n")

    result = batch.generate_from_csv(csv_path, out_dir, fake_make_image)
    assert result.made == [] and len(result.errors) == 1

    result = batch.generate_from_csv(csv_path, out_dir, fake_make_image, overwrite=True)
    assert len(result.made) == 1


def test_excel_style_csv(tmp_path, out_dir):
    # Excel adds a hidden BOM marker and capitalizes headers; extra columns are ignored
    csv_path = write_csv(tmp_path, "Filename,Data,Notes\r\nx,hello,ignore me\r\n\r\n", encoding="utf-8-sig")
    result = batch.generate_from_csv(csv_path, out_dir, fake_make_image)
    assert len(result.made) == 1


@pytest.mark.parametrize("text", ["", "name,text\na,b\n"])
def test_missing_headers(tmp_path, out_dir, text):
    csv_path = write_csv(tmp_path, text)
    with pytest.raises(ValueError):
        batch.generate_from_csv(csv_path, out_dir, fake_make_image)


def test_too_many_rows(tmp_path, out_dir):
    rows = "".join(f"f{i},d{i}\n" for i in range(batch.MAX_ROWS + 1))
    csv_path = write_csv(tmp_path, "filename,data\n" + rows)
    with pytest.raises(ValueError):
        batch.generate_from_csv(csv_path, out_dir, fake_make_image)


def test_output_folder_must_exist(tmp_path):
    csv_path = write_csv(tmp_path, "filename,data\na,hello\n")
    with pytest.raises(ValueError):
        batch.generate_from_csv(csv_path, str(tmp_path / "nope"), fake_make_image)


def test_summary_lists_errors():
    result = batch.BatchResult()
    result.made = ["a.png"]
    result.errors = [(3, "bad thing")]
    text = result.summary()
    assert "Made 1" in text and "line 3: bad thing" in text
