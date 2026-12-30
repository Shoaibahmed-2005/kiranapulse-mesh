"""Local email/password authentication backed by PostgreSQL.

Provides /auth/signup and /auth/login returning HS256 JWTs compatible with
apps/api/auth.py when AUTH_JWT_SECRET is configured (no AWS Cognito required).
"""

from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import os
import secrets
from uuid import uuid4

import jwt
from fastapi import APIRouter, HTTPException
import psycopg
from pydantic import BaseModel, Field

from checkout import connect

router = APIRouter(prefix="/auth", tags=["auth"])

LOCAL_ISSUER = "kiranapulse-local"
TOKEN_TTL_SECONDS = 8 * 60 * 60  # 8 hours
SCRYPT_N = 2**14
SCRYPT_R = 8
SCRYPT_P = 1


def local_auth_secret() -> str | None:
    secret = os.getenv("AUTH_JWT_SECRET", "").strip()
    return secret if len(secret) >= 32 else None


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
    )
    salt_b64 = base64.urlsafe_b64encode(salt).decode("ascii")
    hash_b64 = base64.urlsafe_b64encode(digest).decode("ascii")
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${salt_b64}${hash_b64}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n_s, r_s, p_s, salt_b64, expected_b64 = stored.split("$")
        if scheme != "scrypt":
            return False
        salt = base64.urlsafe_b64decode(salt_b64.encode("ascii"))
        expected = base64.urlsafe_b64decode(expected_b64.encode("ascii"))
        derived = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=int(n_s),
            r=int(r_s),
            p=int(p_s),
        )
        return hmac.compare_digest(derived, expected)
    except (ValueError, TypeError):
        return False


def issue_token(user_id: str, email: str, secret: str) -> dict:
    now = datetime.now(timezone.utc)
    expires = now + timedelta(seconds=TOKEN_TTL_SECONDS)
    payload = {
        "sub": user_id,
        "email": email,
        "iss": LOCAL_ISSUER,
        "iat": int(now.timestamp()),
        "exp": int(expires.timestamp()),
        "token_use": "access",
    }
    token = jwt.encode(payload, secret, algorithm="HS256")
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": TOKEN_TTL_SECONDS,
        "user": {"id": user_id, "email": email},
    }


def _normalize_email(email: str) -> str:
    cleaned = email.strip().lower()
    if "@" not in cleaned or cleaned.startswith("@") or cleaned.endswith("@") or " " in cleaned:
        raise HTTPException(422, "Enter a valid email address")
    return cleaned


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)


@router.post("/signup", status_code=201)
def signup(body: Credentials):
    secret = local_auth_secret()
    if not secret:
        raise HTTPException(503, "Local sign-in is not configured (set AUTH_JWT_SECRET)")
    email = _normalize_email(body.email)
    user_id = str(uuid4())
    password_hash = hash_password(body.password)
    try:
        with connect() as db:
            db.execute(
                "INSERT INTO local_users (id, email, password_hash) VALUES (%s, %s, %s)",
                (user_id, email, password_hash),
            )
    except psycopg.errors.UniqueViolation as exc:
        raise HTTPException(409, "An account with this email already exists") from exc
    return issue_token(user_id, email, secret)


@router.post("/login")
def login(body: Credentials):
    secret = local_auth_secret()
    if not secret:
        raise HTTPException(503, "Local sign-in is not configured (set AUTH_JWT_SECRET)")
    email = _normalize_email(body.email)
    with connect() as db:
        row = db.execute(
            "SELECT id, email, password_hash FROM local_users WHERE email = %s",
            (email,),
        ).fetchone()
    if not row or not verify_password(body.password, row["password_hash"]):
        raise HTTPException(401, "Invalid email or password")
    return issue_token(str(row["id"]), row["email"], secret)
