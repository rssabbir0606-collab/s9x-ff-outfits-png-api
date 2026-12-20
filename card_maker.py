"""
Outfit showcase card generator.
Base card: Free Fire community outfit image API (hexagon layout + character + weapon).
Overlay: custom header pill (name · level · likes · UID) + brand footer.
"""
import os
from io import BytesIO

import httpx
from PIL import Image, ImageDraw, ImageFont

CARD_SIZE = 1024

# বেস কার্ড সোর্স (env দিয়ে বদলানো যাবে)
OUTFIT_IMAGE_API = os.environ.get(
    "OUTFIT_IMAGE_API",
    "https://discordbot.freefirecommunity.com/outfit_image_api",
)

# নিচের ব্র্যান্ড টেক্সট (env দিয়ে বদলানো যাবে)
BRAND_TEXT = os.environ.get("BRAND_TEXT", "Powered by @SABBIR_XYZ10")

_FONT_CANDIDATES = [
    "assets/fonts/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
]


def _load_font(size: int):
    # Pillow >= 10.1: বিল্ট-ইন স্কেলেবল ফন্ট, আলাদা ফাইল লাগে না
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        pass
    for path in _FONT_CANDIDATES:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def _fetch_base_card(uid: str, region: str) -> Image.Image:
    """UID দিয়ে সম্পূর্ণ আউটফিট কার্ড (হেক্সাগন + ক্যারেক্টার + ওয়েপন) আনে।"""
    last_error = None

    for reg in (region, region.lower(), region.upper(), "BD"):
        try:
            r = httpx.get(
                OUTFIT_IMAGE_API,
                params={"uid": uid, "region": reg},
                timeout=15.0,
            )
            if r.status_code != 200 or len(r.content) < 1000:
                last_error = f"HTTP {r.status_code}"
                continue

            img = Image.open(BytesIO(r.content)).convert("RGBA")
            if img.size != (CARD_SIZE, CARD_SIZE):
                img = img.resize((CARD_SIZE, CARD_SIZE), Image.LANCZOS)
            return img
        except Exception as e:
            last_error = str(e)
            continue

    # ফলব্যাক: বেস ইমেজ না এলে ক্র্যাশ না করে ডার্ক ক্যানভাস রিটার্ন করবে
    img = Image.new("RGBA", (CARD_SIZE, CARD_SIZE), (8, 22, 45, 255))
    draw = ImageDraw.Draw(img)
    draw.text(
        (CARD_SIZE // 2, CARD_SIZE // 2),
        f"Outfit image unavailable\nUID {uid}",
        font=_load_font(28),
        fill=(159, 216, 255, 230),
        anchor="mm",
    )
    return img


def _draw_header_pill(canvas: Image.Image, nickname: str, level, likes: int, uid: str):
    """উপরে গোল-কোণা পিল: 'Name · Level 67 · ♥ 7,824 · UID 5658488743'"""
    draw = ImageDraw.Draw(canvas)
    text = f"{nickname} · Level {level} · ♥ {likes:,} · UID {uid}"
    font = _load_font(24)

    try:
        bbox = draw.textbbox((0, 0), text, font=font)
    except Exception:
        bbox = (0, 0, len(text) * 14, 30)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]

    pad_x, pad_y = 30, 14
    pill_w = tw + pad_x * 2
    pill_h = th + pad_y * 2
    x = (CARD_SIZE - pill_w) // 2
    y = 18

    draw.rounded_rectangle(
        [x, y, x + pill_w, y + pill_h],
        radius=pill_h // 2,
        fill=(7, 20, 38, 205),
        outline=(57, 198, 255, 170),
        width=2,
    )
    draw.text(
        (x + pad_x, y + pad_y - bbox[1]),
        text,
        font=font,
        fill=(255, 255, 255, 255),
    )


def _draw_brand_footer(canvas: Image.Image):
    """নিচে বাম দিকে 'Powered by @SABBIR_XYZ10' — পুরনো ব্র্যান্ড টেক্সট ঢেকে দেয়।"""
    draw = ImageDraw.Draw(canvas)
    font = _load_font(26)

    try:
        bbox = draw.textbbox((0, 0), BRAND_TEXT, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    except Exception:
        bbox = (0, 0, len(BRAND_TEXT) * 14, 30)
        tw, th = bbox[2], bbox[3]

    pad_x, pad_y = 14, 8
    x1 = 14
    y1 = CARD_SIZE - th - pad_y * 2 - 14
    x2 = x1 + tw + pad_x * 2
    y2 = CARD_SIZE - 14

    # বেস কার্ডের পুরনো ওয়াটারমার্ক ঢাকতে ডার্ক রাউন্ডেড ব্যাকগ্রাউন্ড
    draw.rounded_rectangle(
        [x1, y1, x2, y2],
        radius=10,
        fill=(4, 14, 30, 210),
    )
    draw.text(
        (x1 + pad_x, y1 + pad_y - bbox[1]),
        BRAND_TEXT,
        font=font,
        fill=(159, 216, 255, 235),
    )


def make_outfit_card(uid: str, region: str, nickname: str, level, likes) -> bytes:
    """সম্পূর্ণ কার্ড তৈরি করে PNG bytes রিটার্ন করে।"""
    canvas = _fetch_base_card(uid, region)
    _draw_header_pill(canvas, nickname, level, int(likes or 0), uid)
    _draw_brand_footer(canvas)

    out = BytesIO()
    canvas.save(out, format="PNG", optimize=True)
    return out.getvalue()