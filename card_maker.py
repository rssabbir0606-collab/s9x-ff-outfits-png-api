import os
from io import BytesIO
import httpx
from PIL import Image, ImageDraw, ImageFont

CARD_SIZE = 1024
OUTFIT_IMAGE_API = os.environ.get(
    "OUTFIT_IMAGE_API",
    "https://discordbot.freefirecommunity.com/outfit_image_api",
)
BRAND_TEXT = os.environ.get("BRAND_TEXT", "Powered by @SABBIR_XYZ10")

# ফায়ারওয়াল বাইপাসের জন্য আবশ্যক হেডার
BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "image/png,image/jpeg,*/*",
}

def _load_font(size: int):
    for path in [
        "assets/NotoSansBengali-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()

def _fetch_base_card(uid: str, region: str) -> Image.Image:
    for reg in (region, region.upper(), region.lower(), "BD"):
        try:
            r = httpx.get(
                OUTFIT_IMAGE_API,
                params={"uid": uid, "region": reg},
                headers=BROWSER_HEADERS,  # ← মূল ফিক্স
                timeout=15.0,
            )
            if r.status_code == 200 and len(r.content) > 1000:
                img = Image.open(BytesIO(r.content)).convert("RGBA")
                return img.resize((CARD_SIZE, CARD_SIZE), Image.LANCZOS)
        except Exception:
            continue
    # ফলব্যাক
    img = Image.new("RGBA", (CARD_SIZE, CARD_SIZE), (8, 22, 45, 255))
    return img

def make_outfit_card(uid: str, region: str, nickname: str, level, likes: int) -> bytes:
    canvas = _fetch_base_card(uid, region)
    draw = ImageDraw.Draw(canvas)
    font = _load_font(24)

    # হেডার পিল
    text = f"{nickname} · Level {level} · Likes {likes:,} · UID {uid}"
    try:
        bbox = draw.textbbox((0, 0), text, font=font)
    except Exception:
        bbox = (0, 0, len(text) * 14, 30)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad_x, pad_y = 30, 14
    x = (CARD_SIZE - (tw + pad_x * 2)) // 2
    y = 18
    draw.rounded_rectangle(
        [x, y, x + tw + pad_x * 2, y + th + pad_y * 2],
        radius=(th + pad_y * 2) // 2,
        fill=(7, 20, 38, 205),
        outline=(57, 198, 255, 170),
        width=2,
    )
    draw.text((x + pad_x, y + pad_y - bbox[1]), text, font=font, fill=(255, 255, 255))

    # ব্র্যান্ড ফুটার
    font_b = _load_font(26)
    try:
        bbox_b = draw.textbbox((0, 0), BRAND_TEXT, font=font_b)
        tw_b, th_b = bbox_b[2] - bbox_b[0], bbox_b[3] - bbox_b[1]
    except Exception:
        bbox_b = (0, 0, len(BRAND_TEXT) * 14, 30)
        tw_b, th_b = bbox_b[2], bbox_b[3]
    x1 = 14
    y1 = CARD_SIZE - th_b - 16 - 14
    draw.rounded_rectangle(
        [x1, y1, x1 + tw_b + 28, CARD_SIZE - 14],
        radius=10,
        fill=(4, 14, 30, 210),
    )
    draw.text(
        (x1 + 14, y1 + 8 - bbox_b[1]),
        BRAND_TEXT,
        font=font_b,
        fill=(159, 216, 255, 235),
    )

    out = BytesIO()
    canvas.save(out, format="PNG", optimize=True)
    return out.getvalue()
