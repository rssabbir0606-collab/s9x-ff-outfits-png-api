import json
from flask import Flask, Response, request
from flask_cors import CORS

from iad_proto import VercelFFInfoService
from card_maker import make_outfit_card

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
        "service": "Free Fire OB56 Player Info & Outfit PNG API",
        "developer": "@SABBIR_XYZ10",
        "telegram": "https://t.me/dev_xyz1",
        "status": "online",
        "endpoints": {
            "info": "/info?uid={ff_uid}",
            "outfit_png": "/outfit?uid={ff_uid}"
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


@app.route("/outfit", methods=["GET", "POST"])
def get_outfit_png():
    uid_str = _get_uid()
    if not uid_str or not uid_str.isdigit():
        return make_json_response({
            "status": "error",
            "developer": "@SABBIR_XYZ10",
            "message": "Valid numerical Free Fire UID is required (?uid=9135193976)"
        }, 400)

    try:
        data = info_service.lookup_player(int(uid_str))
    except ValueError as val_err:
        return make_json_response({"status": "error", "developer": "@SABBIR_XYZ10", "message": str(val_err)}, 404)
    except Exception as err:
        return make_json_response({"status": "error", "developer": "@SABBIR_XYZ10", "message": str(err)}, 500)

    try:
        ident = data.get("identity", {}) or {}
        prof = data.get("profile", {}) or {}
        equip = data.get("equipment", {}) or {}
        pet = data.get("pet", {}) or {}

        # skills থেকে character_id বাদ দিয়ে বাকিগুলো আলাদা করা
        char_id = str(equip.get("equipped_character_id") or "")
        raw_skills = equip.get("skills", []) or []
        skill_ids = [str(s) for s in raw_skills if str(s) != char_id]

        png_bytes = make_outfit_card(
            uid=uid_str,
            nickname=(ident.get("name") or "Player"),
            level=(prof.get("level") or 1),
            likes=int(prof.get("likes") or 0),
            character_id=char_id,
            outfit_id=str(equip.get("equipped_outfit_id") or ""),
            weapon_id=str(equip.get("equipped_weapon_skin_id") or ""),
            avatar_id=str(equip.get("avatar_id") or ""),
            banner_id=str(equip.get("banner_id") or ""),
            pet_id=str(pet.get("pet_skin_id") or ""),
            skills=skill_ids,
        )

        return Response(
            png_bytes,
            mimetype="image/png",
            headers={"Cache-Control": "public, max-age=300"},
        )
    except Exception as err:
        return make_json_response({
            "status": "error",
            "developer": "@SABBIR_XYZ10",
            "message": f"Outfit card generation failed: {err}"
        }, 500)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5003, debug=False)
