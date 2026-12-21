import uuid
from pathlib import Path
from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = 50_000_000
ALLOWED_EXT = {"jpg", "jpeg", "png"}
MAX_SIDE = 1600


class ImageError(Exception):
    pass


def save_upload(file_storage, user_id, upload_root):
    """Validate + re-encode the upload as a sanitised JPEG with a random name.
    Returns the path relative to upload_root."""
    if not file_storage or not file_storage.filename:
        raise ImageError("Please choose a leaf image.")
    ext = file_storage.filename.rsplit(".", 1)[-1].lower() if "." in file_storage.filename else ""
    if ext not in ALLOWED_EXT:
        raise ImageError("Only JPG, JPEG and PNG images are allowed.")
    try:
        img = Image.open(file_storage.stream)
        if img.format not in ("JPEG", "PNG"):
            raise ImageError("File content is not a valid JPG/PNG image.")
        img.verify()
        file_storage.stream.seek(0)
        img = ImageOps.exif_transpose(Image.open(file_storage.stream)).convert("RGB")
    except ImageError:
        raise
    except Exception:
        raise ImageError("The file is not a valid image or is corrupted.")
    if min(img.size) < 32:
        raise ImageError("Image is too small (minimum 32x32 pixels).")
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    rel = Path(str(user_id)) / f"{uuid.uuid4().hex}.jpg"
    dest = Path(upload_root) / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest, "JPEG", quality=92)
    return rel.as_posix()


def delete_image(upload_root, rel):
    try:
        p = (Path(upload_root) / rel).resolve()
        if Path(upload_root).resolve() in p.parents:
            p.unlink(missing_ok=True)
    except OSError:
        pass
