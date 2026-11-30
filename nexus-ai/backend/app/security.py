"""Authentication (JWT), password hashing (PBKDF2), RBAC, login throttling, PII masking."""
import hashlib, hmac, os, secrets, time, re, logging
from typing import Optional
import jwt
from fastapi import Depends, HTTPException, Header
from .config import settings

log = logging.getLogger("nexus.security")
_RUNTIME_SECRET = secrets.token_urlsafe(48)

ROLE_PERMISSIONS = {
    "admin": {"*"},
    "coordinator": {"upload", "run_workflow", "approve", "view_candidates", "view_reports",
                    "manage_jobs", "copilot", "view_analytics", "view_agents"},
    "student": {"copilot_basic", "view_agents"},
}


def secret() -> str:
    s = settings.jwt_secret
    if not s:
        log.warning("JWT_SECRET not set - using a random per-process secret (tokens reset on restart).")
        return _RUNTIME_SECRET
    return s


def hash_password(pw: str, salt: Optional[bytes] = None) -> str:
    salt = salt or os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 200_000)
    return salt.hex() + "$" + dk.hex()


def verify_password(pw: str, stored: str) -> bool:
    try:
        salt_hex, dk_hex = stored.split("$")
        dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt_hex), 200_000)
        return hmac.compare_digest(dk.hex(), dk_hex)
    except Exception:
        return False


def make_token(user: dict) -> str:
    payload = {"sub": user["id"], "role": user["role"], "email": user["email"],
               "exp": int(time.time()) + settings.jwt_expire_min * 60}
    return jwt.encode(payload, secret(), algorithm="HS256")


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, secret(), algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "Invalid or expired token")


_attempts: dict = {}


def check_throttle(key: str, limit: int = 5, window: int = 300):
    now = time.time()
    recent = [t for t in _attempts.get(key, []) if now - t < window]
    _attempts[key] = recent
    if len(recent) >= limit:
        raise HTTPException(429, "Too many failed login attempts. Try again in a few minutes.")


def record_failure(key: str):
    _attempts.setdefault(key, []).append(time.time())


def clear_failures(key: str):
    _attempts.pop(key, None)


def has_perm(role: str, perm: str) -> bool:
    perms = ROLE_PERMISSIONS.get(role, set())
    return "*" in perms or perm in perms


def current_user(authorization: Optional[str] = Header(None)) -> dict:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Missing bearer token")
    return decode_token(authorization.split(" ", 1)[1])


def require(*perms: str):
    def dep(user: dict = Depends(current_user)) -> dict:
        if not any(has_perm(user["role"], p) for p in perms):
            raise HTTPException(403, f"Role '{user['role']}' is not allowed to perform this action")
        return user
    return dep


_EMAIL = re.compile(r"([^@\s]{1,2})[^@\s]*(@.+)")


def mask_email(e: Optional[str]) -> Optional[str]:
    if not e:
        return e
    m = _EMAIL.match(e)
    return f"{m.group(1)}***{m.group(2)}" if m else "***"


def mask_phone(p: Optional[str]) -> Optional[str]:
    if not p:
        return p
    digits = re.sub(r"\D", "", p)
    return "*" * max(0, len(digits) - 3) + digits[-3:]
