import json
from flask import Flask, Response, request
from flask_cors import CORS

from iad_proto import VercelFFInfoService
from card_maker import make_outfit_card, make_banner_card

app = Flask(__name__)
CORS(app)
app.json.sort_keys = False

info_service = VercelFFInfoService()


def make_json_response(data: dict, status_code: int = 200) -> Response:
    body = json.dumps(data, indent=2, ensure_ascii=False)
    return Response(body, status=status_code, mimetype="application/json; charset=utf-8")


def _get_uid() -> str:
    if request.method == "POST" and request.is_json:
        payload = request.get_json(silent=True) or {}
        return str(payload.get("uid", "")).strip()
    return str(request.args.get("uid", "")).strip()


@app.route("/", methods=["GET"])
def root():
    return make_json_response({
        "service": "Free Fire OB56 Player Info, Outfit & Banner PNG API",
        "developer": "@SABBIR_XYZ10",
        "telegram": "https://t.me/dev_xyz1",
        "status": "online",
        "endpoints": {
            "info": "/info?uid={ff_uid}",
            "outfit_png": "/outfit?uid={ff_uid}",
            "banner_png": "/banner?uid={ff_uid}",
        }
    })


@app.route("/info", methods=["GET", "POST"])
def get_player_info():
    uid_str = _get_uid()
    if not uid_str or not uid_str.isdigit():
        return make_json_response({
            "status": "error",
            "developer": "@SABBIR_XYZ10",
            "message": "Valid numerical Free Fire UID is required (?uid=1704140050)"
        }, 400)

    try:
        data = info_service.lookup_player(int(uid_str))
        return make_json_response(data, 200)
    except ValueError as val_err:
        return make_json_response({"status": "error", "developer": "@SABBIR_XYZ10", "message": str(val_err)}, 404)
    except Exception as err:
        return make_json_response({"status": "error", "developer": "@SABBIR_XYZ10", "message": str(err)}, 500)


def _lookup_or_error(uid_str: str):
    try:
        return info_service.lookup_player(int(uid_str)), None
    except ValueError as val_err:
        return None, make_json_response({"status": "error", "developer": "@SABBIR_XYZ10", "message": str(val_err)}, 404)
    except Exception as err:
        return None, make_json_response({"status": "error", "developer": "@SABBIR_XYZ10", "message": str(err)}, 500)


def _normalize_equipment(data):
    """iad_proto-র পুরনো বা নতুন দুটো ফরম্যাট থেকেই দরকারি লিস্ট বের করে।"""
    equip = data.get("equipment", {}) or {}
    pet = data.get("pet", {}) or {}

    char_id = str(equip.get("equipped_character_id") or "")
    weapon_id = str(equip.get("equipped_weapon_skin_id") or "")
    avatar_id = str(equip.get("avatar_id") or "")
    banner_id = str(equip.get("banner_id") or "")
    pet_id = str(pet.get("pet_skin_id") or "")

    clothes = [str(x) for x in (equip.get("clothes_ids") or []) if x]
    weapons = [str(x) for x in (equip.get("weapon_ids") or []) if x]

    all_ids = [str(x) for x in (equip.get("all_equipped_item_ids") or []) if x]

    if not weapons and weapon_id:
        weapons = [weapon_id]
    if weapon_id and weapon_id not in weapons:
        weapons.insert(0, weapon_id)

    # পুরনো iad_proto হলে all_ids থেকে ক্যাটাগরি ধরে নেওয়া
    if not clothes:
        for iid in all_ids:
            if iid.startswith(("102", "901", "902", "910", "911", "912", "913", "914",
                               "915", "916", "917", "918", "919", "131")):
                continue
            if iid not in clothes:
                clothes.append(iid)

    if not char_id:
        for iid in all_ids:
            if iid.startswith("102"):
                char_id = iid
                break
    if not weapon_id and weapons:
        weapon_id = weapons[0]
    if not avatar_id:
        for iid in all_ids:
            if iid.startswith("901"):
                avatar_id = iid
                break
    if not banner_id:
        for iid in all_ids:
            if iid.startswith("902"):
                banner_id = iid
                break
    if not pet_id:
        for iid in all_ids:
            if iid.startswith("131"):
                pet_id = iid
                break

    return {
        "char_id": char_id,
        "weapon_id": weapon_id,
        "avatar_id": avatar_id,
        "banner_id": banner_id,
        "pet_id": pet_id,
        "clothes": clothes,
        "weapons": weapons,
        "all_ids": all_ids,
    }


@app.route("/outfit", methods=["GET", "POST"])
def get_outfit_png():
    uid_str = _get_uid()
    if not uid_str or not uid_str.isdigit():
        return make_json_response({
            "status": "error",
            "developer": "@SABBIR_XYZ10",
            "message": "Valid numerical Free Fire UID is required (?uid=912755620)"
        }, 400)

    data, err_resp = _lookup_or_error(uid_str)
    if err_resp:
        return err_resp

    try:
        ident = data.get("identity", {}) or {}
        prof = data.get("profile", {}) or {}
        eq = _normalize_equipment(data)

        png_bytes = make_outfit_card(
            uid=uid_str,
            nickname=(ident.get("name") or "Player"),
            level=(prof.get("level") or 1),
            likes=int(prof.get("likes") or 0),
            character_id=eq["char_id"],
            weapon_id=eq["weapon_id"],
            pet_id=eq["pet_id"],
            clothes_ids=eq["clothes"],
            weapon_ids=eq["weapons"],
            extra_ids=eq["all_ids"],
        )

        return Response(png_bytes, mimetype="image/png", headers={"Cache-Control": "public, max-age=300"})
    except Exception as err:
        return make_json_response({
            "status": "error",
            "developer": "@SABBIR_XYZ10",
            "message": f"Outfit card generation failed: {err}"
        }, 500)


@app.route("/banner", methods=["GET", "POST"])
def get_banner_png():
    uid_str = _get_uid()
    if not uid_str or not uid_str.isdigit():
        return make_json_response({
            "status": "error",
            "developer": "@SABBIR_XYZ10",
            "message": "Valid numerical Free Fire UID is required (?uid=912755620)"
        }, 400)

    data, err_resp = _lookup_or_error(uid_str)
    if err_resp:
        return err_resp

    try:
        ident = data.get("identity", {}) or {}
        prof = data.get("profile", {}) or {}
        guild = data.get("guild", {}) or {}
        eq = _normalize_equipment(data)

        png_bytes = make_banner_card(
            uid=uid_str,
            nickname=(ident.get("name") or "Player"),
            level=(prof.get("level") or 1),
            guild_name=(guild.get("guild_name") or ""),
            avatar_id=eq["avatar_id"],
            character_id=eq["char_id"],
            banner_id=eq["banner_id"],
        )

        return Response(png_bytes, mimetype="image/png", headers={"Cache-Control": "public, max-age=300"})
    except Exception as err:
        return make_json_response({
            "status": "error",
            "developer": "@SABBIR_XYZ10",
            "message": f"Banner generation failed: {err}"
        }, 500)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5003, debug=False)
