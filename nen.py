"""Lõi nén ảnh của LUNA Image Tool. Chỉ cần Pillow, không dính tới giao diện nên dùng riêng được:

    from nen import nen_anh
    kq = nen_anh(anh, 200 * 1024)          # không vượt quá 200 KB
    open('ra.jpg', 'wb').write(kq['data'])
"""
from __future__ import annotations
from io import BytesIO
from PIL import Image, ImageCms, ImageOps

SAN = 25            # dưới mức này thì thu nhỏ ảnh thay vì nén thêm. 25 chọn theo số đo: ảnh chụp đẹp lên rõ, hình vẽ nét gần như không đổi
TRAN = 95
DUOI = {'jpg': '.jpg', 'webp': '.webp'}


def _ve_srgb(img: Image.Image) -> Image.Image:
    """Đổi hồ sơ màu (Display P3, Adobe RGB, CMYK...) về sRGB để màu không bị nhạt đi sau khi nén."""
    icc = img.info.get('icc_profile')
    if not icc or img.mode not in ('RGB', 'CMYK', 'L'):
        return img
    try:
        return ImageCms.profileToProfile(img, ImageCms.ImageCmsProfile(BytesIO(icc)), ImageCms.createProfile('sRGB'), outputMode='RGB')
    except (ImageCms.PyCMSError, OSError, ValueError):
        return img


def chuan_bi(img: Image.Image, giu_trong_suot: bool = False) -> Image.Image:
    """Xoay đúng chiều, đưa mọi kiểu ảnh về RGB 8 bit (hoặc RGBA nếu cần giữ nền trong suốt)."""
    img = ImageOps.exif_transpose(img)
    if img.mode.startswith('I') or img.mode == 'F':
        # Ảnh xám 16/32 bit: convert thẳng sẽ cắt cụt mọi giá trị trên 255 thành trắng.
        img = img.convert('F')
        thap, cao = img.getextrema()
        he_so = 1 / 257 if thap >= 0 and 255 < cao <= 65535 else (1.0 if 0 <= thap and cao <= 255 else None)
        if he_so is None:
            khoang = max(cao - thap, 1e-9)
            img = img.point(lambda v: v * (255 / khoang) + (-thap * 255 / khoang))
        elif he_so != 1.0:
            img = img.point(lambda v: v * he_so + 0.0)
        return img.convert('L').convert('RGB')
    trong = img.mode in ('RGBA', 'LA', 'PA', 'RGBa', 'La') or 'transparency' in img.info
    if not trong:
        return _ve_srgb(img).convert('RGB')
    rgba = img.convert('RGBA')
    mau = rgba.convert('RGB')
    if img.info.get('icc_profile'):
        mau.info['icc_profile'] = img.info['icc_profile']
        mau = _ve_srgb(mau)
    alpha = rgba.getchannel('A')
    if giu_trong_suot and alpha.getextrema()[0] < 255:
        mau.putalpha(alpha)
        return mau
    nen = Image.new('RGB', rgba.size, (255, 255, 255))
    nen.paste(mau, mask=alpha)
    return nen


def ma_hoa(img: Image.Image, q: int, dinh_dang: str) -> bytes:
    b = BytesIO()
    if dinh_dang == 'webp':
        img.save(b, 'WEBP', quality=q, method=4)
    else:
        img.save(b, 'JPEG', quality=q, optimize=True, progressive=True)
    return b.getvalue()


def nen_anh(img: Image.Image, toi_da: int, dinh_dang: str = 'jpg', canh_dai: int = 0) -> dict:
    """Nén ảnh xuống không quá `toi_da` byte. Giữ chất lượng từ mức SAN trở lên, thiếu chỗ thì thu nhỏ ảnh."""
    if toi_da < 1024:
        raise ValueError('Dung lượng phải từ 1 KB trở lên')
    if dinh_dang not in DUOI:
        raise ValueError('Định dạng phải là jpg hoặc webp')
    goc = chuan_bi(img, giu_trong_suot=dinh_dang == 'webp')
    if canh_dai and max(goc.size) > canh_dai:
        goc.thumbnail((canh_dai, canh_dai), Image.Resampling.LANCZOS)
    lam, san = goc, SAN
    while len(thu := ma_hoa(lam, san, dinh_dang)) > toi_da:
        if max(lam.size) <= 64:                      # nhỏ lắm rồi: đành hạ chất lượng
            if san == 1:
                raise ValueError('Không thể nén ảnh này xuống mức yêu cầu')
            san = max(1, san - 20)
            continue
        # luôn thu nhỏ từ ảnh gốc, không thu nhỏ chồng lên ảnh đã thu nhỏ
        k = max(.35, min(.95, (toi_da / len(thu)) ** .5 * .98)) * lam.width / goc.width
        lam = goc.resize((max(1, round(goc.width * k)), max(1, round(goc.height * k))), Image.Resampling.LANCZOS)
    thap, cao, tot, data = san, TRAN, san, thu
    while thap < cao:
        q = (thap + cao + 1) // 2
        d = ma_hoa(lam, q, dinh_dang)
        if len(d) <= toi_da:
            thap, tot, data = q, q, d
        else:
            cao = q - 1
    return {'data': data, 'quality': tot, 'width': lam.width, 'height': lam.height}


def don_cho_du(data: bytes, dung: int) -> bytes:
    """Chế độ "đúng chính xác": thêm byte rỗng sau điểm kết thúc của JPG. Ảnh hiện ra không đổi."""
    if len(data) > dung:
        raise ValueError('Ảnh lớn hơn dung lượng cần độn')
    return data + bytes(dung - len(data))
