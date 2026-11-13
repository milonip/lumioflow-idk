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
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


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
        raise ExtractionError(415, "Supported files: PDF, DOCX, TXT, MD, CSV, JSON.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise ExtractionError(413, "File too large (max 5 MB).")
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
            raise ExtractionError(422, "This document took too long to read. Try a smaller or simpler file.")
    if proc.returncode != 0:
        raise ExtractionError(422, "Could not read this file. Is it a valid, non-encrypted document?")
    return out.decode("utf-8", errors="replace")


if __name__ == "__main__":  # child-process entry point
    try:
        sys.stdout.buffer.write(extract_sync(sys.argv[1], sys.stdin.buffer.read(MAX_UPLOAD_BYTES + 1)).encode("utf-8"))
    except Exception:
        sys.exit(3)
