import math
import os
import re
from concurrent.futures import ThreadPoolExecutor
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

ICON_TEMPLATES = [
    "https://raw.githubusercontent.com/90xExe/FreeFireAllIconBy90x/main/icons/{id}.png",
    "https://raw.githubusercontent.com/0xMe/ff-resources/main/pngs/300x300/{id}.png",
    "https://raw.githubusercontent.com/90xExe/FreeFireAllIconBy90x/main/pngs/{id}.png",
]

WEAPON_TEMPLATES = [
    "https://raw.githubusercontent.com/90xExe/FreeFireAllIconBy90x/main/icons/{id}.png",
    "https://raw.githubusercontent.com/90xExe/FreeFireAllIconBy90x/main/WEAPON/{id}.png",
    "https://raw.githubusercontent.com/0xMe/ff-resources/main/pngs/300x300/{id}.png",
    "https://freefiremobile-a.akamaihd.net/common/ItemIcon/{id}.png",
]

CHAR_TEMPLATES = [
    "https://raw.githubusercontent.com/90xExe/FreeFireAllIconBy90x/main/carecter/{id}.png",
    "https://raw.githubusercontent.com/90xExe/FreeFireAllIconBy90x/main/icons/{id}.png",
    "https://raw.githubusercontent.com/0xMe/ff-resources/main/pngs/300x300/{id}.png",
]

BANNER_TEMPLATES = [
    "https://raw.githubusercontent.com/90xExe/FreeFireAllIconBy90x/main/BANNERS/{id}.png",
    "https://raw.githubusercontent.com/90xExe/FreeFireAllIconBy90x/main/icons/{id}.png",
    "https://raw.githubusercontent.com/0xMe/ff-resources/main/pngs/300x300/{id}.png",
]

_FONT_BYTES: dict[str, bytes] = {}
_FONT_CACHE: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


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
    if bengali:
        return _load_font(size, bengali=False)
    return ImageFont.load_default()


def _trim_transparent(img: Image.Image) -> Image.Image:
    """স্বচ্ছ (transparent) খালি জায়গা আগ্রাসীভাবে কেটে আইকনকে বড় দেখায়।"""
    try:
        alpha = img.split()[-1]
        # খুব হালকা আলফাকেও বাদ দিতে থ্রেশহোল্ড
        alpha = alpha.point(lambda p: 255 if p > 8 else 0)
        bbox = alpha.getbbox()
        if bbox:
            return img.crop(bbox)
    except Exception:
        pass
    return img


def _fit_upscale(img: Image.Image, max_w: int, max_h: int, max_scale: float = 8.0) -> Image.Image:
    w, h = img.size
    if w <= 0 or h <= 0:
        return img
    scale = min(max_w / w, max_h / h, max_scale)
    new_w = max(1, int(w * scale))
    new_h = max(1, int(h * scale))
    if (new_w, new_h) != (w, h):
        return img.resize((new_w, new_h), Image.LANCZOS)
    return img


def _hex_points(cx: float, cy: float, r: float):
    return [
        (
            cx + r * math.cos(math.radians(60 * i - 30)),
            cy + r * math.sin(math.radians(60 * i - 30)),
        )
        for i in range(6)
    ]


def _draw_background() -> Image.Image:
    base = Image.new("RGBA", (CARD_SIZE, CARD_SIZE), (5, 17, 36, 255))

    glow = Image.new("RGBA", (CARD_SIZE, CARD_SIZE), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    cx, cy = 512, 515
    for r in range(440, 0, -8):
        t = 1.0 - (r / 440.0)
        alpha = int(95 * (t ** 1.6))
        gdraw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(18, 140, 205, alpha))
    base = Image.alpha_composite(base, glow)

    grid = Image.new("RGBA", (CARD_SIZE, CARD_SIZE), (0, 0, 0, 0))
    dr = ImageDraw.Draw(grid)
    for x in range(0, CARD_SIZE, 64):
        dr.line([(x, 0), (x, CARD_SIZE)], fill=(55, 170, 230, 38), width=1)
    for y in range(0, CARD_SIZE, 64):
        dr.line([(0, y), (CARD_SIZE, y)], fill=(55, 170, 230, 38), width=1)
    base = Image.alpha_composite(base, grid)

    draw = ImageDraw.Draw(base)
    draw.ellipse([215, 235, 809, 829], outline=(50, 205, 255, 210), width=4)
    draw.ellipse([232, 252, 792, 812], outline=(45, 180, 235, 110), width=2)

    draw.ellipse([320, 822, 704, 878], fill=(14, 78, 128, 255), outline=(90, 230, 255, 255), width=3)
    draw.ellipse([360, 836, 664, 868], fill=(24, 110, 170, 255))

    c = (85, 220, 255, 220)
    draw.line([(26, 70), (26, 26), (96, 26)], fill=c, width=3)
    draw.line([(928, 26), (998, 26), (998, 70)], fill=c, width=3)
    draw.line([(26, 954), (26, 998), (96, 998)], fill=c, width=3)
    draw.line([(928, 998), (998, 998), (998, 954)], fill=c, width=3)

    return base


def _fetch_icon_raw(item_id: str, templates: list[str], client: httpx.Client) -> Image.Image | None:
    if not item_id:
        return None
    item_id = str(item_id).strip()
    if not item_id or item_id in ("0", "None"):
        return None

    for tpl in templates:
        url = tpl.format(id=item_id)
        try:
            r = client.get(url)
            if r.status_code != 200 or len(r.content) < 400:
                continue
            im = Image.open(BytesIO(r.content)).convert("RGBA")
            im = _trim_transparent(im)
            if im.width < 16 or im.height < 16:
                continue
            return im
        except Exception:
            continue
    return None


def _draw_hex_slot(canvas: Image.Image, cx: int, cy: int, radius: int, icon: Image.Image | None):
    draw = ImageDraw.Draw(canvas)
    outer = _hex_points(cx, cy, radius)
    inner = _hex_points(cx, cy, radius - 8)

    draw.polygon(outer, fill=(16, 168, 210, 255))
    draw.line(outer + [outer[0]], fill=(110, 240, 255, 255), width=4)
    draw.polygon(inner, fill=(7, 34, 64, 255))

    if icon is not None:
        box = int(radius * 1.90)
        fitted = _fit_upscale(icon, int(box * 0.92), int(box * 0.92), max_scale=8.0)

        mask = Image.new("L", (box, box), 0)
        mdraw = ImageDraw.Draw(mask)
        mdraw.polygon(_hex_points(box / 2, box / 2, box * 0.48), fill=255)

        layer = Image.new("RGBA", (box, box), (0, 0, 0, 0))
        ox = (box - fitted.width) // 2
        oy = (box - fitted.height) // 2
        layer.alpha_composite(fitted, (ox, oy))
        layer.putalpha(mask)

        canvas.alpha_composite(layer, (int(cx - box / 2), int(cy - box / 2)))


def _draw_heart(draw: ImageDraw.ImageDraw, cx: int, cy: int, size: int, fill=(255, 90, 135, 255)):
    r = size // 4
    draw.ellipse([cx - 2 * r, cy - r, cx, cy + r], fill=fill)
    draw.ellipse([cx, cy - r, cx + 2 * r, cy + r], fill=fill)
    draw.polygon([(cx - 2 * r, cy + r // 3), (cx + 2 * r, cy + r // 3), (cx, cy + size)], fill=fill)


def _clean_nickname_for_header(nickname: str) -> tuple[str, bool]:
    nick = (nickname or "").strip()
    has_bengali = any("\u0980" <= ch <= "\u09FF" for ch in nick)
    if has_bengali:
        return nick, True
    cleaned = re.sub(r"[^\x20-\x7E]+", "", nick).strip()
    return (cleaned or "Player"), False


def _draw_header(canvas: Image.Image, nickname: str, level, likes: int, uid: str):
    draw = ImageDraw.Draw(canvas)

    nick_clean, has_bengali = _clean_nickname_for_header(nickname)
    font_nick = _load_font(24, bengali=has_bengali)
    font_latin = _load_font(24, bengali=False)

    seg_nick = nick_clean
    seg_mid1 = f" · Level {level} · "
    seg_likes = f" {likes:,} · UID {uid}"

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


def _draw_weapon_box(canvas: Image.Image, weapon_icon: Image.Image | None):
    draw = ImageDraw.Draw(canvas)
    wx1, wy1, wx2, wy2 = 640, 540, 986, 692

    draw.rounded_rectangle(
        [wx1, wy1, wx2, wy2],
        radius=22,
        fill=(8, 42, 78, 255),
        outline=(80, 220, 255, 255),
        width=3,
    )

    if weapon_icon is not None:
        fitted = _fit_upscale(weapon_icon, 330, 134, max_scale=8.0)
        canvas.alpha_composite(
            fitted,
            (wx1 + (wx2 - wx1 - fitted.width) // 2, wy1 + (wy2 - wy1 - fitted.height) // 2),
        )
    else:
        draw.text(((wx1 + wx2) // 2, (wy1 + wy2) // 2), "NO WEAPON SKIN", font=_load_font(17), fill=(120, 190, 230, 200), anchor="mm")


def make_outfit_card(
    uid: str,
    nickname: str,
    level,
    likes: int,
    character_id="",
    weapon_id="",
    pet_id="",
    clothes_ids=None,
    weapon_ids=None,
) -> bytes:
    canvas = _draw_background()

    clothes = [str(x) for x in (clothes_ids or []) if x]
    weapons = [str(x) for x in (weapon_ids or []) if x]
    if weapon_id and str(weapon_id) not in weapons:
        weapons.insert(0, str(weapon_id))

    # ৬টি হেক্সের জন্য আসল ক্লোথ (বড়) -> পেট
    hex_ids: list[str] = []
    for cid in clothes[:6]:
        if cid not in hex_ids:
            hex_ids.append(cid)
    while len(hex_ids) < 6:
        hex_ids.append("")

    bottom_right_id = str(pet_id) if pet_id else (clothes[6] if len(clothes) > 6 else "")
    weapon_target = weapons[0] if weapons else ""
    char_target = str(character_id) if character_id else ""

    fetch_plan = {}
    for idx, iid in enumerate(hex_ids):
        if iid:
            fetch_plan[f"hex_{idx}"] = (iid, ICON_TEMPLATES)
    if bottom_right_id:
        fetch_plan["pet"] = (bottom_right_id, ICON_TEMPLATES)
    if weapon_target:
        fetch_plan["weapon"] = (weapon_target, WEAPON_TEMPLATES)
    if char_target:
        fetch_plan["char"] = (char_target, CHAR_TEMPLATES)

    fetched: dict[str, Image.Image | None] = {}
    with httpx.Client(headers=HEADERS, timeout=5.0, follow_redirects=True) as client:
        def _task(key):
            iid, tpls = fetch_plan[key]
            return key, _fetch_icon_raw(iid, tpls, client)

        with ThreadPoolExecutor(max_workers=8) as ex:
            for key, img in ex.map(_task, list(fetch_plan.keys())):
                fetched[key] = img

    # স্লটগুলো আরও বড় (radius ৯৬)
    left_specs = [
        (178, 212, 96, 0),
        (155, 418, 96, 1),
        (155, 624, 96, 2),
        (178, 830, 96, 3),
    ]
    for cx, cy, rad, idx in left_specs:
        _draw_hex_slot(canvas, cx, cy, rad, fetched.get(f"hex_{idx}"))

    right_specs = [
        (846, 212, 96, 4),
        (868, 418, 96, 5),
    ]
    for cx, cy, rad, idx in right_specs:
        _draw_hex_slot(canvas, cx, cy, rad, fetched.get(f"hex_{idx}"))

    _draw_weapon_box(canvas, fetched.get("weapon"))
    _draw_hex_slot(canvas, 846, 830, 96, fetched.get("pet"))

    # মাঝখানের ক্যারেক্টার আরও বড়
    char_icon = fetched.get("char")
    if char_icon is not None:
        fitted = _fit_upscale(char_icon, 470, 590, max_scale=8.0)
        cx = (CARD_SIZE - fitted.width) // 2
        cy = 832 - fitted.height
        canvas.alpha_composite(fitted, (cx, cy))

    _draw_header(canvas, nickname or "Player", level or 1, int(likes or 0), uid)

    draw = ImageDraw.Draw(canvas)
    font_brand = _load_font(22, bengali=False)
    brand_clean = re.sub(r"[^\x20-\x7E]+", "", BRAND_TEXT).strip() or "Powered by @SABBIR_XYZ10"
    try:
        bw = int(draw.textlength(brand_clean, font=font_brand))
    except Exception:
        bw = len(brand_clean) * 12

    draw.rounded_rectangle(
        [16, 960, 16 + bw + 26, 1004],
        radius=10,
        fill=(4, 16, 34, 245),
        outline=(50, 150, 200, 180),
        width=1,
    )
    draw.text((29, 969), brand_clean, font=font_brand, fill=(165, 225, 255, 255))

    out = BytesIO()
    canvas.convert("RGB").save(out, format="PNG", optimize=True)
    return out.getvalue()


# ==================== /banner প্রোফাইল কার্ড ====================
def _circle_avatar(avatar: Image.Image | None, size: int) -> Image.Image:
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    if avatar is not None:
        fitted = _fit_upscale(avatar, size - 12, size - 12, max_scale=6.0)
        ox = (size - fitted.width) // 2
        oy = (size - fitted.height) // 2
        layer.alpha_composite(fitted, (ox, oy))

    mask = Image.new("L", (size, size), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse([2, 2, size - 3, size - 3], fill=255)
    layer.putalpha(mask)
    return layer


def make_banner_card(
    uid: str,
    nickname: str,
    level,
    guild_name: str,
    avatar_id="",
    banner_id="",
) -> bytes:
    W, H = 1024, 512
    base = Image.new("RGBA", (W, H), (8, 24, 46, 255))
    draw = ImageDraw.Draw(base)

    # গ্রেডিয়েন্ট ব্যাকগ্রাউন্ড
    for y in range(H):
        t = y / H
        r = int(8 + 18 * t)
        g = int(24 + 55 * t)
        b = int(46 + 95 * t)
        draw.line([(0, y), (W, y)], fill=(r, g, b, 255))

    # ব্যানার আইটেম ব্যাকগ্রাউন্ড (যদি পাওয়া যায়)
    fetched: dict[str, Image.Image | None] = {}
    with httpx.Client(headers=HEADERS, timeout=5.0, follow_redirects=True) as client:
        def _task(key, iid, tpls):
            return key, _fetch_icon_raw(iid, tpls, client)

        tasks = []
        if banner_id:
            tasks.append(("banner", str(banner_id), BANNER_TEMPLATES))
        if avatar_id:
            tasks.append(("avatar", str(avatar_id), ICON_TEMPLATES))

        with ThreadPoolExecutor(max_workers=4) as ex:
            futs = [ex.submit(_task, k, i, t) for k, i, t in tasks]
            for fut in futs:
                k, img = fut.result()
                fetched[k] = img

    banner_bg = fetched.get("banner")
    if banner_bg is not None:
        # ব্যানারকে চওড়া করে পুরো কার্ডে বসানো (ওপরের অংশে)
        bg_fit = _fit_upscale(banner_bg, W, 360, max_scale=6.0)
        base.alpha_composite(bg_fit, (0, 0))

    # বাম দিকে গোলাকার অ্যাভাটার
    avatar_img = _circle_avatar(fetched.get("avatar"), 210)
    ax, ay = 48, 150
    # গ্লো রিং
    draw.ellipse([ax - 8, ay - 8, ax + 218, ay + 218], outline=(80, 225, 255, 255), width=5)
    base.alpha_composite(avatar_img, (ax, ay))

    # ডান দিকে নাম, গিল্ড, লেভেল
    nick_clean, has_bengali = _clean_nickname_for_header(nickname)
    font_name = _load_font(52, bengali=has_bengali)
    font_guild = _load_font(28, bengali=False)
    font_level = _load_font(24, bengali=False)

    text_x = 300
    draw.text((text_x, 135), nick_clean, font=font_name, fill=(255, 255, 255, 255))

    guild_clean = re.sub(r"[^\x20-\x7E]+", "", guild_name or "").strip()
    if guild_clean:
        draw.text((text_x, 215), guild_clean, font=font_guild, fill=(160, 225, 255, 255))

    draw.rounded_rectangle(
        [text_x, 290, text_x + 190, 340],
        radius=14,
        fill=(6, 30, 58, 230),
        outline=(80, 220, 255, 220),
        width=2,
    )
    draw.text((text_x + 95, 315), f"Lv.{level}", font=font_level, fill=(255, 255, 255, 255), anchor="mm")

    # UID ছোট করে নিচে
    draw.text((text_x, 370), f"UID {uid}", font=_load_font(18), fill=(160, 200, 230, 220))

    # ব্র্যান্ড ফুটার
    font_brand = _load_font(20, bengali=False)
    brand_clean = re.sub(r"[^\x20-\x7E]+", "", BRAND_TEXT).strip() or "Powered by @SABBIR_XYZ10"
    try:
        bw = int(draw.textlength(brand_clean, font=font_brand))
    except Exception:
        bw = len(brand_clean) * 11
    draw.rounded_rectangle([16, H - 54, 16 + bw + 24, H - 14], radius=8, fill=(4, 16, 34, 220))
    draw.text((28, H - 46), brand_clean, font=font_brand, fill=(165, 225, 255, 255))

    out = BytesIO()
    base.convert("RGB").save(out, format="PNG", optimize=True)
    return out.getvalue()
