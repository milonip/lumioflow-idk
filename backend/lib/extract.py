"""Isolated document text extraction for Business Brain uploads.

Parsing untrusted PDF/DOCX runs in a short-lived child process with CPU-time and
memory limits and a wall-clock timeout, so a crafted file (zip bomb, pathological
PDF) can never block the API's event loop or exhaust the server's memory.

Run as a worker: `python -m lib.extract <filename>` with the file bytes on stdin;
prints the extracted text (UTF-8) on stdout. Exit 3 = rejected, 4 = unsupported.
"""

import asyncio
import io
import os
import sys
import zipfile

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_DOCX_UNCOMPRESSED = 40 * 1024 * 1024  # total decompressed size of the DOCX archive
MAX_DOCX_ENTRIES = 3000
MAX_PDF_PAGES = 200
MAX_TEXT_CHARS = 200_000
TIMEOUT_SECONDS = 20
CPU_SECONDS = 15
MEMORY_BYTES = 768 * 1024 * 1024
TEXT_SUFFIXES = (".txt", ".md", ".csv", ".json")
SUPPORTED = (".pdf", ".docx", *TEXT_SUFFIXES)

_slots = asyncio.Semaphore(2)  # at most two parses at once per API worker


class ExtractionError(Exception):
    """detail = {reason, message, fix} — shown verbatim to the founder."""

    def __init__(self, status: int, reason: str, message: str, fix: str):
        super().__init__(message)
        self.status, self.detail = status, {"reason": reason, "message": message, "fix": fix}


def _check_docx(data: bytes) -> None:
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        infos = zf.infolist()
        if len(infos) > MAX_DOCX_ENTRIES or sum(i.file_size for i in infos) > MAX_DOCX_UNCOMPRESSED:
            raise ValueError("archive too large when decompressed")


def extract_sync(filename: str, data: bytes) -> str:
    """The actual parsing — only ever called inside the sandboxed child process."""
    name = filename.lower()
    if name.endswith(".pdf"):
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        parts, size = [], 0
        for page in reader.pages[:MAX_PDF_PAGES]:
            text = page.extract_text() or ""
            parts.append(text)
            size += len(text)
            if size > MAX_TEXT_CHARS:
                break
        return "\n".join(parts)[:MAX_TEXT_CHARS]
    if name.endswith(".docx"):
        _check_docx(data)
        from docx import Document
        return "\n".join(p.text for p in Document(io.BytesIO(data)).paragraphs)[:MAX_TEXT_CHARS]
    return data.decode("utf-8", errors="replace")[:MAX_TEXT_CHARS]


def _limit_child() -> None:  # pragma: no cover - runs in the child before exec
    import resource
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS))
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_BYTES, MEMORY_BYTES))


async def extract_text(filename: str, data: bytes) -> str:
    name = (filename or "").lower()
    if not name.endswith(SUPPORTED):
        ext = name.rsplit(".", 1)[-1].upper() if "." in name else "this"
        fix = ("Old .doc files: open in Word or Google Docs and save as .docx or PDF." if name.endswith(".doc")
               else "Save or export it as PDF, Word (.docx), or plain text (.txt, .md, .csv, .json) and upload again.")
        raise ExtractionError(415, "unsupported_type", f"{ext} files can't be read by the Business Brain.", fix)
    if len(data) > MAX_UPLOAD_BYTES:
        raise ExtractionError(413, "too_large", f"This file is {len(data) / 1048576:.1f} MB — the limit is 5 MB.",
                              "Compress the PDF, remove images, or split it into smaller parts and upload each one.")
    if not data:
        raise ExtractionError(422, "empty", "This file is empty.", "Check you picked the right file, then upload it again.")
    if name.endswith(TEXT_SUFFIXES):
        return data.decode("utf-8", errors="replace")[:MAX_TEXT_CHARS]
    backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    async with _slots:
        proc = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "lib.extract", name, cwd=backend_dir, preexec_fn=_limit_child,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        try:
            out, _ = await asyncio.wait_for(proc.communicate(data), timeout=TIMEOUT_SECONDS)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            raise ExtractionError(422, "too_complex", "This document is too complex to read in time.",
                                  "Re-save it as a simpler PDF (File → Print → Save as PDF) or split it into smaller files.")
    if proc.returncode != 0:
        raise ExtractionError(422, "unreadable", "We couldn't open this file — it may be password-protected, damaged, or not really a "
                              f"{name.rsplit('.', 1)[-1].upper()} file.",
                              "Remove any password protection, re-save it from the original app, and upload again.")
    return out.decode("utf-8", errors="replace")


if __name__ == "__main__":  # child-process entry point
    try:
        sys.stdout.buffer.write(extract_sync(sys.argv[1], sys.stdin.buffer.read(MAX_UPLOAD_BYTES + 1)).encode("utf-8"))
    except Exception:
        sys.exit(3)
