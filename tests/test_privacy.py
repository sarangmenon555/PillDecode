import pytest
from fastapi.testclient import TestClient

from app import main as main_module
from app.ai import demo_result
from app.main import app
from app.privacy import strip_jpeg, strip_metadata, strip_png


def segment(marker, payload):
    return b"\xff" + bytes([marker]) + (len(payload) + 2).to_bytes(2, "big") + payload


def make_jpeg():
    return (
        b"\xff\xd8"
        + segment(0xE0, b"JFIF\x00")
        + segment(0xE1, b"Exif\x00\x00GPSINFO")
        + segment(0xFE, b"a comment")
        + segment(0xDB, b"tables")
        + segment(0xDA, b"scan")
        + b"data\xff\xd9"
    )


def chunk(kind, payload):
    return len(payload).to_bytes(4, "big") + kind + payload + b"\x00\x00\x00\x00"


def make_png():
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", b"1234567890123") + chunk(b"eXIf", b"GPSINFO") + chunk(b"tEXt", b"note") + chunk(b"IDAT", b"pixels") + chunk(b"IEND", b"")


def test_jpeg_metadata_removed_and_image_kept():
    out = strip_jpeg(make_jpeg())
    assert b"GPSINFO" not in out and b"a comment" not in out
    assert b"JFIF" in out and b"tables" in out and out.endswith(b"data\xff\xd9")


def test_png_metadata_removed_and_image_kept():
    out = strip_png(make_png())
    assert b"GPSINFO" not in out and b"note" not in out
    assert b"IHDR" in out and b"pixels" in out and b"IEND" in out


def test_truncated_files_returned_unchanged():
    broken = b"\xff\xd8" + b"\xff\xe1\x00\xff"
    assert strip_jpeg(broken) == broken
    assert strip_png(b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\xff") == b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\xff"


def test_unknown_types_pass_through():
    assert strip_metadata(b"abc", "image/webp") == b"abc"


def test_analyze_endpoint_sends_stripped_image(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    main_module.HITS.clear()
    seen = {}

    def fake(data, media_type, lang):
        seen["data"] = data
        return demo_result("en")

    monkeypatch.setattr(main_module, "analyze", fake)
    response = TestClient(app).post(
        "/api/analyze",
        files={"image": ("a.jpg", make_jpeg(), "image/jpeg")},
        data={"language": "en"},
    )
    assert response.status_code == 200
    assert b"GPSINFO" not in seen["data"]
    main_module.HITS.clear()
