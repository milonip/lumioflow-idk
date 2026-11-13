"""Security hardening checks from the 2026-11 audit: sandboxed document parsing,
reset throttling, security headers, and no credentialed CORS for foreign origins."""

import asyncio
import io
import zipfile

import pytest

from lib.extract import ExtractionError, extract_text


def _docx_bomb() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", "<Types/>")
        zf.writestr("word/document.xml", b"\0" * (60 * 1024 * 1024))  # ~60 MB inflated, ~60 KB on disk
    return buf.getvalue()


def _real_docx() -> bytes:
    from docx import Document
    d = Document()
    d.add_paragraph("Chai Desk sells tea subscriptions to offices.")
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def test_docx_bomb_rejected_quickly():
    data = _docx_bomb()
    assert len(data) < 5 * 1024 * 1024
    with pytest.raises(ExtractionError) as exc:
        asyncio.run(asyncio.wait_for(extract_text("bomb.docx", data), timeout=25))
    assert exc.value.status == 422


def test_real_docx_and_garbage_pdf():
    assert "tea subscriptions" in asyncio.run(extract_text("plan.docx", _real_docx()))
    with pytest.raises(ExtractionError):
        asyncio.run(extract_text("x.pdf", b"%PDF-1.4 not really a pdf"))
    with pytest.raises(ExtractionError) as exc:
        asyncio.run(extract_text("x.exe", b"MZ"))
    assert exc.value.status == 415


def test_security_headers_and_cors(client):
    r = client.get("/billing/plans", headers={"Origin": "https://evil.example"})
    assert r.headers.get("x-content-type-options") == "nosniff"
    assert r.headers.get("x-frame-options") == "DENY"
    assert "frame-ancestors 'none'" in r.headers.get("content-security-policy", "")
    assert r.headers.get("access-control-allow-origin") != "https://evil.example"


def test_forgot_password_is_throttled(client):
    from .helpers import rand_suffix
    import os
    from dotenv import load_dotenv
    from pymongo import MongoClient
    load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
    db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    db.reset_requests.delete_many({"key": {"$regex": "^ip:"}})  # isolate from earlier runs sharing this IP's hourly quota
    email = f"throttle{rand_suffix()}@lumioflow.com"
    codes = [client.post("/auth/forgot", json={"email": email}).status_code for _ in range(4)]
    assert codes[:3] == [200, 200, 200] and codes[3] == 429
