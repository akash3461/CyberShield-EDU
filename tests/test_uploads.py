"""
tests/test_uploads.py
Tests for file upload validation in scam_report.py:
- 5 MB size ceiling (HTTP 413)
- Extension whitelist (.pdf, .png, .jpg, .jpeg only -> HTTP 400)
- UUID filename sanitization (no path traversal)
"""
import io
import os
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.utils.limiter import limiter

client = TestClient(app)
REPORT_URL = "/api/v1/report/reports"


@pytest.fixture(autouse=True)
def disable_rate_limit_for_upload_suite():
    """Disable SlowAPI rate limiting during upload validation tests."""
    prev = limiter.enabled
    limiter.enabled = False
    yield
    limiter.enabled = prev


def _make_file(name: str, size_bytes: int, content_type: str):
    """Helper: create an in-memory fake file of given size."""
    data = b"X" * size_bytes
    return (name, io.BytesIO(data), content_type)


def _cleanup_uploaded_path(resp_json: dict):
    """Remove any test file written to disk during upload tests."""
    path = resp_json.get("evidence_path")
    if path and os.path.exists(path):
        os.remove(path)


# ── Extension Whitelist ───────────────────────────────────────────────────────

def test_valid_pdf_accepted():
    """A small .pdf file should not be rejected with 400/413."""
    files = {"evidence": _make_file("evidence.pdf", 1024, "application/pdf")}
    data = {"company_name": "Acme Corp", "description": "Test scam report"}
    r = client.post(REPORT_URL, files=files, data=data)
    assert r.status_code in (200, 201), f"PDF should be accepted, got {r.status_code}: {r.text}"
    _cleanup_uploaded_path(r.json())


def test_valid_jpg_accepted():
    """A small .jpg file should not be rejected with 400/413."""
    files = {"evidence": _make_file("screen.jpg", 1024, "image/jpeg")}
    data = {"company_name": "Acme Corp", "description": "Screenshot of scam"}
    r = client.post(REPORT_URL, files=files, data=data)
    assert r.status_code in (200, 201), f"JPG should be accepted, got {r.status_code}: {r.text}"
    _cleanup_uploaded_path(r.json())


def test_exe_file_rejected():
    """An .exe file must be rejected with HTTP 400."""
    files = {"evidence": _make_file("malware.exe", 1024, "application/octet-stream")}
    data = {"company_name": "Acme Corp", "description": "Trying to upload malware"}
    r = client.post(REPORT_URL, files=files, data=data)
    assert r.status_code == 400, f"EXE file must be rejected with 400, got {r.status_code}"


def test_php_file_rejected():
    """A .php file must be rejected with HTTP 400 (webshell prevention)."""
    files = {"evidence": _make_file("shell.php", 512, "text/plain")}
    data = {"company_name": "Acme Corp", "description": "PHP shell"}
    r = client.post(REPORT_URL, files=files, data=data)
    assert r.status_code == 400, f".php file must be rejected with 400, got {r.status_code}"


def test_html_file_rejected():
    """A .html file must be rejected with HTTP 400 (XSS via upload prevention)."""
    files = {"evidence": _make_file("page.html", 512, "text/html")}
    data = {"company_name": "Acme Corp", "description": "HTML upload"}
    r = client.post(REPORT_URL, files=files, data=data)
    assert r.status_code == 400, f".html file must be rejected with 400, got {r.status_code}"


# ── File Size Ceiling (5 MB) ──────────────────────────────────────────────────

def test_file_over_5mb_rejected():
    """A file over 5 MB must be rejected with HTTP 413."""
    files = {"evidence": _make_file("huge.pdf", 5 * 1024 * 1024 + 1, "application/pdf")}
    data = {"company_name": "Acme Corp", "description": "Oversized upload test"}
    r = client.post(REPORT_URL, files=files, data=data)
    assert r.status_code == 413, \
        f"File > 5MB must be rejected with 413, got {r.status_code}: {r.text}"


def test_file_exactly_5mb_accepted():
    """A file exactly at the 5 MB limit should be accepted."""
    files = {"evidence": _make_file("boundary.pdf", 5 * 1024 * 1024, "application/pdf")}
    data = {"company_name": "Acme Corp", "description": "Boundary size test"}
    r = client.post(REPORT_URL, files=files, data=data)
    assert r.status_code in (200, 201), \
        f"File exactly at 5MB limit should be accepted, got {r.status_code}: {r.text}"
    _cleanup_uploaded_path(r.json())


# ── Path Traversal Prevention ─────────────────────────────────────────────────

def test_path_traversal_in_filename_sanitised():
    """
    ../../../etc/passwd.pdf as filename must not cause a path traversal.
    The server strips directory components via Path().name and prefixes timestamp + UUID.
    """
    files = {"evidence": _make_file("../../../etc/passwd.pdf", 512, "application/pdf")}
    data = {"company_name": "Acme Corp", "description": "Path traversal attempt"}
    r = client.post(REPORT_URL, files=files, data=data)
    assert r.status_code in (200, 201, 400), f"Unexpected status {r.status_code}: {r.text}"
    if r.status_code in (200, 201):
        body = r.text
        assert ".." not in body and "etc/passwd" not in body, \
            f"Response must not echo back traversal path: {body}"
        _cleanup_uploaded_path(r.json())
