from pathlib import Path
from uuid import uuid4

from django.core.files.storage import default_storage
from django.db import transaction
from django.http import FileResponse, Http404

TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
         ".gif": "image/gif", ".webp": "image/webp", ".pdf": "application/pdf"}


def save(upload):
    suffix = Path(upload.name).suffix.lower()
    if suffix not in TYPES and suffix not in {".xlsx", ".docx", ".csv", ".txt"}:
        suffix = ".bin"
    upload.seek(0)
    key = default_storage.save(f"uploads/{uuid4().hex}{suffix}", upload)
    return default_storage.url(key)


def discard(url):
    if url.startswith("/media/uploads/"):
        transaction.on_commit(lambda: default_storage.delete(url.removeprefix("/media/")))


def serve(request, key):
    if not default_storage.exists(key):
        raise Http404
    mime = TYPES.get(Path(key).suffix.lower(), "application/octet-stream")
    response = FileResponse(default_storage.open(key), content_type=mime,
                            as_attachment=not mime.startswith("image/"))
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    response["X-Content-Type-Options"] = "nosniff"
    return response
