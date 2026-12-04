"""Lightweight SQLite persistence for EstateIQ user accounts & saved properties."""

from __future__ import annotations

import hashlib
import hmac
from pathlib import Path
import secrets
import sqlite3
from typing import Any

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "estateiq.db"


def init_db() -> None:
    """Create SQLite tables if they do not exist."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()


def _hash_password(password: str, salt: str | None = None) -> str:
    s = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), s.encode("utf-8"), 100_000)
    return f"{s}${dk.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    try:
        salt, expected_hex = stored.split("$", 1)
    except ValueError:
        return False
    candidate = _hash_password(password, salt)
    return hmac.compare_digest(candidate, stored)


def create_user(full_name: str, email: str, password: str) -> dict[str, Any]:
    init_db()
    email_norm = email.strip().lower()
    pw_hash = _hash_password(password)
    with sqlite3.connect(DB_PATH) as conn:
        try:
            cur = conn.execute(
                "INSERT INTO users (full_name, email, password_hash) VALUES (?, ?, ?)",
                (full_name.strip(), email_norm, pw_hash),
            )
            conn.commit()
            return {"id": cur.lastrowid, "full_name": full_name.strip(), "email": email_norm}
        except sqlite3.IntegrityError as exc:
            raise ValueError("An account with this email already exists.") from exc


def authenticate_user(email: str, password: str) -> dict[str, Any] | None:
    init_db()
    email_norm = email.strip().lower()
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT id, full_name, email, password_hash FROM users WHERE email = ?",
            (email_norm,),
        ).fetchone()
    if not row:
        return None
    if not _verify_password(password, row[3]):
        return None
    return {"id": row[0], "full_name": row[1], "email": row[2]}
