import qrcode
import os
import io
from PIL import Image
from app.config import settings

def generate_qr_code(data: str, filename: str, sub_dir: str = "qrcodes") -> str:
    """Generate a QR code image and save it."""
    save_dir = os.path.join(settings.UPLOAD_DIR, sub_dir)
    os.makedirs(save_dir, exist_ok=True)

    qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10, border=4)
    qr.add_data(data)
    qr.make(fit=True)

    img = qr.make_image(fill_color="black", back_color="white")
    filepath = os.path.join(save_dir, filename)
    img.save(filepath)
    return f"/uploads/{sub_dir}/{filename}"

def generate_task_qr(task_id: int, org_code: str) -> str:
    """Generate QR code for a task entry point.
    【铁律】URL格式 /m/#/task-entry/{org_code}/{task_id} 是永久契约，绝对不能修改。
    """
    url = f"{settings.BASE_URL}/m/#/task-entry/{org_code}/{task_id}"
    filename = f"task_{org_code}_{task_id}.png"
    return generate_qr_code(url, filename, f"qrcodes/{org_code}")

def generate_asset_qr(asset_id: int, asset_code: str, org_code: str) -> str:
    """Generate QR code for an asset.
    【铁律】URL格式 /m/#/asset/{org_code}/{asset_id} 是永久契约，绝对不能修改。
    """
    url = f"{settings.BASE_URL}/m/#/asset/{org_code}/{asset_id}"
    filename = f"asset_{asset_code}.png"
    return generate_qr_code(url, filename, f"qrcodes/{org_code}")
