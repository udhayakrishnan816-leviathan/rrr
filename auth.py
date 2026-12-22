import os
import sqlite3
import hashlib
import secrets
import importlib
from pathlib import Path

try:
    bcrypt = importlib.import_module("bcrypt")
except ImportError:
    bcrypt = None

DB_PATH = Path(__file__).parent / "data" / "users.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
VALID_ROLES = {"admin", "hr", "finance", "employee"}


def hash_password(password):
    if bcrypt is not None:
        return bcrypt.hashpw(password.encode(), bcrypt.gensalt())
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 600000).hex()
    return f"pbkdf2_sha256${salt}${digest}".encode()


def verify_password(password, password_hash):
    if isinstance(password_hash, memoryview):
        password_hash = password_hash.tobytes()
    if isinstance(password_hash, bytes):
        value = password_hash.decode("ascii", errors="ignore")
        if value.startswith("pbkdf2_sha256$"):
            try:
                _, salt, expected = value.split("$", 2)
                actual = hashlib.pbkdf2_hmac(
                    "sha256", password.encode(), salt.encode(), 600000
                ).hex()
                return secrets.compare_digest(actual, expected)
            except (ValueError, UnicodeEncodeError):
                return False
        if bcrypt is not None:
            try:
                return bcrypt.checkpw(password.encode(), password_hash)
            except (ValueError, TypeError):
                return False
    return False

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash BLOB NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('admin','hr','finance','employee')),
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        username = os.getenv("BOOTSTRAP_ADMIN_USERNAME", "admin").strip()
        password = os.getenv("BOOTSTRAP_ADMIN_PASSWORD", "yourpassword123")
        if username and password:
            exists = conn.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()
            if not exists:
                hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt())
                conn.execute("INSERT INTO users(username,password_hash,role) VALUES(?,?,?)",
                             (username, hashed, "admin"))
                

def authenticate(username, password):
    if not username or not password:
        return None
    with get_conn() as conn:
        row = conn.execute("SELECT username,password_hash,role FROM users WHERE username=?",
                           (username,)).fetchone()
    if not row:
        return None
    try:
        valid = bcrypt.checkpw(password.encode(), row["password_hash"])
    except (ValueError, TypeError):
        return None
    if not valid:
        return None
    return {"username": row["username"], "role": row["role"]}

def create_user(username, password, role):
    if not username or len(username) < 3:
        raise ValueError("Username must contain at least 3 characters.")
    if len(password) < 12:
        raise ValueError("Password must contain at least 12 characters.")
    if role not in VALID_ROLES:
        raise ValueError("Invalid role.")
    hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt())
    try:
        with get_conn() as conn:
            conn.execute("INSERT INTO users(username,password_hash,role) VALUES(?,?,?)",
                         (username, hashed, role))
    except sqlite3.IntegrityError:
        raise ValueError("That username already exists.")

def list_users():
    with get_conn() as conn:
        rows = conn.execute("SELECT username,role,created_at FROM users ORDER BY username").fetchall()
    return [dict(row) for row in rows]

def delete_user(username):
    with get_conn() as conn:
        conn.execute("DELETE FROM users WHERE username=?", (username,))
