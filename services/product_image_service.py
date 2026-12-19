"""Lưu và truy xuất ảnh sản phẩm, độc lập với nghiệp vụ bán hàng."""
import io
import logging
import os
import re
import uuid
from pathlib import Path

from database import DB_PATH

IMAGE_URL_PREFIX = "/media/products/"
PRODUCT_IMAGE_DIR = Path(
    os.environ.get("TRAFFICJAM_PRODUCT_IMAGE_DIR", str(DB_PATH.parent / "product_images"))
).resolve()
MAX_IMAGES = 5
MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 16_000_000
MAX_DIMENSION = 1600
logger = logging.getLogger(__name__)


def list_product_images(conn, ma_sp):
    return [dict(row) for row in conn.execute(
        """SELECT ma_hinh_anh, ma_sp, duong_dan, mo_ta_alt, la_anh_dai_dien, thu_tu, nguon_trang, loai_anh
           FROM HINH_ANH_SP WHERE ma_sp = ? ORDER BY thu_tu, ma_hinh_anh""",
        (ma_sp,),
    )]


def cover_images(conn):
    return {row[0]: row[1] for row in conn.execute(
        "SELECT ma_sp, duong_dan FROM HINH_ANH_SP WHERE la_anh_dai_dien = 1"
    )}


def normalize_image(file):
    """Đọc có giới hạn, kiểm tra ảnh và mã hóa lại thành WebP."""
    try:
        from PIL import Image, ImageOps, UnidentifiedImageError
    except ImportError as exc:
        raise RuntimeError("Máy chủ chưa cài Pillow. Hãy cài requirements.txt.") from exc

    raw = file.read(MAX_IMAGE_BYTES + 1)
    if not raw or len(raw) > MAX_IMAGE_BYTES:
        raise ValueError("Ảnh phải có dung lượng trên 0 và không quá 5 MB.")
    try:
        with Image.open(io.BytesIO(raw)) as im:
            if im.format not in {"JPEG", "PNG", "WEBP"} or getattr(im, "is_animated", False):
                raise ValueError("Chỉ chấp nhận ảnh JPEG, PNG hoặc WebP tĩnh.")
            if im.width * im.height > MAX_PIXELS:
                raise ValueError("Ảnh vượt quá 16 triệu điểm ảnh.")
            im.load()
            image = ImageOps.exif_transpose(im)
            image.thumbnail((MAX_DIMENSION, MAX_DIMENSION))
            image = image.convert("RGBA" if "A" in image.getbands() or "transparency" in image.info else "RGB")
            output = io.BytesIO()
            image.save(output, "WEBP", quality=85)
            return output.getvalue()
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError("Tệp không phải hình ảnh hợp lệ hoặc đã bị hỏng.") from exc


def store_image(data):
    PRODUCT_IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    name = uuid.uuid4().hex + ".webp"
    path = PRODUCT_IMAGE_DIR / name
    f = path.open("xb")
    try:
        with f:
            f.write(data)
    except OSError:
        path.unlink(missing_ok=True)
        raise
    return IMAGE_URL_PREFIX + name


def remove_image_file(url):
    name = url.removeprefix(IMAGE_URL_PREFIX)
    if not url.startswith(IMAGE_URL_PREFIX) or not re.fullmatch(r"[a-f0-9]{32}\.webp", name):
        return
    try:
        (PRODUCT_IMAGE_DIR / name).unlink(missing_ok=True)
    except OSError:
        logger.warning("Không thể dọn tệp ảnh sản phẩm %s", name, exc_info=True)
