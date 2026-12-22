"""Login module: users are kept in a local JSON file with salted, hashed passwords."""
import hashlib
import hmac
import json
import re
import secrets
from pathlib import Path

USERS_FILE = Path(__file__).with_name("users.json")
ITERATIONS = 200_000


def _hash(password: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS).hex()


def _load() -> dict:
    if not USERS_FILE.exists():
        return {}
    try:
        return json.loads(USERS_FILE.read_text())
    except json.JSONDecodeError:
        return {}


def _save(users: dict) -> None:
    USERS_FILE.write_text(json.dumps(users, indent=2))


def register(username: str, password: str):
    """Create a new user. Returns (ok, message)."""
    username = username.strip().lower()
    if not re.fullmatch(r"[a-z0-9_]{3,20}", username):
        return False, "Username must be 3-20 letters, numbers or underscores."
    if len(password) < 6:
        return False, "Password must be at least 6 characters."
    users = _load()
    if username in users:
        return False, "That username is already taken."
    salt = secrets.token_bytes(16)
    users[username] = {"salt": salt.hex(), "hash": _hash(password, salt)}
    _save(users)
    return True, "Account created. You can log in now."


def verify(username: str, password: str) -> bool:
    user = _load().get(username.strip().lower())
    if not user:
        return False
    expected = _hash(password, bytes.fromhex(user["salt"]))
    return hmac.compare_digest(expected, user["hash"])


def ensure_demo_user() -> None:
    """Create loki / loki123 on first run so the demo works immediately."""
    if not USERS_FILE.exists():
        register("loki", "loki123")
