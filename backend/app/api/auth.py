"""Email/password accounts backed by SQLite, using only the standard library."""
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

DB_PATH = os.getenv("AUTH_DB", str(Path(__file__).resolve().parents[2] / "users.db"))
SESSION_SECONDS = 24 * 60 * 60
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

router = APIRouter(prefix="/auth", tags=["auth"])
bearer = HTTPBearer(auto_error=False)


@contextmanager
def database():
    connection = sqlite3.connect(DB_PATH)
    try:
        with connection:  # commits on success, rolls back on error
            yield connection
    finally:
        connection.close()


def init_db() -> None:
    with database() as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, name TEXT NOT NULL,"
            " email TEXT NOT NULL UNIQUE, salt BLOB NOT NULL, password_hash BLOB NOT NULL)"
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS sessions (token_hash TEXT PRIMARY KEY,"
            " user_id INTEGER NOT NULL, expires_at REAL NOT NULL)"
        )


class Credentials(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(min_length=8, max_length=128)


class SignupRequest(Credentials):
    name: str = Field(min_length=1, max_length=80)


def hash_password(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(db: sqlite3.Connection, user_id: int, name: str, email: str) -> dict:
    token = secrets.token_urlsafe(32)
    db.execute("DELETE FROM sessions WHERE expires_at < ?", (time.time(),))
    db.execute(
        "INSERT INTO sessions VALUES (?, ?, ?)",
        (hash_token(token), user_id, time.time() + SESSION_SECONDS),
    )
    return {"token": token, "user": {"name": name, "email": email}}


@router.post("/signup", status_code=201)
def signup(body: SignupRequest) -> dict:
    name, email = body.name.strip(), body.email.strip().lower()
    if not name or not EMAIL_PATTERN.match(email):
        raise HTTPException(status_code=422, detail="Enter a name and a valid email address")
    salt = secrets.token_bytes(16)
    try:
        with database() as db:
            cursor = db.execute(
                "INSERT INTO users (name, email, salt, password_hash) VALUES (?, ?, ?, ?)",
                (name, email, salt, hash_password(body.password, salt)),
            )
            return create_session(db, cursor.lastrowid, name, email)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="An account with this email already exists") from exc


@router.post("/login")
def login(body: Credentials) -> dict:
    email = body.email.strip().lower()
    with database() as db:
        row = db.execute(
            "SELECT id, name, salt, password_hash FROM users WHERE email = ?", (email,)
        ).fetchone()
        if row is None or not hmac.compare_digest(hash_password(body.password, row[2]), row[3]):
            raise HTTPException(status_code=401, detail="Incorrect email or password")
        return create_session(db, row[0], row[1], email)


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> dict:
    if credentials:
        with database() as db:
            row = db.execute(
                "SELECT users.name, users.email FROM sessions JOIN users ON users.id = sessions.user_id"
                " WHERE token_hash = ? AND expires_at > ?",
                (hash_token(credentials.credentials), time.time()),
            ).fetchone()
        if row:
            return {"name": row[0], "email": row[1]}
    raise HTTPException(status_code=401, detail="Please log in to continue")


@router.get("/me")
def me(user: dict = Depends(current_user)) -> dict:
    return user


@router.post("/logout", status_code=204)
def logout(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> None:
    if credentials:
        with database() as db:
            db.execute("DELETE FROM sessions WHERE token_hash = ?", (hash_token(credentials.credentials),))
