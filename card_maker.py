import hashlib
import math
import os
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

LATIN_FONT_URL = (
    "https://raw.githubusercontent.com/matplotlib/matplotlib/main/"
    "lib/matplotlib/mpl-data/fonts/ttf/DejaVuSans-Bold.ttf"
)
BENGALI_FONT_URL = (
    "https://raw.githubusercontent.com/googlefonts/noto-fonts/main/"
    "hinted/ttf/NotoSansBengali/NotoSansBengali-Bold.ttf"
)

ICON_SOURCES = [
    "https://raw.githubusercontent.com/90xExe/FreeFireAllIconBy90x/main/icons/{id}.png",
    "https://raw.githubusercontent.com/90xExe/FreeFireAllIconBy90x/main/carecter/{id}.png",
    "https://raw.githubusercontent.com/90xExe/FreeFireAllIconBy90x/main/pngs/{id}.png",
]

_FONT_BYTES: dict[str, bytes] = {}
_FONT_CACHE: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}
_NOTDEF_CACHE: dict[tuple[str, int], tuple] = {}


def _download(url: str) -> bytes | None:
    if url in _FONT_BYTES:
        return _FONT_BYTES[url]
    try:
        r = httpx.get(url, headers=HEADERS, timeout=10.0, follow_redirects=True)
        if r.status_code == 200 and len(r.content) > 5000:
            _FONT_BYTES[url] = r.content
            return r.content
    except Exception:
        pass
    return None


def _load_font(size: int, bengali: bool = False) -> ImageFont.FreeTypeFont:
    url = BENGALI_FONT_URL if bengali else LATIN_FONT_URL
    key = (url, size)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]

    data = _download(url)
    if data:
        try:
            font = ImageFont.truetype(BytesIO(data), size=size)
            _FONT_CACHE[key] = font
            return font
        except Exception:
            pass

    # ফলব্যাক: ইংরেজি ফন্ট
    if bengali:
        return _load_font(size, bengali=False)
    return ImageFont.load_default()


def _glyph_signature(font: ImageFont.FreeTypeFont, ch: str):
    try:
        mask = font.getmask(ch)
        return (mask.size, bytes(mask))
    except Exception:
        return ((0, 0), b"")


def _notdef_signature(font: ImageFont.FreeTypeFont, key):
    if key in _NOTDEF_CACHE:
        return _NOTDEF_CACHE[key]
    sig = _glyph_signature(font, "\uFFFD")
    _NOTDEF_CACHE[key] = sig
    return sig


def _filter_supported(text: str, font: ImageFont.FreeTypeFont, font_key) -> str:
    notdef = _notdef_signature(font, font_key)
    out = []
    for ch in text:
        if ch.isspace():
            out.append(" ")
            continue
        sig = _glyph_signature(font, ch)
        if sig != notdef and sig[0] != (0, 0):
            out.append(ch)
    cleaned = "".join(out).strip()
    return cleaned


def _hex_points(cx: float, cy: float, r: float):
    return [
        (
            cx + r * math.cos(math.radians(60 * i - 30)),
            cy + r * math.sin(math.radians(60 * i - 30)),
        )
        for i in range(6)
    ]


def _fit_upscale(img: Image.Image, max_w: int, max_h: int, max_scale: float = 4.0) -> Image.Image:
    w, h = img.size
    if w <= 0 or h <= 0:
        return img
    scale = min(max_w / w, max_h / h, max_scale)
    new_w = max(1, int(w * scale))
    new_h = max(1, int(h * scale))
    if (new_w, new_h) != (w, h):
        return img.resize((new_w, new_h), Image.LANCZOS)
    return img


def _draw_background() -> Image.Image:
    base = Image.new("RGBA", (CARD_SIZE, CARD_SIZE), (5, 17, 36, 255))

    # ১. গ্লো লেয়ার (আলাদা লেয়ারে এঁকে composite—তাই ট্রান্সপারেন্ট ছিদ্র হবে না)
    glow = Image.new("RGBA", (CARD_SIZE, CARD_SIZE), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    cx, cy = 512, 515
    for r in range(440, 0, -8):
        t = 1.0 - (r / 440.0)
        alpha = int(95 * (t ** 1.6))
        gdraw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(18, 140, 205, alpha))
    base = Image.alpha_composite(base, glow)

    # ২. গ্রিড লেয়ার
    grid = Image.new("RGBA", (CARD_SIZE, CARD_SIZE), (0, 0, 0, 0))
    dr = ImageDraw.Draw(grid)
    for x in range(0, CARD_SIZE, 64):
        dr.line([(x, 0), (x, CARD_SIZE)], fill=(55, 170, 230, 38), width=1)
    for y in range(0, CARD_SIZE, 64):
        dr.line([(0, y), (CARD_SIZE, y)], fill=(55, 170, 230, 38), width=1)
    base = Image.alpha_composite(base, grid)

    # ৩. রিং, প্ল্যাটফর্ম ও কর্নার ব্র্যাকেট (সরাসরি আঁকা, সব অপেক্ষাকৃত ওপাকে)
    draw = ImageDraw.Draw(base)
    draw.ellipse([215, 235, 809, 829], outline=(50, 205, 255, 210), width=4)
    draw.ellipse([232, 252, 792, 812], outline=(45, 180, 235, 110), width=2)

    # স্ট্যান্ডিং প্ল্যাটফর্ম
    draw.ellipse([325, 822, 699, 878], fill=(14, 78, 128, 255), outline=(90, 230, 255, 255), width=3)
    draw.ellipse([365, 836, 659, 868], fill=(24, 110, 170, 255))

    # কর্নার ব্র্যাকেট
    c = (85, 220, 255, 220)
    draw.line([(26, 70), (26, 26), (96, 26)], fill=c, width=3)
    draw.line([(928, 26), (998, 26), (998, 70)], fill=c, width=3)
    draw.line([(26, 954), (26, 998), (96, 998)], fill=c, width=3)
    draw.line([(928, 998), (998, 998), (998, 954)], fill=c, width=3)

    return base


_ICON_HASHES_USED: set[str] = set()


def _fetch_icon(item_id: str, prefer_character: bool = False) -> Image.Image | None:
    if not item_id:
        return None
    item_id = str(item_id).strip()
    if not item_id or item_id in ("0", "None"):
        return None

    sources = list(ICON_SOURCES)
    if prefer_character:
        sources = [ICON_SOURCES[1], ICON_SOURCES[0], ICON_SOURCES[2]]

    with httpx.Client(headers=HEADERS, timeout=6.0, follow_redirects=True) as client:
        for tpl in sources:
            url = tpl.format(id=item_id)
            try:
                r = client.get(url)
                if r.status_code != 200 or len(r.content) < 400:
                    continue

                h = hashlib.md5(r.content).hexdigest()
                if h in _ICON_HASHES_USED:
                    continue  # একই প্লেসহোল্ডার/ভুল আইকন বারবার আসা আটকায়

                im = Image.open(BytesIO(r.content)).convert("RGBA")
                if im.width < 24 or im.height < 24:
                    continue

                _ICON_HASHES_USED.add(h)
                return im
            except Exception:
                continue
    return None


def _draw_hex_slot(canvas: Image.Image, cx: int, cy: int, radius: int, icon: Image.Image | None, label: str):
    draw = ImageDraw.Draw(canvas)
    outer = _hex_points(cx, cy, radius)
    inner = _hex_points(cx, cy, radius - 8)

    # বাইরের গাঢ় সায়ান ফ্রেম
    draw.polygon(outer, fill=(16, 168, 210, 255))
    draw.line(outer + [outer[0]], fill=(110, 240, 255, 255), width=4)
    # ভেতরের ডার্ক ব্যাকগ্রাউন্ড
    draw.polygon(inner, fill=(7, 34, 64, 255))

    if icon is not None:
        box = int(radius * 1.45)
        fitted = _fit_upscale(icon, int(box * 0.78), int(box * 0.78), max_scale=4.0)

        mask = Image.new("L", (box, box), 0)
        mdraw = ImageDraw.Draw(mask)
        mdraw.polygon(_hex_points(box / 2, box / 2, box * 0.46), fill=255)

        layer = Image.new("RGBA", (box, box), (0, 0, 0, 0))
        ox = (box - fitted.width) // 2
        oy = (box - fitted.height) // 2
        layer.alpha_composite(fitted, (ox, oy))
        layer.putalpha(mask)

        canvas.alpha_composite(layer, (int(cx - box / 2), int(cy - box / 2)))
    else:
        font = _load_font(17)
        draw.text((cx, cy - 6), label, font=font, fill=(150, 225, 255, 255), anchor="mm")
        draw.text((cx, cy + 16), "OUTFIT", font=_load_font(12), fill=(100, 175, 215, 220), anchor="mm")


def _draw_heart(draw: ImageDraw.ImageDraw, cx: int, cy: int, size: int, fill=(255, 90, 135, 255)):
    r = size // 4
    draw.ellipse([cx - 2 * r, cy - r, cx, cy + r], fill=fill)
    draw.ellipse([cx, cy - r, cx + 2 * r, cy + r], fill=fill)
    draw.polygon([(cx - 2 * r, cy + r // 3), (cx + 2 * r, cy + r // 3), (cx, cy + size)], fill=fill)


def _draw_header(canvas: Image.Image, nickname: str, level, likes: int, uid: str):
    draw = ImageDraw.Draw(canvas)

    # নিকনেমে বাংলা থাকলে বাংলা ফন্ট, নাহলে ল্যাটিন; অসমর্থিত অক্ষর বাদ
    has_bengali = any("\u0980" <= ch <= "\u09FF" for ch in nickname)
    if has_bengali:
        font_nick = _load_font(24, bengali=True)
        nick_clean = _filter_supported(nickname, font_nick, (BENGALI_FONT_URL, 24))
    else:
        font_nick = _load_font(24, bengali=False)
        nick_clean = _filter_supported(nickname, font_nick, (LATIN_FONT_URL, 24))

    if not nick_clean:
        nick_clean = "Player"

    font_latin = _load_font(24, bengali=False)

    seg_nick = nick_clean
    seg_mid1 = f" · Level {level} · "
    seg_likes = f" {likes:,} · UID {uid}"

    # প্রস্থ হিসাব
    def tw(text, font):
        try:
            return int(draw.textlength(text, font=font))
        except Exception:
            return len(text) * 13

    w_nick = tw(seg_nick, font_nick)
    w_mid1 = tw(seg_mid1, font_latin)
    w_likes = tw(seg_likes, font_latin)
    heart_space = 24

    total_w = w_nick + w_mid1 + heart_space + w_likes
    pad_x, pill_h = 28, 54
    pill_w = total_w + pad_x * 2
    px = (CARD_SIZE - pill_w) // 2
    py = 22

    draw.rounded_rectangle(
        [px, py, px + pill_w, py + pill_h],
        radius=27,
        fill=(6, 22, 44, 245),
        outline=(75, 210, 255, 240),
        width=2,
    )

    ty = py + 13
    x = px + pad_x
    draw.text((x, ty), seg_nick, font=font_nick, fill=(255, 255, 255, 255))
    x += w_nick
    draw.text((x, ty), seg_mid1, font=font_latin, fill=(255, 255, 255, 255))
    x += w_mid1

    hx = x + heart_space // 2
    _draw_heart(draw, hx, ty + 9, 15)
    x += heart_space
    draw.text((x, ty), seg_likes, font=font_latin, fill=(255, 255, 255, 255))


def _draw_weapon_box(canvas: Image.Image, weapon_icon: Image.Image | None, label_id: str):
    draw = ImageDraw.Draw(canvas)
    wx1, wy1, wx2, wy2 = 648, 545, 982, 688

    draw.rounded_rectangle(
        [wx1, wy1, wx2, wy2],
        radius=22,
        fill=(8, 42, 78, 255),
        outline=(80, 220, 255, 255),
        width=3,
    )

    if weapon_icon is not None:
        fitted = _fit_upscale(weapon_icon, 285, 108, max_scale=5.0)
        canvas.alpha_composite(
            fitted,
            (wx1 + (wx2 - wx1 - fitted.width) // 2, wy1 + (wy2 - wy1 - fitted.height) // 2),
        )
    else:
        draw.text(((wx1 + wx2) // 2, (wy1 + wy2) // 2 - 8), "WEAPON", font=_load_font(19), fill=(150, 225, 255, 255), anchor="mm")
        draw.text(((wx1 + wx2) // 2, (wy1 + wy2) // 2 + 16), f"SKIN {label_id}", font=_load_font(13), fill=(100, 175, 215, 220), anchor="mm")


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
    pet_id="",
    skills=None,
) -> bytes:
    global _ICON_HASHES_USED
    _ICON_HASHES_USED = set()

    canvas = _draw_background()

    skills = [str(s) for s in (skills or []) if s and str(s) != str(character_id)]
    # ডুপ্লিকেট বাদ
    uniq_skills = []
    for s in skills:
        if s not in uniq_skills:
            uniq_skills.append(s)

    # স্লট ভর্তি করার আইটেম
    slot_ids = [
        avatar_id or "",
        uniq_skills[0] if len(uniq_skills) > 0 else "",
        uniq_skills[1] if len(uniq_skills) > 1 else "",
        outfit_id or (uniq_skills[2] if len(uniq_skills) > 2 else ""),
        banner_id or "",
        pet_id or (uniq_skills[3] if len(uniq_skills) > 3 else ""),
        uniq_skills[4] if len(uniq_skills) > 4 else "",
    ]
    slot_labels = ["AVATAR", "SKILL 1", "SKILL 2", "OUTFIT", "BANNER", "PET", "SKILL 3"]

    # বাম দিকের ৪টি হেক্স
    left_specs = [
        (175, 215, 86, slot_ids[0], slot_labels[0]),
        (155, 415, 86, slot_ids[1], slot_labels[1]),
        (155, 615, 86, slot_ids[2], slot_labels[2]),
        (175, 815, 86, slot_ids[3], slot_labels[3]),
    ]
    for cx, cy, rad, iid, lbl in left_specs:
        icon = _fetch_icon(iid) if iid else None
        _draw_hex_slot(canvas, cx, cy, rad, icon, lbl)

    # ডান দিকের উপরের ২টি হেক্স
    right_specs = [
        (845, 215, 86, slot_ids[4], slot_labels[4]),
        (865, 415, 86, slot_ids[5], slot_labels[5]),
    ]
    for cx, cy, rad, iid, lbl in right_specs:
        icon = _fetch_icon(iid) if iid else None
        _draw_hex_slot(canvas, cx, cy, rad, icon, lbl)

    # ওয়েপন বক্স
    weapon_icon = _fetch_icon(weapon_id, prefer_character=False) if weapon_id else None
    _draw_weapon_box(canvas, weapon_icon, str(weapon_id or ""))

    # ডান নিচের হেক্স
    br_icon = _fetch_icon(slot_ids[6]) if slot_ids[6] else None
    _draw_hex_slot(canvas, 845, 815, 86, br_icon, slot_labels[6])

    # মাঝখানের বড় ক্যারেক্টার (ঠিকমতো আপস্কেল করে প্ল্যাটফর্মের ওপর দাঁড় করানো)
    char_icon = _fetch_icon(character_id, prefer_character=True) if character_id else None
    if char_icon is None:
        char_icon = _fetch_icon(avatar_id, prefer_character=True) if avatar_id else None

    if char_icon is not None:
        fitted = _fit_upscale(char_icon, 320, 470, max_scale=5.0)
        cx = (CARD_SIZE - fitted.width) // 2
        cy = 828 - fitted.height
        canvas.alpha_composite(fitted, (cx, cy))

    # হেডার ও ব্র্যান্ড
    _draw_header(canvas, nickname or "Player", level or 1, int(likes or 0), uid)

    draw = ImageDraw.Draw(canvas)
    font_brand = _load_font(22, bengali=False)
    brand_clean = _filter_supported(BRAND_TEXT, font_brand, (LATIN_FONT_URL, 22)) or "Powered by @SABBIR_XYZ10"
    try:
        bw = int(draw.textlength(brand_clean, font=font_brand))
    except Exception:
        bw = len(brand_clean) * 12

    draw.rounded_rectangle([16, 960, 16 + bw + 26, 1004], radius=10, fill=(4, 16, 34, 245), outline=(50, 150, 200, 180), width=1)
    draw.text((29, 969), brand_clean, font=font_brand, fill=(165, 225, 255, 255))

    out = BytesIO()
    canvas.convert("RGB").save(out, format="PNG", optimize=True)
    return out.getvalue()
