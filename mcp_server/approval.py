import hashlib
import hmac
import os
import time

from dotenv import load_dotenv

load_dotenv()

TOKEN_TTL = 600  # le jeton est valable 10 minutes


def _secret() -> bytes:
    s = os.getenv("APPROVAL_SECRET")
    if not s:
        raise RuntimeError("APPROVAL_SECRET manquant dans .env")
    return s.encode()


def content_hash(user_id: str, equipment_id: str, title: str, description: str) -> str:
    raw = "\x1f".join([user_id, equipment_id, title, description])
    return hashlib.sha256(raw.encode()).hexdigest()


def make_token(user_id: str, equipment_id: str, title: str, description: str,
               ts: int | None = None) -> str:
    """Émis par l'API UNIQUEMENT après approbation humaine."""
    ts = ts or int(time.time())
    msg = f"{ts}|{content_hash(user_id, equipment_id, title, description)}"
    sig = hmac.new(_secret(), msg.encode(), hashlib.sha256).hexdigest()
    return f"{ts}.{sig}"


def verify_token(token: str, user_id: str, equipment_id: str,
                 title: str, description: str) -> bool:
    try:
        ts_str, sig = token.split(".", 1)
        ts = int(ts_str)
    except (ValueError, AttributeError):
        return False
    if ts <= 0 or not 0 <= time.time() - ts <= TOKEN_TTL:
        return False
    expected = make_token(user_id, equipment_id, title, description, ts=ts)
    return hmac.compare_digest(expected.encode(), f"{ts}.{sig}".encode())