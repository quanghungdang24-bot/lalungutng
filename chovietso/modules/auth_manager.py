import hashlib
import hmac
import json
import os
import re
import time

SECRET_KEY = os.environ.get("CHOVIETSO_SESSION_SECRET", "cvs_secret_key_change_in_prod_2026").encode("utf-8")

def hash_password(password: str, salt: str) -> str:
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120000)
    return dk.hex()

def create_token(username: str, role: str) -> str:
    exp = int(time.time()) + 86400
    payload = f"{username}|{role}|{exp}"
    sig = hmac.new(SECRET_KEY, payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{payload}|{sig}"

def verify_token(token: str):
    if not token or "|" not in token:
        return None
    parts = token.split("|")
    if len(parts) != 4:
        return None
    username, role, exp_str, sig = parts
    payload = f"{username}|{role}|{exp_str}"
    expected_sig = hmac.new(SECRET_KEY, payload.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        return None
    try:
        if int(exp_str) < int(time.time()):
            return None
    except ValueError:
        return None
    return {"username": username, "role": role}

def load_users(users_path: str) -> dict:
    if not os.path.exists(users_path):
        return {}
    with open(users_path, "r", encoding="utf-8") as f:
        return json.load(f)

def save_users(users_path: str, users: dict) -> None:
    os.makedirs(os.path.dirname(users_path), exist_ok=True)
    with open(users_path, "w", encoding="utf-8") as f:
        json.dump(users, f, ensure_ascii=False, indent=2)

def register_user(users_path: str, username: str, password: str, full_name: str = ""):
    uname = (username or "").strip().lower()
    pwd = password or ""
    if not re.match(r"^[a-zA-Z0-9_.-]{3,30}$", uname):
        raise ValueError("Tên đăng nhập gồm 3-30 ký tự chữ, số, dấu gạch dưới hoặc chấm.")
    if len(pwd) < 6:
        raise ValueError("Mật khẩu phải có ít nhất 6 ký tự.")

    users = load_users(users_path)
    if uname in users:
        raise ValueError("Tên đăng nhập đã tồn tại.")

    salt = hashlib.sha256(f"{uname}:{time.time()}:{os.urandom(8).hex()}".encode("utf-8")).hexdigest()[:24]
    users[uname] = {
        "username": uname,
        "full_name": (full_name or uname).strip(),
        "role": "user",
        "salt": salt,
        "password_hash": hash_password(pwd, salt),
    }
    save_users(users_path, users)
    token = create_token(uname, "user")
    return {"username": uname, "full_name": users[uname]["full_name"], "role": "user", "token": token}

def login_user(users_path: str, username: str, password: str):
    uname = (username or "").strip().lower()
    pwd = password or ""
    users = load_users(users_path)
    user = users.get(uname)
    if not user:
        raise ValueError("Sai tên đăng nhập hoặc mật khẩu.")
    computed = hash_password(pwd, user["salt"])
    if not hmac.compare_digest(computed, user["password_hash"]):
        raise ValueError("Sai tên đăng nhập hoặc mật khẩu.")
    token = create_token(uname, user.get("role", "user"))
    return {
        "username": uname,
        "full_name": user.get("full_name", uname),
        "role": user.get("role", "user"),
        "token": token,
    }
