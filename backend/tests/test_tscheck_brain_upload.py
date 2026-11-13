"""SEC-001: Business Brain upload endpoint, exercised over HTTP end-to-end:
real small doc -> 201, zip-bomb docx -> 422 within ~20s while the server keeps
answering other requests, .exe -> 415, >5MB -> 413."""

import io
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor

import httpx

from .helpers import register_user


def _docx_bomb() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", "<Types/>")
        zf.writestr("word/document.xml", b"\0" * (60 * 1024 * 1024))
    return buf.getvalue()


def _real_docx() -> bytes:
    from docx import Document
    d = Document()
    d.add_paragraph("Chai Desk sells tea subscriptions to tscheck offices.")
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def _new_project(client: httpx.Client) -> str:
    r = client.post("/onboarding/complete", json={
        "stage": "building_startup", "project_name": "tscheck-brain-upload",
        "answers": [{"question_id": "idea", "question": "Q", "answer": "A"}],
    })
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_real_doc_uploads_and_appears(client: httpx.Client):
    register_user(client, "tscheck-brainup")
    project_id = _new_project(client)
    r = client.post("/brain/upload", data={"project_id": project_id},
                     files={"file": ("plan.docx", _real_docx(),
                                     "application/vnd.openxmlformats-officedocument.wordprocessingml.document")})
    assert r.status_code == 201, r.text
    body = r.json()
    assert "tea subscriptions" in body["content"]

    listed = client.get("/brain", params={"project_id": project_id})
    assert listed.status_code == 200
    assert any(d["id"] == body["id"] for d in listed.json())


def test_exe_rejected_415_and_oversize_rejected_413(client: httpx.Client):
    register_user(client, "tscheck-brainbad")
    project_id = _new_project(client)

    r = client.post("/brain/upload", data={"project_id": project_id},
                     files={"file": ("virus.exe", b"MZ" + b"\0" * 100, "application/octet-stream")})
    assert r.status_code == 415, r.text

    big = b"a" * (5 * 1024 * 1024 + 1024)
    r = client.post("/brain/upload", data={"project_id": project_id},
                     files={"file": ("big.txt", big, "text/plain")})
    assert r.status_code == 413, r.text


def test_zip_bomb_rejected_quickly_without_blocking_other_requests(client: httpx.Client, backend_url: str):
    register_user(client, "tscheck-brainbomb")
    project_id = _new_project(client)
    bomb = _docx_bomb()
    assert len(bomb) < 5 * 1024 * 1024

    def do_upload():
        t0 = time.monotonic()
        resp = client.post("/brain/upload", data={"project_id": project_id},
                            files={"file": ("bomb.docx", bomb,
                                            "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
                            timeout=25.0)
        return resp, time.monotonic() - t0

    def do_other_requests():
        codes = []
        with httpx.Client(base_url=f"{backend_url}/api", timeout=5.0) as c2:
            for _ in range(6):
                try:
                    codes.append(c2.get("/billing/plans").status_code)
                except httpx.HTTPError:
                    codes.append(None)
                time.sleep(0.5)
        return codes

    with ThreadPoolExecutor(max_workers=2) as pool:
        f_upload = pool.submit(do_upload)
        f_other = pool.submit(do_other_requests)
        (resp, elapsed) = f_upload.result(timeout=30)
        other_codes = f_other.result(timeout=30)

    assert resp.status_code == 422, resp.text
    assert elapsed < 20, f"took {elapsed}s"
    assert other_codes.count(200) >= 4, f"other requests starved: {other_codes}"
