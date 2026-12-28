import os
import time
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from main import app


issuer = "https://cognito-idp.ap-south-1.amazonaws.com/example"
client_id = "example-client"
subject = str(uuid4())
key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
claims = {
    "iss": issuer, "sub": subject, "client_id": client_id,
    "iat": int(time.time()), "exp": int(time.time()) + 60, "token_use": "access",
}


def authenticate(client, changes):
    token = jwt.encode({**claims, **changes}, key, algorithm="RS256")
    return client.get("/orders", headers={"Authorization": f"Bearer {token}"})


def main():
    fixture_keys = SimpleNamespace(get_signing_key_from_jwt=lambda token: SimpleNamespace(key=key.public_key()))
    with patch.dict(os.environ, {"COGNITO_ISSUER": issuer, "COGNITO_CLIENT_ID": client_id}):
        with patch("auth.keys", return_value=fixture_keys), TestClient(app) as client:
            assert authenticate(client, {}).status_code == 200
            for changes in (
                {"token_use": "id"}, {"client_id": "another-client"}, {"iss": "https://wrong.example"},
                {"exp": int(time.time()) - 1}, {"sub": "invalid-uuid"},
            ):
                assert authenticate(client, changes).status_code == 401
            other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
            invalid = jwt.encode(claims, other_key, algorithm="RS256")
            assert client.get("/orders", headers={"Authorization": f"Bearer {invalid}"}).status_code == 401
    print("PASS: Cognito access claims, client, issuer, expiry, subject and signature validation")


if __name__ == "__main__":
    main()
