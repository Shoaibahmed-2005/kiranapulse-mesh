import os
from functools import lru_cache
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

bearer = HTTPBearer(auto_error=False)


@lru_cache(maxsize=4)
def keys(issuer):
    return jwt.PyJWKClient(f"{issuer}/.well-known/jwks.json", timeout=4)


def current_user(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> UUID:
    if credentials is None:
        raise HTTPException(401, "Sign in first", headers={"WWW-Authenticate": "Bearer"})
    local_secret = os.getenv("AUTH_JWT_SECRET", "").strip()
    issuer = os.getenv("COGNITO_ISSUER", "").rstrip("/")
    client = os.getenv("COGNITO_CLIENT_ID")
    token = credentials.credentials
    if local_secret and not issuer:
        if len(local_secret) < 32:
            raise HTTPException(503, "Sign-in provider is not configured")
        try:
            claims = jwt.decode(
                token,
                local_secret,
                algorithms=["HS256"],
                issuer="kiranapulse-local",
                options={"verify_aud": False, "require": ["sub", "iss", "exp", "iat"]},
            )
            if claims.get("token_use") != "access":
                raise ValueError("Unexpected token use")
            return UUID(claims["sub"])
        except (jwt.PyJWTError, ValueError, TypeError) as exc:
            raise HTTPException(401, "Session is invalid or expired") from exc
    if not issuer or not client:
        raise HTTPException(503, "Sign-in provider is not configured")
    try:
        claims = jwt.decode(
            token, keys(issuer).get_signing_key_from_jwt(token).key,
            algorithms=["RS256"], issuer=issuer,
            options={"verify_aud": False, "require": ["sub", "iss", "exp", "iat"]},
        )
        if claims.get("token_use") != "access" or claims.get("client_id") != client:
            raise ValueError("Unexpected token use or client")
        return UUID(claims["sub"])
    except jwt.PyJWKClientConnectionError as exc:
        raise HTTPException(503, "Sign-in provider is unavailable") from exc
    except (jwt.PyJWTError, ValueError, TypeError) as exc:
        raise HTTPException(401, "Session is invalid or expired") from exc
