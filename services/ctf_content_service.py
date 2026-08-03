import base64
import json
import os
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

PAYLOAD_PATH = Path(__file__).resolve().parent.parent / "data" / "campaign_content.enc.json"
ENV_PATH = Path(__file__).resolve().parent.parent / ".env"


class ProtectedContentError(Exception):
    pass


def _environment_value(name):
    if os.getenv(name):
        return os.getenv(name)
    if ENV_PATH.exists():
        for raw_line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, value = line.partition("=")
                if key.strip() == name:
                    return value.strip()
    return ""


def get_campaign_comments(campaign_id):
    if campaign_id != "c-2025":
        return []
    try:
        key = bytes.fromhex(_environment_value("CTF_PAYLOAD_KEY"))
        if len(key) != 32:
            raise ValueError("invalid key")
        envelope = json.loads(PAYLOAD_PATH.read_text(encoding="utf-8"))
        plaintext = AESGCM(key).decrypt(base64.b64decode(envelope["i"]), base64.b64decode(envelope["c"]), b"campaign:c-2025")
        return json.loads(plaintext.decode("utf-8"))["comments"]
    except (OSError, ValueError, KeyError, json.JSONDecodeError, InvalidTag) as error:
        raise ProtectedContentError from error
