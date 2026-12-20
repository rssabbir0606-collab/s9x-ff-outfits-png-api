import math
import os
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO

import httpx
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from icon_map import fetch_icon, get_cdn_map, get_item_meta

CARD_SIZE = 1024
BANNER_W, BANNER_H = 1024, 384
BRAND_TEXT = os.environ.get("BRAND_TEXT", "Powered by @SABBIR_XYZ10")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "image/png,image/jpeg,image/webp,*/*",
}

# ফন্ট সোর্স (একবারই ডাউনলোড ও ক্যাশ)
LATIN_FONT_URLS = [
    "https://cdn.jsdelivr.net/gh/matplotlib/matplotlib@main/lib/matplotlib/mpl-data/fonts/ttf/DejaVuSans-Bold.ttf",
    "https://raw.githubusercontent.com/matplotlib/matplotlib/main/lib/matplotlib/mpl-data/fonts/ttf/DejaVuSans-Bold.ttf",
]
BENGALI_FONT_URLS = [
    "https://cdn.jsdelivr.net/gh/googlefonts/noto-fonts@main/hinted/ttf/NotoSansBengali/NotoSansBengali-Bold.ttf",
    "https://raw.githubusercontent.com/googlefonts/noto-fonts/main/hinted/ttf/NotoSansBengali/NotoSansBengali-Bold.ttf",
]
LOCAL_LATIN = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
    "assets/fonts/DejaVuSans-Bold.ttf",
]

_FONT_BYTES = {}
_FONT_CACHE = {}
_NOTDEF_CACHE = {}


def _download_bytes(urls):
    for url in urls:
        if url in _FONT_BYTES:
            return _FONT_BYTES[url]
        try:
            r = httpx.get(url, headers=HEADERS, timeout=8.0, follow_redirects=True)
            if r.status_code == 200 and len(r.content) > 5000:
                _FONT_BYTES[url] = r.content
                return r.content
        except Exception:
            continue
    return None


def _load_font(size: int, bengali: bool = False):
    key = ("bn" if bengali else "lat", size)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]

    if not bengali:
        for path in LOCAL_LATIN:
            if os.path.exists(path):
                try:
                    f = ImageFont.truetype(path, size=size)
                    _FONT_CACHE[key] = f
                    return f
                except Exception:
                    pass

    data = _download_bytes(BENGALI_FONT_URLS if bengali else LATIN_FONT_URLS)
    if data:
        try:
            f = ImageFont.truetype(BytesIO(data), size=size)
            _FONT_CACHE[key] = f
            return f
        except Exception:
            pass

    if bengali:
        return _load_font(size, bengali=False)

    try:
        f = ImageFont.load_default(size=size)
    except TypeError:
        f = ImageFont.load_default()
    _FONT_CACHE[key] = f
    return f


def _glyph_sig(font, ch):
    try:
        mask = font.getmask(ch)
        return (mask.size, bytes(mask))
    except Exception:
        return ((0, 0), b"")


def _notdef_sig(font, key):
    if key in _NOTDEF_CACHE:
        return _NOTDEF_CACHE[key]
    sig = _glyph_sig(font, "\uFFFD")
    _NOTDEF_CACHE[key] = sig
    return sig


def _sanitize_text(text: str, font, key) -> str:
    if not text:
        return ""
    notdef = _notdef_sig(font, key)
    out = []
    for ch in str(text):
        if ch.isspace():
            out.append(" ")
            continue
        sig = _glyph_sig(font, ch)
        if sig != notdef and sig[0] != (0, 0):
            out.append(ch)
    cleaned = "".join(out).strip()
    return cleaned


def _prep_text(text: str) -> tuple[str, bool]:
    raw = (text or "").strip()
    has_bn = any("\u0980" <= ch <= "\u09FF" for ch in raw)
    if not raw:
        return "Player", has_bn
    font = _load_font(24, bengali=has_bn)
    key = ("bn" if has_bn else "lat", 24)
    cleaned = _sanitize_text(raw, font, key)
    if not cleaned:
        cleaned = _sanitize_text(raw, _load_font(24, False), ("lat", 24)) or "Player"
        has_bn = False
    return cleaned, has_bn


def _hex_points(cx, cy, r):
    return [
        (
            cx + r * math.cos(math.radians(60 * i - 30)),
            cy + r * math.sin(math.radians(60 * i - 30)),
        )
        for i in range(6)
    ]


def _fit_upscale(img: Image.Image, max_w: int, max_h: int, max_scale: float = 8.0):
    w, h = img.size
    if w <= 0 or h <= 0:
        return img
    scale = min(max_w / w, max_h / h, max_scale)
    nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
    if (nw, nh) != (w, h):
        return img.resize((nw, nh), Image.LANCZOS)
    return img


def _vertical_gradient(size, top_color, bottom_color):
    w, h = size
    img = Image.new("RGBA", size)
    draw = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(1, h - 1)
        r = int(top_color[0] + (bottom_color[0] - top_color[0]) * t)
        g = int(top_color[1] + (bottom_color[1] - top_color[1]) * t)
        b = int(top_color[2] + (bottom_color[2] - top_color[2]) * t)
        draw.line([(0, y), (w, y)], fill=(r, g, b, 255))
    return img


def _glow_layer(size, shape_draw_fn, blur_radius=14):
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    shape_draw_fn(draw)
    if blur_radius > 0:
        layer = layer.filter(ImageFilter.GaussianBlur(blur_radius))
    return layer


# ============================================================
#                    OUTFIT SHOWCASE CARD
# ============================================================

def _outfit_background():
    base = _vertical_gradient((CARD_SIZE, CARD_SIZE), (4, 18, 40), (8, 36, 72))

    # সেন্টার গ্লো
    def draw_glow(d):
        d.ellipse([130, 150, 894, 914], fill=(20, 150, 220, 120))
    base = Image.alpha_composite(base, _glow_layer((CARD_SIZE, CARD_SIZE), draw_glow, 70))

    # সূক্ষ্ম গ্রিড
    grid = Image.new("RGBA", (CARD_SIZE, CARD_SIZE), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid)
    for x in range(0, CARD_SIZE, 48):
        gd.line([(x, 0), (x, CARD_SIZE)], fill=(80, 190, 240, 20), width=1)
    for y in range(0, CARD_SIZE, 48):
        gd.line([(0, y), (CARD_SIZE, y)], fill=(80, 190, 240, 20), width=1)
    base = Image.alpha_composite(base, grid)

    # সেন্টার রিং (গ্লো + ক্রিস্প)
    ring_size = (CARD_SIZE, CARD_SIZE)
    def draw_ring(d):
        d.ellipse([212, 232, 812, 832], outline=(40, 190, 255, 180), width=10)
    base = Image.alpha_composite(base, _glow_layer(ring_size, draw_ring, 16))

    rings = Image.new("RGBA", (CARD_SIZE, CARD_SIZE), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rings)
    rd.ellipse([212, 232, 812, 832], outline=(60, 210, 255, 235), width=4)
    rd.ellipse([232, 252, 792, 812], outline=(45, 175, 235, 120), width=2)
    # ফাইন ইননার হেক্স প্যাটার্ন (হালকা)
    cx, cy = 512, 532
    for rr in (200, 230, 260):
        pts = _hex_points(cx, cy, rr)
        rd.line(pts + [pts[0]], fill=(70, 190, 245, 45), width=2)
    base = Image.alpha_composite(base, rings)

    # নিচের প্ল্যাটফর্ম
    def draw_platform_glow(d):
        d.ellipse([312, 828, 712, 902], fill=(30, 180, 255, 180))
    base = Image.alpha_composite(base, _glow_layer((CARD_SIZE, CARD_SIZE), draw_platform_glow, 18))

    plat = Image.new("RGBA", (CARD_SIZE, CARD_SIZE), (0, 0, 0, 0))
    pd = ImageDraw.Draw(plat)
    pd.ellipse([322, 840, 702, 892], fill=(10, 62, 110, 230), outline=(95, 235, 255, 255), width=4)
    pd.ellipse([366, 852, 658, 880], fill=(22, 105, 165, 230))
    base = Image.alpha_composite(base, plat)

    # কর্নার ব্র্যাকেট
    brackets = Image.new("RGBA", (CARD_SIZE, CARD_SIZE), (0, 0, 0, 0))
    bd = ImageDraw.Draw(brackets)
    c = (90, 220, 255, 220)
    m, L = 26, 64
    bd.line([(m, m + L), (m, m), (m + L, m)], fill=c, width=3)
    bd.line([(CARD_SIZE - m - L, m), (CARD_SIZE - m, m), (CARD_SIZE - m, m + L)], fill=c, width=3)
    bd.line([(m, CARD_SIZE - m - L), (m, CARD_SIZE - m), (m + L, CARD_SIZE - m)], fill=c, width=3)
    bd.line([(CARD_SIZE - m - L, CARD_SIZE - m), (CARD_SIZE - m, CARD_SIZE - m), (CARD_SIZE - m, CARD_SIZE - m - L)], fill=c, width=3)
    base = Image.alpha_composite(base, brackets)
    return base


def _draw_hex_slot(canvas, cx, cy, radius, icon, rarity_color=None):
    # গ্লো
    def draw_glow(d):
        pts = _hex_points(cx, cy, radius + 2)
        d.polygon(pts, fill=(25, 180, 240, 190))
    canvas.alpha_composite(_glow_layer(canvas.size, draw_glow, 12))

    outer = _hex_points(cx, cy, radius)
    inner = _hex_points(cx, cy, radius - 9)
    draw = ImageDraw.Draw(canvas)

    border = (110, 240, 255, 255) if not rarity_color else rarity_color
    draw.polygon(outer, fill=(15, 140, 185, 255))
    draw.line(outer + [outer[0]], fill=border, width=4)
    draw.polygon(inner, fill=(6, 34, 66, 255))

    # ভেতরের হালকা হেক্স প্যাটার্ন
    pat = Image.new("RGBA", (int(radius * 2), int(radius * 2)), (0, 0, 0, 0))
    # ছোট খালি রাখা হলো—পারফরম্যান্সের জন্য; চাইলে যোগ করা যাবে

    if icon is not None:
        box = int(radius * 1.74)
        fitted = _fit_upscale(icon, int(box * 0.90), int(box * 0.90), 8.0)

        mask = Image.new("L", (box, box), 0)
        md = ImageDraw.Draw(mask)
        md.polygon(_hex_points(box / 2, box / 2, box * 0.47), fill=255)

        layer = Image.new("RGBA", (box, box), (0, 0, 0, 0))
        ox = (box - fitted.width) // 2
        oy = (box - fitted.height) // 2
        layer.alpha_composite(fitted, (ox, oy))
        layer.putalpha(mask)
        canvas.alpha_composite(layer, (int(cx - box / 2), int(cy - box / 2)))
    else:
        font = _load_font(16)
        draw.text((cx, cy), "ITEM", font=font, fill=(120, 200, 235, 180), anchor="mm")


def _draw_heart(draw, cx, cy, size, fill=(255, 95, 145, 255)):
    r = size // 4
    draw.ellipse([cx - 2 * r, cy - r, cx, cy + r], fill=fill)
    draw.ellipse([cx, cy - r, cx + 2 * r, cy + r], fill=fill)
    draw.polygon([(cx - 2 * r, cy + r // 3), (cx + 2 * r, cy + r // 3), (cx, cy + size)], fill=fill)


def _draw_header(canvas, nickname, level, likes, uid):
    draw = ImageDraw.Draw(canvas)
    nick_clean, has_bn = _prep_text(nickname)
    font_nick = _load_font(24, bengali=has_bn)
    font = _load_font(24, bengali=False)

    seg_nick = nick_clean
    seg_mid = f" · Level {level} · "
    seg_likes = f" {int(likes or 0):,} · UID {uid}"

    def tw(text, f):
        try:
            return int(draw.textlength(text, font=f))
        except Exception:
            return len(text) * 13

    w_nick = tw(seg_nick, font_nick)
    w_mid = tw(seg_mid, font)
    w_likes = tw(seg_likes, font)
    heart_space = 26

    total_w = w_nick + w_mid + heart_space + w_likes
    pad_x, pill_h = 30, 54
    pill_w = total_w + pad_x * 2
    px = (CARD_SIZE - pill_w) // 2
    py = 22

    # পিল গ্লো
    def draw_pill_glow(d):
        d.rounded_rectangle([px, py, px + pill_w, py + pill_h], radius=27, fill=(40, 190, 255, 110))
    canvas.alpha_composite(_glow_layer(canvas.size, draw_pill_glow, 12))

    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(
        [px, py, px + pill_w, py + pill_h],
        radius=27,
        fill=(5, 22, 44, 240),
        outline=(85, 220, 255, 235),
        width=2,
    )

    ty = py + 13
    x = px + pad_x
    draw.text((x, ty), seg_nick, font=font_nick, fill=(255, 255, 255, 255))
    x += w_nick
    draw.text((x, ty), seg_mid, font=font, fill=(255, 255, 255, 255))
    x += w_mid

    hx = x + heart_space // 2
    _draw_heart(draw, hx, ty + 9, 15)
    x += heart_space
    draw.text((x, ty), seg_likes, font=font, fill=(255, 255, 255, 255))


def _draw_weapon_box(canvas, icon):
    x1, y1, x2, y2 = 636, 540, 986, 692

    def draw_glow(d):
        d.rounded_rectangle([x1, y1, x2, y2], radius=24, fill=(30, 185, 250, 140))
    canvas.alpha_composite(_glow_layer(canvas.size, draw_glow, 16))

    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(
        [x1, y1, x2, y2],
        radius=22,
        fill=(7, 38, 72, 248),
        outline=(95, 230, 255, 255),
        width=3,
    )

    if icon is not None:
        fitted = _fit_upscale(icon, 325, 128, 8.0)
        canvas.alpha_composite(
            fitted,
            (x1 + (x2 - x1 - fitted.width) // 2, y1 + (y2 - y1 - fitted.height) // 2),
        )


def _draw_brand_footer(canvas):
    draw = ImageDraw.Draw(canvas)
    font = _load_font(22)
    brand_clean = _sanitize_text(BRAND_TEXT, font, ("lat", 22)) or "Powered by @SABBIR_XYZ10"
    try:
        bw = int(draw.textlength(brand_clean, font=font))
    except Exception:
        bw = len(brand_clean) * 12

    draw.rounded_rectangle(
        [16, 960, 16 + bw + 26, 1004],
        radius=10,
        fill=(4, 16, 34, 235),
        outline=(50, 150, 200, 170),
        width=1,
    )
    draw.text((29, 969), brand_clean, font=font, fill=(165, 225, 255, 255))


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
    extra_ids=None,
) -> bytes:
    get_cdn_map()
    get_item_meta()

    canvas = _outfit_background()

    clothes = [str(x) for x in (clothes_ids or []) if x]
    weapons = [str(x) for x in (weapon_ids or []) if x]
    if weapon_id and str(weapon_id) not in weapons:
        weapons.insert(0, str(weapon_id))
    extras = [str(x) for x in (extra_ids or []) if x]

    # ৬টি হেক্সের জন্য আসল ক্লোথ -> তারপর এক্সট্রা
    hex_ids = []
    for cid in clothes + extras:
        if cid not in hex_ids:
            hex_ids.append(cid)
        if len(hex_ids) >= 6:
            break
    while len(hex_ids) < 6:
        hex_ids.append("")

    pet_target = str(pet_id) if pet_id else ""
    weapon_target = weapons[0] if weapons else ""
    char_target = str(character_id) if character_id else ""

    plan = {}
    for idx, iid in enumerate(hex_ids[:6]):
        if iid:
            plan[f"hex_{idx}"] = (iid, False, False)
    if pet_target:
        plan["pet"] = (pet_target, False, False)
    if weapon_target:
        plan["weapon"] = (weapon_target, False, True)
    if char_target:
        plan["char"] = (char_target, True, False)

    fetched = {}
    with httpx.Client(headers=HEADERS, timeout=5.0, follow_redirects=True) as client:
        def task(key):
            iid, is_char, is_wep = plan[key]
            return key, fetch_icon(iid, client=client, prefer_character=is_char, prefer_weapon=is_wep)

        if plan:
            with ThreadPoolExecutor(max_workers=10) as ex:
                for key, img in ex.map(task, list(plan.keys())):
                    fetched[key] = img

    # বাম ৪টি হেক্স
    left_positions = [
        (178, 212, 98),
        (150, 418, 98),
        (150, 624, 98),
        (178, 830, 98),
    ]
    for idx, (cx, cy, rad) in enumerate(left_positions):
        _draw_hex_slot(canvas, cx, cy, rad, fetched.get(f"hex_{idx}"))

    # ডান উপরের ২টি হেক্স
    right_positions = [
        (846, 212, 98),
        (872, 418, 98),
    ]
    for i, (cx, cy, rad) in enumerate(right_positions, start=4):
        _draw_hex_slot(canvas, cx, cy, rad, fetched.get(f"hex_{i}"))

    # ওয়েপন বক্স
    _draw_weapon_box(canvas, fetched.get("weapon"))

    # ডান নিচের হেক্স (পেট/এক্সট্রা)
    _draw_hex_slot(canvas, 846, 830, 98, fetched.get("pet") or fetched.get("hex_5"))

    # মাঝখানের বড় ক্যারেক্টার
    char_icon = fetched.get("char")
    if char_icon is not None:
        fitted = _fit_upscale(char_icon, 500, 600, 8.0)
        cx = (CARD_SIZE - fitted.width) // 2
        cy = 838 - fitted.height
        canvas.alpha_composite(fitted, (cx, cy))

    _draw_header(canvas, nickname, level, likes, uid)
    _draw_brand_footer(canvas)

    out = BytesIO()
    canvas.convert("RGB").save(out, format="PNG", optimize=True)
    return out.getvalue()


# ============================================================
#                      PROFILE BANNER CARD
# ============================================================

def _banner_background():
    base = _vertical_gradient((BANNER_W, BANNER_H), (58, 84, 98), (92, 118, 130))

    # সফট সিনেমাটিক ব্লার প্যাচ
    patches = Image.new("RGBA", (BANNER_W, BANNER_H), (0, 0, 0, 0))
    pd = ImageDraw.Draw(patches)
    pd.ellipse([-150, -80, 500, 420], fill=(160, 185, 195, 70))
    pd.ellipse([550, -120, 1250, 420], fill=(35, 60, 75, 150))
    pd.rectangle([0, 250, BANNER_W, BANNER_H], fill=(15, 32, 45, 120))
    patches = patches.filter(ImageFilter.GaussianBlur(60))
    base = Image.alpha_composite(base, patches)

    # হালকা গ্রিড/ডায়াগোনাল শাইন
    lines = Image.new("RGBA", (BANNER_W, BANNER_H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lines)
    for x in range(-BANNER_H, BANNER_W, 64):
        ld.line([(x, 0), (x + BANNER_H, BANNER_H)], fill=(255, 255, 255, 12), width=1)
    base = Image.alpha_composite(base, lines)

    # নিচে হালকা ডার্ক ভিনিয়েট
    vig = Image.new("RGBA", (BANNER_W, BANNER_H), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vig)
    vd.rectangle([0, BANNER_H - 90, BANNER_W, BANNER_H], fill=(0, 10, 20, 110))
    vig = vig.filter(ImageFilter.GaussianBlur(20))
    base = Image.alpha_composite(base, vig)
    return base


def _rounded_avatar(img: Image.Image, size: int, radius: int) -> Image.Image:
    fitted = _fit_upscale(img, size - 10, size - 10, 8.0)
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ox = (size - fitted.width) // 2
    oy = (size - fitted.height) // 2
    layer.alpha_composite(fitted, (ox, oy))

    mask = Image.new("L", (size, size), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([0, 0, size - 1, size - 1], radius=radius, fill=255)
    layer.putalpha(mask)
    return layer


def make_banner_card(
    uid: str,
    nickname: str,
    level,
    guild_name: str = "",
    avatar_id: str = "",
    character_id: str = "",
    banner_id: str = "",
) -> bytes:
    get_cdn_map()
    get_item_meta()

    canvas = _banner_background()

    # অ্যাভাটার বা ক্যারেক্টার আইকন আনা
    fetched = {}
    with httpx.Client(headers=HEADERS, timeout=5.0, follow_redirects=True) as client:
        def task(key, iid, is_char):
            return key, fetch_icon(iid, client=client, prefer_character=is_char)

        tasks = []
        if avatar_id:
            tasks.append(("avatar", str(avatar_id), False))
        if character_id:
            tasks.append(("char", str(character_id), True))
        if tasks:
            with ThreadPoolExecutor(max_workers=3) as ex:
                futs = [ex.submit(task, k, i, c) for k, i, c in tasks]
                for fut in futs:
                    k, img = fut.result()
                    fetched[k] = img

    avatar_img = fetched.get("avatar") or fetched.get("char")

    # বাম দিকে অ্যাভাটার (রাউন্ডেড স্কয়ার + সাদা বর্ডার + গ্লো)
    av_size = 210
    radius = 18
    ax = 28
    ay = (BANNER_H - av_size) // 2

    # সাদা বর্ডারসহ গ্লো
    def draw_av_glow(d):
        d.rounded_rectangle(
            [ax - 8, ay - 8, ax + av_size + 8, ay + av_size + 8],
            radius=radius + 6,
            fill=(255, 255, 255, 130),
        )
    canvas.alpha_composite(_glow_layer(canvas.size, draw_av_glow, 12))

    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(
        [ax - 5, ay - 5, ax + av_size + 5, ay + av_size + 5],
        radius=radius + 4,
        fill=(240, 246, 250, 255),
    )
    draw.rounded_rectangle(
        [ax - 2, ay - 2, ax + av_size + 2, ay + av_size + 2],
        radius=radius + 2,
        fill=(180, 200, 210, 255),
    )

    if avatar_img is not None:
        av_layer = _rounded_avatar(avatar_img, av_size, radius)
        canvas.alpha_composite(av_layer, (ax, ay))
    else:
        draw.rounded_rectangle([ax, ay, ax + av_size, ay + av_size], radius=radius, fill=(25, 55, 80, 255))

    # ডান দিকে বড় নাম (সাদা, মোটা কালো স্ট্রোক)
    nick_clean, has_bn = _prep_text(nickname)
    text_x = ax + av_size + 34
    max_text_w = BANNER_W - text_x - 24

    font_size = 76
    font_name = _load_font(font_size, bengali=has_bn)
    while font_size > 36:
        try:
            tw = draw.textlength(nick_clean, font=font_name)
        except Exception:
            tw = len(nick_clean) * 34
        if tw <= max_text_w:
            break
        font_size -= 4
        font_name = _load_font(font_size, bengali=has_bn)

    # নামের ওপর হালকা শ্যাডো/গ্লো
    draw.text(
        (text_x, 86),
        nick_clean,
        font=font_name,
        fill=(255, 255, 255, 255),
        stroke_width=7,
        stroke_fill=(0, 0, 0, 255),
    )

    # গিল্ড / টিম লাইন
    if guild_name:
        guild_clean, _ = _prep_text(guild_name)
        font_guild = _load_font(38, bengali=False)
        draw.text(
            (text_x + 6, 208),
            f"TEAM  {guild_clean.upper()}",
            font=font_guild,
            fill=(255, 255, 255, 255),
            stroke_width=5,
            stroke_fill=(0, 0, 0, 255),
        )

    # ডান নিচে Lvl.XX ব্ল্যাক বক্স
    lvl_text = f"Lvl.{level}"
    font_lvl = _load_font(32, bengali=False)
    try:
        lw = int(draw.textlength(lvl_text, font=font_lvl))
    except Exception:
        lw = len(lvl_text) * 19
    box_w = lw + 30
    box_h = 50
    bx = BANNER_W - box_w - 14
    by = BANNER_H - box_h - 12
    draw.rectangle([bx, by, bx + box_w, by + box_h], fill=(0, 0, 0, 255))
    draw.text((bx + 15, by + 8), lvl_text, font=font_lvl, fill=(255, 255, 255, 255))

    # নিচে বাম দিকে ওয়াটারমার্ক
    font_brand = _load_font(20)
    brand_clean = _sanitize_text(BRAND_TEXT, font_brand, ("lat", 20)) or "Powered by @SABBIR_XYZ10"
    try:
        bw = int(draw.textlength(brand_clean, font=font_brand))
    except Exception:
        bw = len(brand_clean) * 11
    draw.rounded_rectangle([14, BANNER_H - 46, 14 + bw + 22, BANNER_H - 10], radius=7, fill=(4, 16, 34, 210))
    draw.text((25, BANNER_H - 38), brand_clean, font=font_brand, fill=(190, 235, 255, 255))

    out = BytesIO()
    canvas.convert("RGB").save(out, format="PNG", optimize=True)
    return out.getvalue()
