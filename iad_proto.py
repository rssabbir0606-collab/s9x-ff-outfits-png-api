import base64
import json
import re
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad

FF_ACCOUNT_CONFIG = {
    "uid": "8447357194",
    "name": "",
    "password": "4EAD27E60BB6E5D6C4936D6F21534C4A751919338108975D69B7F71790FF382D",
    "account_id": "19124825238",
    "access_token": "cb139521bd778fe35dc3d9cbbb8005355828a67671e6dfce3fec851895a3a907",
    "jwt_token": (
        "eyJhbGciOiJIUzI1NiIsInN2ciI6IjEiLCJ0eXAiOiJKV1QifQ."
        "eyJhY2NvdW50X2lkIjoxOTEyNDgyNTIzOCwibmlja25hbWUiOiJaZ1JIVlFwZVZ5cFMiLCJub3RpX3JlZ2lvbiI6IkJEIiwibG9ja19yZWdpb24iOiJCRCIsImV4dGVybmFsX2lkIjoiMTVmN2QwZTA3Yzk2ZmU0ZmVkM2FiMGEyMzE0NmM0ODkiLCJleHRlcm5hbF90eXBlIjo0LCJwbGF0X2lkIjowLCJjbGllbnRfdmVyc2lvbiI6IjEuMTM1LjMiLCJjbGllbnRfdmVyc2lvbl9jb2RlIjoiMjAxOTEyMTQ4OSIsImVtdWxhdG9yX3Njb3JlIjoxMDAsImlzX2VtdWxhdG9yIjp0cnVlLCJjb3VudHJ5X2NvZGUiOiJCRCIsImV4dGVybmFsX3VpZCI6ODQ0NzM1NzE5NCwicmVnX2F2YXRhciI6MTAyMDAwMDA3LCJzb3VyY2UiOjAsImxvY2tfcmVnaW9uX3RpbWUiOjE3OTQ1OTUxODMsImNsaWVudF90eXBlIjoxLCJzaWduYXR1cmVfbWQ1IjoiNzQyOGIyNTNkZWZjMTY0MDE4YzYwNGExZWJiZmViZGYiLCJ1c2luZ192ZXJzaW9uIjowLCJyZWxlYXNlX2NoYW5uZWwiOiJhbmRyb2lkIiwicmVsZWFzZV92ZXJzaW9uIjoiT0I1NiIsImV4cCI6MTc5NzY1ODU0NX0."
        "3QcHNhnjPOP5EdVGzuTUytuLVlU9sKeZOxYYKSMPYF4"
    ),
    "region": "BD",
}

JWT_API_URL = "https://ff-jwt-token-api-ob56.vercel.app/jwt"
BD_IP = "103.109.214.211"
AES_KEY = b"4>!?DMF*4U+:T$.4"
AES_IV = b"tru1*eN!tIC.b}j~"


class SessionCrypto:
    def __init__(self, key_bytes: bytes, iv_bytes: bytes):
        self._key = key_bytes
        self._iv = iv_bytes

    def encrypt_block(self, raw: bytes) -> bytes:
        engine = AES.new(self._key, AES.MODE_CBC, self._iv)
        return engine.encrypt(pad(raw, AES.block_size))

    def decrypt_block(self, enc: bytes) -> Optional[bytes]:
        if len(enc) < AES.block_size or len(enc) % AES.block_size != 0:
            return None
        try:
            engine = AES.new(self._key, AES.MODE_CBC, self._iv)
            return unpad(engine.decrypt(enc), AES.block_size)
        except Exception:
            return None


class BinaryFrame:
    @staticmethod
    def write_varint(num: int) -> bytes:
        if num < 0:
            raise ValueError("varint cannot encode negative numbers")
        out = bytearray()
        while True:
            part = num & 0x7F
            num >>= 7
            if num:
                part |= 0x80
            out.append(part)
            if not num:
                break
        return bytes(out)

    @classmethod
    def write_str_field(cls, field_id: int, value: str) -> bytes:
        encoded = value.encode("utf-8")
        header = (field_id << 3) | 2
        return cls.write_varint(header) + cls.write_varint(len(encoded)) + encoded

    @staticmethod
    def read_varint(data: bytes, cursor: int) -> Tuple[Optional[int], int]:
        result = 0
        shift = 0
        while cursor < len(data):
            byte = data[cursor]
            cursor += 1
            result |= (byte & 0x7F) << shift
            if not (byte & 0x80):
                return result, cursor
            shift += 7
            if shift > 64:
                return None, cursor
        return None, cursor

    @classmethod
    def read_fields(cls, data: bytes) -> Dict[int, Any]:
        items: Dict[int, Any] = {}
        cursor = 0
        size = len(data)
        while cursor < size:
            tag, cursor = cls.read_varint(data, cursor)
            if tag is None:
                break
            wtype = tag & 0x07
            fid = tag >> 3
            if fid == 0 or fid > 250:
                break
            if wtype == 0:
                val, cursor = cls.read_varint(data, cursor)
                if val is None:
                    break
                items[fid] = val
            elif wtype == 2:
                length, cursor = cls.read_varint(data, cursor)
                if length is None or length < 0 or cursor + length > size:
                    break
                items[fid] = data[cursor : cursor + length]
                cursor += length
            elif wtype == 1:
                cursor += 8
            elif wtype == 5:
                cursor += 4
            else:
                break
        return items


def encode_varint(n: int) -> bytes:
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            b |= 0x80
        out.append(b)
        if not n:
            break
    return bytes(out)


def format_timestamp(ts: int) -> Optional[str]:
    if not ts or ts <= 0:
        return None
    try:
        return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    except Exception:
        return None


def calc_account_age(created_ts: int) -> Optional[str]:
    if not created_ts or created_ts <= 0:
        return None
    now = time.time()
    diff = int(now - created_ts)
    if diff <= 0:
        return "0 days"
    years = diff // (365 * 86400)
    rem_days = (diff % (365 * 86400)) // 86400
    months = rem_days // 30
    if years > 0:
        return f"{years} years and {months} months" if months > 0 else f"{years} years"
    elif months > 0:
        return f"{months} months"
    else:
        return f"{rem_days} days"


def calc_last_login_human(last_ts: int) -> str:
    if not last_ts or last_ts <= 0:
        return "Unknown"
    now = time.time()
    diff = int(now - last_ts)
    if diff <= 0 or diff < 60:
        return "Just now"
    elif diff < 3600:
        return f"{diff // 60} minutes ago"
    elif diff < 86400:
        return f"{diff // 3600} hours ago"
    else:
        days = diff // 86400
        return f"{days} days ago" if days > 1 else "1 day ago"


def get_gender_str(code: Optional[int]) -> str:
    if code == 1:
        return "Female"
    elif code == 2:
        return "Male"
    return "Unspecified"


class VercelFFInfoService:
    JWT_REGEX = re.compile(rb"eyJ[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+")

    def __init__(self):
        self.crypto = SessionCrypto(AES_KEY, AES_IV)
        self.client = httpx.Client(
            limits=httpx.Limits(max_keepalive_connections=25, max_connections=60),
            timeout=httpx.Timeout(15.0, connect=5.0),
            verify=False,
        )
        self._cached_jwt = ""
        self._cached_jwt_ts = 0.0

    @staticmethod
    def _decode_jwt_payload(jwt: str) -> Optional[Dict[str, Any]]:
        try:
            parts = jwt.split(".")
            if len(parts) != 3:
                return None
            seg = parts[1] + "=" * (-len(parts[1]) % 4)
            return json.loads(base64.urlsafe_b64decode(seg))
        except Exception:
            return None

    def _is_jwt_expired(self, jwt: str, buffer_sec: int = 60) -> bool:
        payload = self._decode_jwt_payload(jwt)
        if not payload:
            return True
        exp = payload.get("exp", 0)
        return time.time() >= (exp - buffer_sec)

    @staticmethod
    def _collect_item_ids(node: Any, out: List[int]) -> None:
        if isinstance(node, bool):
            return
        if isinstance(node, int):
            # Free Fire আইটেম আইডি ৯/১০ ডিজিট: 101.., 102.., 203.., 910.., 131.., 1002.. ইত্যাদি
            if 100_000_000 <= node <= 1_500_000_000:
                out.append(node)
        elif isinstance(node, dict):
            for k, v in node.items():
                if k in (24, 44):
                    continue
                VercelFFInfoService._collect_item_ids(v, out)
        elif isinstance(node, (list, tuple)):
            for v in node:
                VercelFFInfoService._collect_item_ids(v, out)

    def _parse_proto_deep(self, data: bytes) -> Dict[int, Any]:
        fields: Dict[int, Any] = {}
        cursor = 0
        size = len(data)
        while cursor < size:
            tag, cursor = BinaryFrame.read_varint(data, cursor)
            if tag is None:
                break
            wtype = tag & 0x07
            fid = tag >> 3
            if fid == 0 or fid > 500:
                break
            if wtype == 0:
                val, cursor = BinaryFrame.read_varint(data, cursor)
                if val is None:
                    break
                if fid in fields:
                    if not isinstance(fields[fid], list):
                        fields[fid] = [fields[fid]]
                    fields[fid].append(val)
                else:
                    fields[fid] = val
            elif wtype == 2:
                length, cursor = BinaryFrame.read_varint(data, cursor)
                if length is None or length < 0 or cursor + length > size:
                    break
                chunk = data[cursor : cursor + length]
                cursor += length
                try:
                    sub = self._parse_proto_deep(chunk)
                    if sub and len(sub) > 0:
                        if fid in fields:
                            if not isinstance(fields[fid], list):
                                fields[fid] = [fields[fid]]
                            fields[fid].append(sub)
                        else:
                            fields[fid] = sub
                    else:
                        decoded = chunk.decode("utf-8", errors="ignore") if b"\x00" not in chunk else chunk.hex()
                        if fid in fields:
                            if not isinstance(fields[fid], list):
                                fields[fid] = [fields[fid]]
                            fields[fid].append(decoded)
                        else:
                            fields[fid] = decoded
                except Exception:
                    fields[fid] = chunk.hex()
            elif wtype == 1:
                cursor += 8
            elif wtype == 5:
                cursor += 4
            else:
                break
        return fields

    def _decode_login_packet(self, raw: bytes) -> Tuple[str, str]:
        candidates = [raw]
        unsealed = self.crypto.decrypt_block(raw)
        if unsealed:
            candidates.insert(0, unsealed)

        for chunk in candidates:
            for offset in range(0, min(len(chunk), 160) + 1):
                parsed = BinaryFrame.read_fields(chunk[offset:])
                token_bytes = parsed.get(8)
                if isinstance(token_bytes, bytes) and token_bytes.startswith(b"eyJ"):
                    jwt_token = token_bytes.decode("utf-8", errors="ignore")
                    uid_value = parsed.get(1)
                    uid = str(uid_value) if isinstance(uid_value, int) else ""
                    return uid, jwt_token

            found = self.JWT_REGEX.search(chunk)
            if found:
                jwt_token = found.group(0).decode("utf-8", errors="ignore")
                return "", jwt_token

        raise RuntimeError(f"Unrecognized login payload ({len(raw)}B)")

    def fetch_jwt_from_api(self, uid: str, password: str, region: str = "BD") -> str:
        params = {"uid": uid, "pass": password, "region": region}
        resp = self.client.get(JWT_API_URL, params=params, timeout=12.0)
        if resp.status_code == 200:
            data = resp.json()
            if data.get("status") == "success" and data.get("jwt_token"):
                return data["jwt_token"]
        raise RuntimeError(f"JWT API returned {resp.status_code}: {resp.text[:100]}")

    def refresh_jwt_via_grant(self) -> str:
        uid = FF_ACCOUNT_CONFIG["uid"]
        pwd = FF_ACCOUNT_CONFIG["password"]

        grant_body = (
            f"uid={uid}&password={pwd}&response_type=token&client_type=2"
            f"&client_secret=2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3"
            f"&client_id=100067"
        )
        grant_headers = {
            "User-Agent": "UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
            "X-Forwarded-For": BD_IP,
            "X-Real-IP": BD_IP,
            "Content-Type": "application/x-www-form-urlencoded",
        }
        r_grant = self.client.post(
            "https://ffmconnect.ppmainecoonghj.com/oauth/guest/token/grant",
            data=grant_body,
            headers=grant_headers,
        ).json()

        at = str(r_grant["access_token"])
        oid = str(r_grant["open_id"])

        proto_raw = (
            BinaryFrame.write_str_field(7, "1.135.3")
            + BinaryFrame.write_str_field(22, oid)
            + BinaryFrame.write_str_field(23, "4")
            + BinaryFrame.write_str_field(29, at)
            + BinaryFrame.write_str_field(57, "7428b253defc164018c604a1ebbfebdf")
            + BinaryFrame.write_str_field(83, "2019121489")
            + BinaryFrame.write_str_field(93, "android")
            + BinaryFrame.write_str_field(99, "4")
        )
        enc_ml = self.crypto.encrypt_block(proto_raw)

        ml_hdrs = {
            "User-Agent": "UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
            "Accept": "*/*",
            "Accept-Encoding": "deflate, gzip",
            "Authorization": "Bearer",
            "X-GA": "v1 1",
            "X-GA-SV": str(int(time.time())),
            "X-Forwarded-For": BD_IP,
            "X-Real-IP": BD_IP,
            "ReleaseVersion": "OB56",
            "Content-Type": "application/x-www-form-urlencoded",
            "X-Unity-Version": "2018.4.12f1",
            "PlAy_VeR": "1.135.3",
            "Ob_VeR": "OB56",
            "Host": "loginbp.ppmainecoonghj.com",
        }
        r_ml = self.client.post(
            "https://loginbp.ppmainecoonghj.com/MajorLogin",
            content=enc_ml,
            headers=ml_hdrs,
        )
        _, jwt_token = self._decode_login_packet(r_ml.content)
        return jwt_token

    def get_jwt_token(self, force_refresh: bool = False) -> str:
        now = time.time()

        if not force_refresh and self._cached_jwt and (now - self._cached_jwt_ts) < 900:
            return self._cached_jwt

        static_jwt = FF_ACCOUNT_CONFIG.get("jwt_token", "")
        if static_jwt and not force_refresh and not self._is_jwt_expired(static_jwt):
            self._cached_jwt = static_jwt
            self._cached_jwt_ts = now
            return static_jwt

        uid = FF_ACCOUNT_CONFIG["uid"]
        password = FF_ACCOUNT_CONFIG["password"]
        region = FF_ACCOUNT_CONFIG.get("region", "BD")

        try:
            jwt = self.fetch_jwt_from_api(uid, password, region=region)
            if jwt:
                self._cached_jwt = jwt
                self._cached_jwt_ts = now
                return jwt
        except Exception:
            pass

        try:
            jwt = self.refresh_jwt_via_grant()
            if jwt:
                self._cached_jwt = jwt
                self._cached_jwt_ts = now
                return jwt
        except Exception as e:
            raise RuntimeError(f"Failed to generate Free Fire JWT session: {e}")

        raise RuntimeError("All JWT providers failed.")

    def lookup_player(self, target_uid: int) -> Dict[str, Any]:
        jwt_token = self.get_jwt_token()
        req_pb = encode_varint((1 << 3) | 0) + encode_varint(target_uid)
        enc_lookup = AES.new(AES_KEY, AES.MODE_CBC, AES_IV).encrypt(pad(req_pb, AES.block_size))

        hdrs = {
            "User-Agent": "UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
            "Accept": "*/*",
            "Accept-Encoding": "deflate, gzip",
            "Authorization": f"Bearer {jwt_token}",
            "X-Forwarded-For": BD_IP,
            "X-Real-IP": BD_IP,
            "Content-Type": "application/x-www-form-urlencoded",
            "ReleaseVersion": "OB56",
            "X-GA": "v1 1",
            "X-GA-SV": str(int(time.time())),
            "X-Unity-Version": "2018.4.12f1",
            "Host": "clientbp.ppmainecoonghj.com",
        }

        r_brief = self.client.post(
            "https://clientbp.ppmainecoonghj.com/GetPlayerBriefInfo",
            headers=hdrs, content=enc_lookup,
        )

        if b"BR_ACCOUNT_NOT_FOUND" in r_brief.content or (
            r_brief.status_code == 400 and b"NOT_FOUND" in r_brief.content
        ):
            raise ValueError(f"Player UID {target_uid} not found or invalid on Free Fire OB56 server.")

        if r_brief.status_code in (401, 403) or not r_brief.content:
            jwt_token = self.get_jwt_token(force_refresh=True)
            hdrs["Authorization"] = f"Bearer {jwt_token}"
            r_brief = self.client.post(
                "https://clientbp.ppmainecoonghj.com/GetPlayerBriefInfo",
                headers=hdrs, content=enc_lookup,
            )

        if b"BR_ACCOUNT_NOT_FOUND" in r_brief.content or (
            r_brief.status_code == 400 and b"NOT_FOUND" in r_brief.content
        ):
            raise ValueError(f"Player UID {target_uid} not found or invalid on Free Fire OB56 server.")

        if r_brief.status_code != 200 or not r_brief.content:
            raise ValueError(f"Player UID {target_uid} not found or invalid on Free Fire OB56 server.")

        r_show = self.client.post(
            "https://clientbp.ppmainecoonghj.com/GetPlayerPersonalShow",
            headers=hdrs, content=enc_lookup,
        )
        r_stats = self.client.post(
            "https://clientbp.ppmainecoonghj.com/GetPlayerStats",
            headers=hdrs, content=enc_lookup,
        )

        parsed_brief = self._parse_proto_deep(r_brief.content)
        parsed_show = self._parse_proto_deep(r_show.content) if r_show.status_code == 200 else {}
        parsed_stats = self._parse_proto_deep(r_stats.content) if r_stats.status_code == 200 else {}

        info_1 = parsed_brief.get(1, {}) if isinstance(parsed_brief.get(1), dict) else {}
        info_2 = parsed_brief.get(2, {}) if isinstance(parsed_brief.get(2), dict) else {}
        show_1 = parsed_show.get(1, {}) if isinstance(parsed_show.get(1), dict) else {}
        show_2 = parsed_show.get(2, {}) if isinstance(parsed_show.get(2), dict) else {}
        show_6 = parsed_show.get(6, {}) if isinstance(parsed_show.get(6), dict) else {}
        show_8 = parsed_show.get(8, {}) if isinstance(parsed_show.get(8), dict) else {}
        show_9 = parsed_show.get(9, {}) if isinstance(parsed_show.get(9), dict) else {}

        if not info_1 and not show_1:
            raise ValueError(f"Player UID {target_uid} not found or has no profile data.")

        nickname = info_1.get(3, "") or show_1.get(3, "") or "Unknown"
        region = info_1.get(5, "") or show_1.get(5, "BD")
        level = info_1.get(6, 0) or show_1.get(6, 1)
        prime_level = info_1.get(52, 1) or show_1.get(52, 1)
        exp = info_1.get(7, 0) or show_1.get(7, 0)
        likes = info_1.get(15, 0) or show_1.get(15, 0)
        bio = show_9.get(9, "") or show_1.get(9, "") or info_2.get(9, "")

        created_ts = info_1.get(44, 0) or show_1.get(44, 0)
        last_active_ts = info_1.get(24, 0) or show_1.get(24, 0)

        show_11 = parsed_show.get(11, {}) if isinstance(parsed_show.get(11), dict) else {}
        honor_score = show_11.get(1, 100) or info_1.get(67, 100)
        credit_state = "REWARD_STATE_UNCLAIMED" if honor_score >= 100 else "NORMAL"
        pin_title_id = info_1.get(48, 0) or show_1.get(48, 0)
        gender_code = show_9.get(4, 2)
        gender_str = get_gender_str(gender_code)
        lang = "En"
        season_id = info_1.get(20, 0) or show_1.get(20, 0)

        br_points = info_1.get(21, 0) or show_1.get(21, 0)
        br_max_rank = info_1.get(36, 0) or show_1.get(36, 0)
        cs_points = info_1.get(14, 0) or show_1.get(14, 0)
        cs_max_rank = info_1.get(30, 0) or show_1.get(30, 0)

        pet_name = show_8.get(2, "") or "None"
        pet_level = show_8.get(3, 0)
        pet_exp = show_8.get(4, 0)
        pet_skin_id = show_8.get(6, 0)

        guild_id = show_6.get(1, 0) or info_1.get(54, 0)
        guild_name = show_6.get(2, "") or (info_1.get(13, "") if guild_id else "")
        guild_level = show_6.get(4, 0) or info_1.get(55, 0)
        guild_capacity = show_6.get(5, 20)
        guild_members = show_6.get(6, 0)
        leader_uid = show_6.get(3, 0)
        leader_name = nickname if str(leader_uid) == str(target_uid) else (str(leader_uid) if leader_uid else None)
        leader_level = level if str(leader_uid) == str(target_uid) else 0

        avatar_id = info_1.get(11, 0) or show_1.get(11, 0)
        banner_id = info_1.get(12, 0) or show_1.get(12, 0)
        char_id = show_2.get(1, 0) or info_1.get(19, 0) or show_1.get(19, 0)
        outfit_id = info_1.get(58, 0) or show_1.get(58, 0)
        weapon_skin_id = info_1.get(33, 0) or show_1.get(33, 0)

        # ---- সব নেস্টেড আইটেম আইডি সংগ্রহ ----
        raw_ids: List[int] = []
        self._collect_item_ids(show_1, raw_ids)
        self._collect_item_ids(show_2, raw_ids)
        self._collect_item_ids(info_1, raw_ids)

        seen_ids = set()
        uniq_ids: List[int] = []
        for v in raw_ids:
            if v not in seen_ids:
                seen_ids.add(v)
                uniq_ids.append(v)

        character_ids = [v for v in uniq_ids if str(v).startswith(("101", "102"))]
        avatar_ids = [v for v in uniq_ids if str(v).startswith("901")]
        banner_ids = [v for v in uniq_ids if str(v).startswith("902")]
        title_ids = [v for v in uniq_ids if str(v).startswith("904")]
        weapon_ids = [
            v for v in uniq_ids
            if str(v).startswith(("910", "911", "912", "913", "914", "915", "916", "917", "918", "919"))
        ]
        pet_ids = [v for v in uniq_ids if str(v).startswith("131")]

        # ---- মূল ফিক্স: ৯ ডিজিটের 203xxxxxx ও ১০ ডিজিটের 1002xxxxxx ক্লোথ ধরা ----
        clothes_ids: List[int] = []
        clothes_prefixes = ("203", "204", "205", "206", "207", "208", "209", "1002", "1001")
        for v in uniq_ids:
            s = str(v)
            if s.startswith(clothes_prefixes) and not s.startswith(("901", "902", "904", "102", "101", "910", "131")):
                if v not in clothes_ids:
                    clothes_ids.append(v)

        # show_2 থেকে সরাসরি ক্লোথ স্লট আইডি (field 2) সংগ্রহ
        def extract_slots(node):
            if isinstance(node, dict):
                for k, val in node.items():
                    if k in (1, 2, 3) and isinstance(val, int):
                        sv = str(val)
                        if sv.startswith(clothes_prefixes) and val not in clothes_ids:
                            clothes_ids.insert(0, val)
                    else:
                        extract_slots(val)
            elif isinstance(node, list):
                for item in node:
                    extract_slots(item)

        extract_slots(show_2)

        if not char_id and character_ids:
            char_id = character_ids[0]
        if not weapon_skin_id and weapon_ids:
            weapon_skin_id = weapon_ids[0]
        if not avatar_id and avatar_ids:
            avatar_id = avatar_ids[0]
        if not banner_id and banner_ids:
            banner_id = banner_ids[0]
        if not pet_skin_id and pet_ids:
            pet_skin_id = pet_ids[0]

        skills_list = []
        if char_id:
            skills_list.append(char_id)
        skills_raw = show_2.get(5, [])
        if isinstance(skills_raw, list):
            for sk in skills_raw:
                if isinstance(sk, dict) and sk.get(2):
                    skills_list.append(sk.get(2))
        elif isinstance(skills_raw, dict) and skills_raw.get(2):
            skills_list.append(skills_raw.get(2))

        all_equipped_item_ids = list(set(
            clothes_ids + weapon_ids + character_ids + avatar_ids + banner_ids + pet_ids
            + [x for x in [avatar_id, banner_id, outfit_id, weapon_skin_id, pet_skin_id] if x]
        ))

        bp_badges = info_1.get(66, 0) or show_1.get(66, 0)

        def build_stat_dict(s_dict):
            if not isinstance(s_dict, dict):
                return None
            matches = s_dict.get(2, 0)
            wins = s_dict.get(3, 0)
            kills = s_dict.get(4, 0)
            sub = s_dict.get(5, {}) if isinstance(s_dict.get(5), dict) else {}
            headshots = sub.get(3, 0)
            damage = sub.get(4, 0)
            survival_time_sec = sub.get(5, 0)
            knockdowns = sub.get(1, 0)

            kd_ratio = round(kills / max(1, matches - wins), 2) if matches > 0 else 0.0
            win_rate = round((wins / max(1, matches)) * 100, 2) if matches > 0 else 0.0

            return {
                "matches_played": matches,
                "wins": wins,
                "kills": kills,
                "headshots": headshots,
                "damage_dealt": damage,
                "survival_time_seconds": survival_time_sec,
                "knockdowns": knockdowns,
                "kd_ratio": kd_ratio,
                "win_rate_percentage": win_rate,
            }

        solo_stats = build_stat_dict(parsed_stats.get(1))
        duo_stats = build_stat_dict(parsed_stats.get(2))
        squad_stats = build_stat_dict(parsed_stats.get(3))

        return {
            "status": "success",
            "developer": "@SABBIR_XYZ10",
            "identity": {
                "uid": str(target_uid),
                "name": nickname,
                "region": region,
            },
            "profile": {
                "level": level,
                "prime_level": prime_level,
                "likes": likes,
                "likes_formatted": f"{likes:,}",
                "exp": exp,
                "exp_formatted": f"{exp:,}",
                "bio": bio if bio else None,
                "created_at": format_timestamp(created_ts),
                "account_age": calc_account_age(created_ts),
                "last_login": calc_last_login_human(last_active_ts),
                "last_update": format_timestamp(last_active_ts),
            },
            "rank_info": {
                "br_points": br_points,
                "br_points_formatted": f"{br_points:,}",
                "br_max_rank": br_max_rank,
                "cs_points": cs_points,
                "cs_points_formatted": f"{cs_points:,}",
                "cs_max_rank": cs_max_rank,
            },
            "account": {
                "title_id": pin_title_id,
                "release": "OB56",
                "season": season_id,
                "credit_score": honor_score,
                "credit_state": credit_state,
                "language": lang,
                "gender": gender_str,
            },
            "pet": {
                "pet_name": pet_name,
                "pet_level": pet_level,
                "pet_exp": pet_exp,
                "pet_skin_id": pet_skin_id if pet_skin_id else None,
            },
            "guild": {
                "guild_id": str(guild_id) if guild_id else None,
                "guild_name": guild_name if guild_name else None,
                "guild_level": guild_level if guild_level else None,
                "members_formatted": f"{guild_members}/{guild_capacity}" if guild_id else None,
                "leader": leader_name,
                "leader_level": leader_level,
            },
            "equipment": {
                "avatar_id": avatar_id,
                "banner_id": banner_id,
                "equipped_character_id": char_id,
                "equipped_outfit_id": outfit_id,
                "equipped_weapon_skin_id": weapon_skin_id,
                "skills": skills_list,
                "all_equipped_item_ids": all_equipped_item_ids,
                "clothes_ids": clothes_ids,
                "weapon_ids": weapon_ids,
                "character_ids": character_ids,
                "pet_ids": pet_ids,
                "avatar_ids": avatar_ids,
                "banner_ids": banner_ids,
            },
            "pass_and_badges": {
                "booyah_pass_badges": bp_badges,
            },
            "battle_statistics": {
                "solo": solo_stats,
                "duo": duo_stats,
                "squad": squad_stats,
            },
        }
