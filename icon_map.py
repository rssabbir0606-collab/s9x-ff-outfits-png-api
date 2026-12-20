import json
import os
import threading
from io import BytesIO

import httpx
from PIL import Image

FF_PNG_BASE = "https://raw.githubusercontent.com/0xme/ff-resources/refs/heads/main/pngs/300x300/"
OBB_SPRITE_BASE = "https://raw.githubusercontent.com/0xMe/ff-obb-pngs/refs/heads/main/SPRITES/"
SHAH_ICON_BASE = "https://cdn.jsdelivr.net/gh/ShahGCreator/icon@main/PNG/"
ICON90_BASE = "https://raw.githubusercontent.com/90xExe/FreeFireAllIconBy90x/main/"
CHAR90_BASE = ICON90_BASE + "carecter/"
GARENA_CDN = [
    "https://freefiremobile-a.akamaihd.net/common/ItemIcon/{id}.png",
    "https://dl.dir.freefiremobile.com/common/ItemIcon/{id}.png",
]

DATA_URLS = {
    "cdn": [
        "https://cdn.jsdelivr.net/gh/0xMe/ItemID2@main/assets/data/cdn.json",
        "https://raw.githubusercontent.com/0xMe/ItemID2/main/assets/data/cdn.json",
    ],
    "items": [
        "https://cdn.jsdelivr.net/gh/0xMe/ItemID2@main/assets/data/itemData.json",
        "https://raw.githubusercontent.com/0xMe/ItemID2/main/assets/data/itemData.json",
    ],
}
LOCAL_FILES = {
    "cdn": "assets/data/cdn.json",
    "items": "assets/data/itemData.json",
    "db": "assets/data/database.json",
}
TMP_FILES = {
    "cdn": "/tmp/ff_cdn_map.json",
    "items": "/tmp/ff_item_meta.json",
    "db": "/tmp/ff_db_items.json",
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "image/png,image/jpeg,image/webp,application/json,*/*",
}

_lock = threading.Lock()
_cdn_map = None
_item_meta = None
_db_items = None


def _load_json_file(path):
    try:
        if path and os.path.exists(path) and os.path.getsize(path) > 100:
            with open(path, "rb") as f:
                return json.load(f)
    except Exception:
        pass
    return None


def _load_remote_json(urls):
    with httpx.Client(headers=HEADERS, timeout=12.0, follow_redirects=True) as client:
        for url in urls:
            try:
                r = client.get(url)
                if r.status_code == 200 and len(r.content) > 1000:
                    return r.json()
            except Exception:
                continue
    return None


def _ensure_data(kind):
    global _cdn_map, _item_meta, _db_items

    if kind == "cdn" and _cdn_map is not None:
        return _cdn_map
    if kind == "items" and _item_meta is not None:
        return _item_meta
    if kind == "db" and _db_items is not None:
        return _db_items

    with _lock:
        if kind == "cdn" and _cdn_map is not None:
            return _cdn_map
        if kind == "items" and _item_meta is not None:
            return _item_meta
        if kind == "db" and _db_items is not None:
            return _db_items

        raw = _load_json_file(LOCAL_FILES.get(kind))
        if raw is None:
            raw = _load_json_file(TMP_FILES.get(kind))
        if raw is None and kind in DATA_URLS:
            raw = _load_remote_json(DATA_URLS[kind])
            if raw is not None:
                try:
                    with open(TMP_FILES[kind], "w") as f:
                        json.dump(raw, f)
                except Exception:
                    pass

        if kind == "cdn":
            mapping = {}
            if isinstance(raw, list):
                for entry in raw:
                    if isinstance(entry, dict):
                        for k, v in entry.items():
                            if v:
                                mapping[str(k)] = v
            elif isinstance(raw, dict):
                for k, v in raw.items():
                    if v:
                        mapping[str(k)] = v
            _cdn_map = mapping
            return _cdn_map

        if kind == "items":
            meta = {}
            if isinstance(raw, list):
                for entry in raw:
                    if isinstance(entry, dict) and entry.get("itemID") is not None:
                        meta[str(entry["itemID"])] = entry
            elif isinstance(raw, dict):
                for k, v in raw.items():
                    if isinstance(v, dict):
                        meta[str(k)] = v
            _item_meta = meta
            return _item_meta

        # db
        db_map = {}
        if isinstance(raw, dict):
            for entry in raw.get("items", []):
                if isinstance(entry, dict) and entry.get("id") is not None:
                    db_map[str(entry["id"])] = entry.get("name", "")
        _db_items = db_map
        return _db_items


def get_cdn_map():
    return _ensure_data("cdn")


def get_item_meta():
    return _ensure_data("items")


def get_db_items():
    return _ensure_data("db")


def trim_transparent(img: Image.Image) -> Image.Image:
    try:
        alpha = img.split()[-1]
        alpha = alpha.point(lambda p: 255 if p >= 16 else 0)
        bbox = alpha.getbbox()
        if bbox:
            img = img.crop(bbox)
    except Exception:
        pass
    return img


def _icon_name(item_id):
    meta = get_item_meta().get(str(item_id)) or {}
    if isinstance(meta, dict):
        return meta.get("icon")
    return None


def fetch_icon(item_id, client=None, prefer_character=False, prefer_weapon=False, prefer_head=False):
    item_id = str(item_id).strip()
    if not item_id or item_id in ("0", "None"):
        return None

    cdn_map = get_cdn_map()
    icon_name = _icon_name(item_id)
    urls = []

    def add(u):
        if u and u not in urls:
            urls.append(u)

    if prefer_character:
        # ফুলবডি ক্যারেক্টার (রেফারেন্স কার্ডের মাঝখানের মতো)
        add(f"{CHAR90_BASE}{item_id}.png")
        add(cdn_map.get(item_id))
        add(f"{ICON90_BASE}icons/{item_id}.png")
        if icon_name:
            add(f"{FF_PNG_BASE}{icon_name}.png")
        add(f"{SHAH_ICON_BASE}{item_id}.png")
    elif prefer_head:
        # ব্যানারের জন্য ক্যারেক্টার হেড/ফেস (cdn.json-এ 102... = হেড)
        add(cdn_map.get(item_id))
        add(f"{ICON90_BASE}icons/{item_id}.png")
        if icon_name:
            add(f"{FF_PNG_BASE}{icon_name}.png")
            add(f"{OBB_SPRITE_BASE}{icon_name}.png")
        add(f"{CHAR90_BASE}{item_id}.png")
        add(f"{SHAH_ICON_BASE}{item_id}.png")
    elif prefer_weapon:
        add(cdn_map.get(item_id))
        if icon_name:
            add(f"{FF_PNG_BASE}{icon_name}.png")
            add(f"{OBB_SPRITE_BASE}{icon_name}.png")
        add(f"{ICON90_BASE}icons/{item_id}.png")
        add(f"{SHAH_ICON_BASE}{item_id}.png")
        for tpl in GARENA_CDN:
            add(tpl.format(id=item_id))
    else:
        # ক্লোথ/আইটেম (203..., 1002...)
        add(cdn_map.get(item_id))
        if icon_name:
            add(f"{FF_PNG_BASE}{icon_name}.png")
            add(f"{OBB_SPRITE_BASE}{icon_name}.png")
        add(f"{ICON90_BASE}icons/{item_id}.png")
        add(f"{ICON90_BASE}pngs/{item_id}.png")
        add(f"{SHAH_ICON_BASE}{item_id}.png")
        for tpl in GARENA_CDN:
            add(tpl.format(id=item_id))

    for url in urls:
        try:
            if client is not None:
                r = client.get(url)
            else:
                r = httpx.get(url, headers=HEADERS, timeout=5.0, follow_redirects=True)
            if r.status_code != 200 or len(r.content) < 300:
                continue
            im = Image.open(BytesIO(r.content)).convert("RGBA")
            if im.width < 16 or im.height < 16:
                continue
            im = trim_transparent(im)
            if im.width < 16 or im.height < 16:
                continue
            return im
        except Exception:
            continue
    return None
