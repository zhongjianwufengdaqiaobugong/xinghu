import os
import io
import uuid
import logging
from fastapi import UploadFile
from PIL import Image, ImageOps
from app.config import settings

logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}

# Magic bytes for allowed image formats
IMAGE_SIGNATURES = {
    b'\xff\xd8\xff': ".jpg",      # JPEG
    b'\x89PNG\r\n\x1a\n': ".png", # PNG
    b'GIF87a': ".gif",            # GIF87a
    b'GIF89a': ".gif",            # GIF89a
    b'RIFF': ".webp",             # WebP (starts with RIFF....WEBP)
}

def _validate_image_magic(content: bytes, ext: str) -> bool:
    """Validate file content matches expected image format by checking magic bytes."""
    for signature, sig_ext in IMAGE_SIGNATURES.items():
        if content[:len(signature)] == signature:
            if ext == ".jpeg":
                ext = ".jpg"
            if sig_ext == ".jpg" and ext in (".jpg", ".jpeg"):
                return True
            if sig_ext == ext:
                return True
            if sig_ext == ".webp" and ext == ".webp" and content[8:12] == b'WEBP':
                return True
    return False

async def save_upload_image(file: UploadFile, sub_dir: str) -> str:
    """Save uploaded image, return relative URL path."""
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"不支持的图片格式: {ext}")

    content = await file.read()
    if len(content) > settings.MAX_IMAGE_SIZE:
        raise ValueError("图片大小不能超过5MB")

    # Validate magic bytes to prevent disguised file uploads
    if not _validate_image_magic(content, ext):
        raise ValueError("文件内容与图片格式不符，请上传真实的图片文件")

    save_dir = os.path.join(settings.UPLOAD_DIR, sub_dir)
    os.makedirs(save_dir, exist_ok=True)

    filename = f"{uuid.uuid4().hex}{ext}"
    filepath = os.path.join(save_dir, filename)

    with open(filepath, "wb") as f:
        f.write(content)

    try:
        # Read into memory buffer first, then close file handle.
        # Pillow uses lazy loading - Image.open(filepath) keeps the file open.
        # Calling img.save(filepath) on the SAME path truncates the file
        # BEFORE Pillow reads pixel data, corrupting the image silently.
        with open(filepath, 'rb') as f:
            img = Image.open(io.BytesIO(f.read()))
        # Apply EXIF orientation so pixels match the intended display direction
        img = ImageOps.exif_transpose(img)
        # Resize if exceeds max dimension
        if img.width > 1920 or img.height > 1920:
            img.thumbnail((1920, 1920), Image.LANCZOS)
        # Always compress to save disk space and ensure EXIF is normalized
        img.save(filepath, quality=85, optimize=True)
    except Exception:
        logger.warning("图片处理失败: %s/%s", sub_dir, filename, exc_info=True)

    return f"/uploads/{sub_dir}/{filename}"
