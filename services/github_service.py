import base64
import hashlib
import json
import logging
import os
import re
import threading
from pathlib import Path

import requests
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .json_storage import read_json, write_json

COMMENTS_URL_B64 = "aHR0cHM6Ly9hcGkuZ2l0aHViLmNvbS9yZXBvcy90aGFuaHV5MzQ1NjIvbXlfd2Vic2l0ZS9pc3N1ZXMvMS9jb21tZW50cw=="
COMMENT_DELETE_URL_B64 = "aHR0cHM6Ly9hcGkuZ2l0aHViLmNvbS9yZXBvcy90aGFuaHV5MzQ1NjIvbXlfd2Vic2l0ZS9pc3N1ZXMvY29tbWVudHMv"
CACHE_PATH = Path(__file__).resolve().parent.parent / "data" / "github_comments.json"
ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
SYNC_INTERVAL_SECONDS = 60
SYNC_LOCK = threading.Lock()
LOCAL_PROPERTIES_PATH = Path(__file__).resolve().parents[2] / "local.properties"
PART_A = bytes([0x12, 0x34, 0x56, 0x78, 0x21, 0x43, 0x65, 0x07, 0x19, 0x2A, 0x3B, 0x4C, 0x5D, 0x6E, 0x7F, 0x08])
PART_B = bytes([0x51, 0x62, 0x73, 0x04, 0x15, 0x26, 0x37, 0x48, 0x59, 0x6A, 0x7B, 0x0C, 0x1D, 0x2E, 0x3F, 0x40])
KEY_WRAP_AAD_PREFIX = "android-crypto-lab:key-wrap:v1"
MESSAGE_AAD_PREFIX = "android-crypto-lab:message:v1"


class DecryptionError(Exception):
    """A GitHub result envelope could not be decrypted."""


def _load_local_properties():
    if not LOCAL_PROPERTIES_PATH.exists():
        return {}
    properties = {}
    for raw_line in LOCAL_PROPERTIES_PATH.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            properties[key.strip()] = value.strip()
    return properties


def _comments_url():
    return base64.b64decode(COMMENTS_URL_B64).decode("utf-8")


def _delete_comment_url(comment_id):
    return base64.b64decode(COMMENT_DELETE_URL_B64).decode("utf-8") + str(comment_id)


def _environment_value(name):
    """Read a secret from the process environment or local .env without logging it."""
    if os.getenv(name):
        return os.getenv(name)
    if not ENV_PATH.exists():
        return ""
    for raw_line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            if key.strip() == name:
                return value.strip()
    return ""


def _derive_wrapping_key():
    reconstructed = bytes(PART_A[index] ^ PART_B[(index + 3) % len(PART_B)] for index in range(len(PART_A)))
    return hashlib.sha256(reconstructed + b"android-crypto-lab-2026").digest()


def _get_challenge_key():
    key_url = _environment_value("CTF_KEY_JSON_URL") or _load_local_properties().get("CTF_KEY_JSON_URL")
    if not key_url:
        raise DecryptionError("Chưa có cấu hình key để giải mã dữ liệu.")
    try:
        response = requests.get(key_url, headers={"Accept": "application/json", "User-Agent": "campaign-dashboard"}, timeout=15)
        response.raise_for_status()
        document = response.json()
        wrapped_key = AESGCM(_derive_wrapping_key()).decrypt(
            base64.b64decode(document["iv"]),
            base64.b64decode(document["wrapped_key"]),
            f"{KEY_WRAP_AAD_PREFIX}:{document['key_version']}".encode(),
        )
        if len(wrapped_key) != 32:
            raise ValueError("unexpected key length")
        return wrapped_key
    except (requests.RequestException, KeyError, ValueError, InvalidTag) as error:
        logging.error("Cannot obtain decryption key: %s", error)
        raise DecryptionError("Không thể lấy key để giải mã dữ liệu.") from error


def _extract_envelope(body):
    match = re.search(r"```json\s*(\{.*?\})\s*```", body or "", re.DOTALL)
    if not match:
        raise DecryptionError("Không tìm thấy JSON envelope trong comment.")
    try:
        envelope = json.loads(match.group(1))
        if not all(field in envelope for field in ("id", "i", "c")):
            raise ValueError("missing envelope fields")
        return envelope
    except (json.JSONDecodeError, ValueError) as error:
        raise DecryptionError("JSON envelope không hợp lệ.") from error


def _decrypt_result_comments(comments):
    challenge_key = None
    decrypted_comments = []
    skipped = 0
    for comment in comments:
        copied = dict(comment)
        tag_match = re.match(r"^\s*\[(hi|r)\]", copied.get("body", ""), re.IGNORECASE)
        # [hi] is an encrypted question and [r] is an encrypted answer.
        if tag_match:
            challenge_key = challenge_key or _get_challenge_key()
            try:
                envelope = _extract_envelope(copied["body"])
                plaintext = AESGCM(challenge_key).decrypt(
                    base64.b64decode(envelope["i"]),
                    base64.b64decode(envelope["c"]),
                    f"{MESSAGE_AAD_PREFIX}:1:{envelope['id']}".encode("utf-8"),
                ).decode("utf-8")
            except (DecryptionError, ValueError, InvalidTag, UnicodeDecodeError) as error:
                logging.warning("Skipping GitHub comment %s because it cannot be decrypted: %s", copied.get("id"), error)
                skipped += 1
                continue
            copied["decrypted_body"] = plaintext
            copied["result_envelope"] = True
            copied["message_type"] = "question" if tag_match.group(1).lower() == "hi" else "answer"
        decrypted_comments.append(copied)
    return decrypted_comments, skipped


def get_cached_comments():
    return read_json(CACHE_PATH, {"comments": []}).get("comments", [])


def _sanitize_comments(comments):
    """Persist only fields needed by the portal, excluding GitHub profile and URL metadata."""
    fields = ("id", "body", "created_at", "decrypted_body", "result_envelope", "message_type")
    return [
        {"author": "GitHub", **{field: comment[field] for field in fields if field in comment}}
        for comment in comments
    ]


def delete_cached_github_comment(comment_id):
    """Delete one cached [hi]/[r] GitHub comment after GitHub confirms deletion."""
    comments = get_cached_comments()
    comment = next((item for item in comments if str(item.get("id")) == str(comment_id)), None)
    if not comment or not re.match(r"^\s*\[(hi|r)\]", comment.get("body", ""), re.IGNORECASE):
        return False, "Không tìm thấy lệnh hoặc kết quả cần xoá.", 404

    token = _environment_value("GITHUB_PAT")
    if not token:
        return False, "Chưa cấu hình GITHUB_PAT để xoá bình luận GitHub.", 503

    try:
        response = requests.delete(
            _delete_comment_url(comment_id),
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {token}",
                "User-Agent": "campaign-dashboard",
            },
            timeout=15,
        )
        if response.status_code == 204:
            write_json(CACHE_PATH, {"comments": [item for item in comments if str(item.get("id")) != str(comment_id)]})
            return True, "Đã xoá bình luận trên GitHub.", 200
        if response.status_code in (401, 403):
            return False, "GitHub từ chối quyền xoá bình luận.", 403
        logging.error("GitHub delete comment %s failed with status %s", comment_id, response.status_code)
        return False, "Không thể xoá bình luận trên GitHub.", 502
    except requests.RequestException as error:
        logging.error("GitHub comment deletion failed: %s", error)
        return False, "Không thể kết nối GitHub để xoá bình luận.", 503


def sync_comments():
    with SYNC_LOCK:
        return _sync_comments()


def _sync_comments():
    comments, page = [], 1
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "campaign-dashboard"}
    try:
        while True:
            response = requests.get(_comments_url(), params={"per_page": 100, "page": page}, headers=headers, timeout=15)
            logging.info("GitHub comments page %s; rate-limit remaining: %s", page, response.headers.get("X-RateLimit-Remaining"))
            if response.status_code in (403, 429):
                return False, "GitHub đang giới hạn số lượt truy cập. Hệ thống đang sử dụng dữ liệu đã lưu trước đó.", True
            response.raise_for_status()
            batch = response.json()
            if not isinstance(batch, list):
                raise ValueError("Unexpected GitHub response")
            comments.extend(batch)
            if len(batch) < 100:
                break
            page += 1
        comments, skipped = _decrypt_result_comments(comments)
        comments = _sanitize_comments(comments)
        write_json(CACHE_PATH, {"comments": comments})
        message = f"Đã đồng bộ và giải mã {len(comments)} bình luận từ GitHub."
        if skipped:
            message += f" Đã bỏ qua {skipped} bình luận không giải mã được."
        return True, message, False
    except (requests.RequestException, ValueError, DecryptionError) as error:
        logging.error("GitHub sync failed: %s", error)
        return False, "Không thể kết nối GitHub. Hệ thống đang sử dụng dữ liệu đã lưu trước đó.", True


def start_auto_sync(interval_seconds=SYNC_INTERVAL_SECONDS):
    """Start one daemon worker that refreshes the persisted GitHub cache every minute."""
    def worker():
        while True:
            success, message, _ = sync_comments()
            if success:
                logging.info("Automatic GitHub sync completed: %s", message)
            else:
                logging.warning("Automatic GitHub sync skipped: %s", message)
            threading.Event().wait(interval_seconds)

    thread = threading.Thread(target=worker, name="github-auto-sync", daemon=True)
    thread.start()
    return thread
