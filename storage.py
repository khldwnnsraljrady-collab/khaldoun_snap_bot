# storage.py
import os
import uuid
import mimetypes
import httpx

SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY", "")
SUPABASE_BUCKET = os.getenv("SUPABASE_BUCKET", "videos")


def _guess_ext(filename: str, content_type: str = "") -> str:
    ext = os.path.splitext(filename or "")[1].lstrip(".").lower()
    if ext:
        return ext
    if content_type:
        guess = mimetypes.guess_extension(content_type.split(";")[0].strip())
        if guess:
            return guess.lstrip(".")
    return "mp4"


async def upload_video_to_storage(
    file_bytes: bytes,
    original_filename: str,
    content_type: str = "video/mp4",
) -> tuple[str, str]:
    """
    يرفع الفيديو إلى Supabase Storage.
    يُعيد (storage_path, public_url).
    """
    if not SUPABASE_URL or not SUPABASE_SERVICE_KEY:
        raise RuntimeError("Supabase Storage is not configured")

    ext = _guess_ext(original_filename, content_type)
    storage_path = f"{uuid.uuid4().hex}.{ext}"

    url = f"{SUPABASE_URL}/storage/v1/object/{SUPABASE_BUCKET}/{storage_path}"

    headers = {
        "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}",
        "Content-Type": content_type or "video/mp4",
        "x-upsert": "true",
    }

    async with httpx.AsyncClient(timeout=120.0) as client:
        resp = await client.post(url, headers=headers, content=file_bytes)
        if resp.status_code not in (200, 201):
            raise RuntimeError(
                f"Storage upload failed: {resp.status_code} {resp.text}"
            )

    public_url = (
        f"{SUPABASE_URL}/storage/v1/object/public/"
        f"{SUPABASE_BUCKET}/{storage_path}"
    )
    return storage_path, public_url


async def delete_video_from_storage(storage_path: str) -> bool:
    if not SUPABASE_URL or not SUPABASE_SERVICE_KEY or not storage_path:
        return False

    url = f"{SUPABASE_URL}/storage/v1/object/{SUPABASE_BUCKET}/{storage_path}"
    headers = {"Authorization": f"Bearer {SUPABASE_SERVICE_KEY}"}

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.delete(url, headers=headers)
        return resp.status_code in (200, 204)
