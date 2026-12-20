import math
import os
import re
from io import BytesIO

import httpx
from PIL import Image, ImageDraw, ImageFont

CARD_SIZE = 1024
BRAND_TEXT = os.environ.get("BRAND_TEXT", "Powered by @SABBIR_XYZ10")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "image/png,image/jpeg,image/webp,*/*",
}

# API Key ছাড়া কাজ করা পাবলিক আইকন সোর্স
ICON_URL_TEMPLATES = [
    "https://raw.githubusercontent.com/90xExe/FreeFireAllIconBy90x/main/icons/{id}.png",
    "https://raw.githubusercontent.com/0xMe/ff-resources/main/pngs/300x300/{id}.png",
    "https://raw.githubusercontent.com/90xExe/FreeFireAllIconBy90x/main/pngs/{id}.png",
]

# রানটাইমে ফন্ট ডাউনলোড URL (Vercel-এ সিস্টেম ফন্ট থাকে না)
FONT_URLS = [
    "https://raw.githubusercontent.com/matplotlib/matplotlib/main/lib/matplotlib/mpl-data/fonts/ttf/DejaVuSans-Bold.ttf",
    "https://raw.githubusercontent.com/googlefonts/noto-fonts/main/hinted/ttf/NotoSansBengali/NotoSansBengali-Bold.ttf",
]

_FONT_CACHE: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}
_FONT_BYTES: dict[str, bytes] = {}


def _download_font_bytes(url: str) -> bytes | None:
    if url in _FONT_BYTES:
        return _FONT_BYTES[url]
    try:
        r = httpx.get(url, headers=HEADERS, timeout=10.0, follow_redirects=True)
        if r.status_code == 200 and len(r.content) > 10000:
            _FONT_BYTES[url] = r.content
            return r.content
    except Exception:
        pass
    return None


def _load_font(size: int, prefer_bengali: bool = False) -> ImageFont.FreeTypeFont:
    order = FONT_URLS[::-1] if prefer_bengali else FONT_URLS
    for url in order:
        key = (url, size)
        if key in _FONT_CACHE:
            return _FONT_CACHE[key]
        data = _download_font_bytes(url)
        if data:
            try:
                font = ImageFont.truetype(BytesIO(data), size=size)
                _FONT_CACHE[key] = font
                return font
            except Exception:
                continue
    return ImageFont.load_default()


def _hex_points(cx: float, cy: float, r: float):
    return [
        (cx + r * math.cos(math.radians(60 * i - 30)), cy + r * math.sin(math.radians(60 * i - 30)))
        for i in range(6)
    ]


def _draw_background() -> Image.Image:
    img = Image.new("RGBA", (CARD_SIZE, CARD_SIZE), (6, 18, 38, 255))
    draw = ImageDraw.Draw(img)

    # সেন্টার গ্লো (সায়ান/ব্লু)
    for r in range(460, 0, -12):
        alpha = int(70 * (1 - r / 460))
        draw.ellipse(
            [512 - r, 540 - r, 512 + r, 540 + r],
            fill=(10, 110, 170, alpha),
        )

    # টেক নেটওয়ার্ক গ্রিড
    for x in range(0, CARD_SIZE, 64):
        draw.line([(x, 0), (x, CARD_SIZE)], fill=(30, 130, 190, 28), width=1)
    for y in range(0, CARD_SIZE, 64):
        draw.line([(0, y), (CARD_SIZE, y)], fill=(30, 130, 190, 28), width=1)

    # সেন্টার গ্লোয়িং রিং
    draw.ellipse([220, 240, 804, 824], outline=(45, 195, 255, 180), width=4)
    draw.ellipse([236, 256, 788, 808], outline=(45, 195, 255, 90), width=2)

    # স্ট্যান্ডিং প্ল্যাটফর্ম (নিচে মাঝখানে)
    draw.ellipse([315, 825, 709, 885], fill=(15, 95, 150, 140), outline=(70, 220, 255, 220), width=3)

    # কর্নার ব্র্যাকেট
    c = (70, 210, 255, 170)
    draw.line([(28, 60), (28, 28), (90, 28)], fill=c, width=3)
    draw.line([(934, 28), (996, 28), (996, 60)], fill=c, width=3)
    draw.line([(28, 964), (28, 996), (90, 996)], fill=c, width=3)
    draw.line([(934, 996), (996, 996), (996, 964)], fill=c, width=3)

    return img


def _fetch_icon(item_id: str) -> Image.Image | None:
    if not item_id:
        return None
    item_id = str(item_id).strip()
    with httpx.Client(headers=HEADERS, timeout=6.0, follow_redirects=True) as client:
        for tpl in ICON_URL_TEMPLATES:
            url = tpl.format(id=item_id)
            try:
                r = client.get(url)
                if r.status_code == 200 and len(r.content) > 400:
                    im = Image.open(BytesIO(r.content)).convert("RGBA")
                    return im
            except Exception:
                continue
    return None


def _paste_inside_hex(canvas: Image.Image, icon: Image.Image | None, cx: int, cy: int, radius: int, label: str):
    draw = ImageDraw.Draw(canvas)
    outer = _hex_points(cx, cy, radius)
    inner = _hex_points(cx, cy, radius - 8)

    # হেক্সাগন ফ্রেম
    draw.polygon(outer, fill=(18, 165, 205, 225), outline=(90, 230, 255, 255))
    draw.polygon(inner, fill=(8, 38, 68, 235))

    if icon is not None:
        box = int(radius * 1.25)
        resized = icon.copy()
        resized.thumbnail((box, box), Image.LANCZOS)

        # হেক্সাগন মাস্ক
        mask = Image.new("L", (box, box), 0)
        mdraw = ImageDraw.Draw(mask)
        m_pts = _hex_points(box / 2, box / 2, box * 0.44)
        mdraw.polygon(m_pts, fill=255)

        layer = Image.new("RGBA", (box, box), (0, 0, 0, 0))
        ox = (box - resized.width) // 2
        oy = (box - resized.height) // 2
        layer.alpha_composite(resized, (ox, oy))
        layer.putalpha(mask)

        canvas.alpha_composite(layer, (int(cx - box / 2), int(cy - box / 2)))
    else:
        # আইকন না পেলে সুন্দর ফলব্যাক টেক্সট
        font = _load_font(16)
        draw.text((cx, cy - 10), label[:12].upper(), font=font, fill=(140, 225, 255), anchor="mm")
        draw.text((cx, cy + 12), f"#{label[-6:]}", font=_load_font(13), fill=(180, 220, 245), anchor="mm")


def _draw_heart(draw: ImageDraw.ImageDraw, cx: int, cy: int, size: int, fill=(255, 90, 130, 255)):
    r = size // 4
    draw.ellipse([cx - 2 * r, cy - r, cx, cy + r], fill=fill)
    draw.ellipse([cx, cy - r, cx + 2 * r, cy + r], fill=fill)
    draw.polygon([(cx - 2 * r, cy + r // 3), (cx + 2 * r, cy + r // 3), (cx, cy + size)], fill=fill)


def _clean_nickname(nick: str) -> str:
    nick = (nick or "").strip()
    if not nick:
        return "Player"
    # যদি ফন্টে বাংলা রেন্ডারিং সমস্যা করে, শুধু প্রিন্টেবল রাখা হবে
    return nick


def make_outfit_card(
    uid: str,
    nickname: str,
    level,
    likes: int,
    character_id="",
    outfit_id="",
    weapon_id="",
    avatar_id="",
    banner_id="",
    extra_ids=None,
) -> bytes:
    canvas = _draw_background()
    draw = ImageDraw.Draw(canvas)

    nick = _clean_nickname(nickname)
    # বাংলা থাকলে বাংলা সাপোর্টেড ফন্ট আগে ট্রাই করবে
    has_non_ascii = any(ord(ch) > 127 for ch in nick)
    font_header = _load_font(24, prefer_bengali=has_non_ascii)
    font_small = _load_font(18)

    # ------------------------------------------------------------
    # ১. উপরের হেডার পিল (নিকনেম · Level · ♥ Likes · UID)
    # ------------------------------------------------------------
    left_text = f"{nick} · Level {level} · "
    right_text = f" {likes:,} · UID {uid}"

    try:
        w1 = draw.textlength(left_text, font=font_header)
        w2 = draw.textlength(right_text, font=font_header)
    except Exception:
        w1, w2 = len(left_text) * 13, len(right_text) * 13

    heart_space = 26
    total_w = int(w1 + heart_space + w2)
    pad_x, pad_y = 26, 12
    pill_w = total_w + pad_x * 2
    pill_h = 56
    px = (CARD_SIZE - pill_w) // 2
    py = 22

    draw.rounded_rectangle(
        [px, py, px + pill_w, py + pill_h],
        radius=28,
        fill=(6, 22, 44, 215),
        outline=(65, 200, 255, 210),
        width=2,
    )

    ty = py + (pill_h - 26) // 2
    draw.text((px + pad_x, ty), left_text, font=font_header, fill=(255, 255, 255, 255))
    hx = int(px + pad_x + w1 + heart_space // 2)
    _draw_heart(draw, hx, ty + 10, 16)
    draw.text((int(px + pad_x + w1 + heart_space), ty), right_text, font=font_header, fill=(255, 255, 255, 255))

    # ------------------------------------------------------------
    # ২. আইটেম আইকন সংগ্রহ ও স্লট বসানো
    # ------------------------------------------------------------
    extra_ids = list(extra_ids or [])
    # স্লট ভর্তি করার জন্য ক্রম
    ordered_ids = [x for x in [avatar_id, outfit_id, *extra_ids, banner_id] if x]
    # ডুপ্লিকেট বাদ
    seen = set()
    clean_extras = []
    for x in ordered_ids:
        sx = str(x)
        if sx not in seen:
            seen.add(sx)
            clean_extras.append(sx)

    while len(clean_extras) < 6:
        clean_extras.append("")

    # বাম দিকের ৪টি হেক্সাগন
    left_slots = [
        (195, 225, 88, clean_extras[0]),
        (165, 425, 88, clean_extras[1]),
        (165, 625, 88, clean_extras[2]),
        (195, 825, 88, clean_extras[3]),
    ]
    for cx, cy, rad, iid in left_slots:
        icon = _fetch_icon(iid) if iid else None
        _paste_inside_hex(canvas, icon, cx, cy, rad, iid or "ITEM")

    # ডান দিকের উপরের ২টি হেক্সাগন
    right_hex_slots = [
        (829, 225, 88, clean_extras[4]),
        (859, 425, 88, clean_extras[5]),
    ]
    for cx, cy, rad, iid in right_hex_slots:
        icon = _fetch_icon(iid) if iid else None
        _paste_inside_hex(canvas, icon, cx, cy, rad, iid or "ITEM")

    # ডান দিকের ওয়েপন বক্স (চওড়া রাউন্ডেড রেক্ট)
    wx1, wy1, wx2, wy2 = 645, 545, 975, 685
    draw.rounded_rectangle(
        [wx1, wy1, wx2, wy2],
        radius=22,
        fill=(8, 42, 78, 220),
        outline=(75, 215, 255, 230),
        width=3,
    )
    weapon_icon = _fetch_icon(weapon_id) if weapon_id else None
    if weapon_icon:
        weapon_icon.thumbnail((290, 105), Image.LANCZOS)
        canvas.alpha_composite(
            weapon_icon,
            (wx1 + (wx2 - wx1 - weapon_icon.width) // 2, wy1 + (wy2 - wy1 - weapon_icon.height) // 2),
        )
    else:
        draw.text(((wx1 + wx2) // 2, (wy1 + wy2) // 2), f"WEAPON {weapon_id or ''}", font=font_small, fill=(150, 225, 255), anchor="mm")

    # ডান দিকের নিচের হেক্সাগন
    bottom_right_id = clean_extras[0] if not clean_extras[5] else ""
    icon_br = _fetch_icon(bottom_right_id) if bottom_right_id else None
    _paste_inside_hex(canvas, icon_br, 829, 825, 88, bottom_right_id or "SKILL")

    # ------------------------------------------------------------
    # ৩. মাঝখানের বড় ক্যারেক্টার / অবতার
    # ------------------------------------------------------------
    center_icon = _fetch_icon(character_id) or _fetch_icon(avatar_id) or _fetch_icon(outfit_id)
    if center_icon:
        center_icon.thumbnail((380, 470), Image.LANCZOS)
        cx = (CARD_SIZE - center_icon.width) // 2
        cy = 835 - center_icon.height
        canvas.alpha_composite(center_icon, (cx, cy))
    else:
        draw.text((512, 520), "CHARACTER", font=_load_font(28), fill=(130, 215, 255), anchor="mm")

    # ------------------------------------------------------------
    # ৪. নিচের বাম দিকে ব্র্যান্ড ওয়াটারমার্ক
    # ------------------------------------------------------------
    font_brand = _load_font(22)
    try:
        bw = int(draw.textlength(BRAND_TEXT, font=font_brand))
    except Exception:
        bw = len(BRAND_TEXT) * 12
    draw.rounded_rectangle([16, 962, 16 + bw + 24, 1004], radius=8, fill=(4, 16, 34, 210))
    draw.text((28, 970), BRAND_TEXT, font=font_brand, fill=(160, 220, 255, 240))

    out = BytesIO()
    canvas.save(out, format="PNG", optimize=True)
    return out.getvalue()
