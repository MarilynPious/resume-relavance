import fitz  # PyMuPDF
import docx2txt
import tempfile
import os
import re
from fastapi import UploadFile

async def extract_text_from_upload(upload_file: UploadFile) -> str:
    '''
    Accepts FastAPI UploadFile and returns cleaned, normalized plain text (lowercased).
    Supports: .pdf, .docx, .txt and fallbacks.
    '''
    if upload_file is None:
        return ""

    filename = (upload_file.filename or "").lower()
    content = await upload_file.read()

    raw = ""
    if filename.endswith(".pdf"):
        try:
            with fitz.open(stream=content, filetype="pdf") as doc:
                pages = [page.get_text("text") for page in doc]
                raw = " ".join(pages)
        except Exception:
            raw = ""
    elif filename.endswith(".docx"):
        # write to temp and use docx2txt
        tmp = tempfile.NamedTemporaryFile(suffix=".docx", delete=False)
        try:
            tmp.write(content)
            tmp.flush()
            tmp.close()
            raw = docx2txt.process(tmp.name) or ""
        finally:
            try:
                os.remove(tmp.name)
            except Exception:
                pass
    else:
        try:
            raw = content.decode("utf-8", errors="ignore")
        except Exception:
            raw = ""

    return normalize_text(raw)

def normalize_text(text: str) -> str:
    if not text:
        return ""
    t = text.replace("\r", " ").replace("\n", " ")
    t = re.sub(r"\s+", " ", t)
    return t.strip().lower()
