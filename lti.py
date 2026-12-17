"""LTI 1.3 OIDC configuration and RFC 7517 JWKS discovery scaffold."""

from __future__ import annotations

import base64
import hashlib
import os
from typing import Any

from cryptography.hazmat.primitives.asymmetric import rsa


def _b64url_uint(value: int) -> str:
    raw = value.to_bytes((value.bit_length() + 7) // 8, "big")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


class LTIKeyStore:
    """Holds an RSA-2048 signing keypair and exposes only public JWKS material."""

    def __init__(self) -> None:
        self._private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        pub_numbers = self._private_key.public_key().public_numbers()
        n_b64 = _b64url_uint(pub_numbers.n)
        e_b64 = _b64url_uint(pub_numbers.e)
        thumbprint = hashlib.sha256(f"{n_b64}.{e_b64}".encode("ascii")).hexdigest()[:16]

        self.kid = f"universitas-lite-{thumbprint}"
        self._public_jwk: dict[str, Any] = {
            "kty": "RSA",
            "use": "sig",
            "alg": "RS256",
            "kid": self.kid,
            "n": n_b64,
            "e": e_b64,
        }

    def jwks(self) -> dict[str, Any]:
        return {"keys": [dict(self._public_jwk)]}

    def oidc_configuration(self, base_url: str | None = None) -> dict[str, Any]:
        origin = (base_url or os.environ.get("UNIVERSITAS_BASE_URL") or "http://localhost:8000").rstrip("/")
        return {
            "product": "Universitas Lite",
            "lti_version": "1.3.0",
            "issuer": origin,
            "oidc_login_initiation_url": f"{origin}/api/lti/oidc/login",
            "target_link_uri": f"{origin}/",
            "jwks_uri": f"{origin}/.well-known/jwks.json",
            "signing_algorithm": "RS256",
            "active_kid": self.kid,
            "claims_supported": [
                "sub",
                "iss",
                "aud",
                "exp",
                "iat",
                "nonce",
                "https://purl.imsglobal.org/spec/lti/claim/message_type",
                "https://purl.imsglobal.org/spec/lti/claim/version",
                "https://purl.imsglobal.org/spec/lti/claim/deployment_id",
                "https://purl.imsglobal.org/spec/lti/claim/target_link_uri",
                "https://purl.imsglobal.org/spec/lti/claim/roles",
            ],
            "scopes_supported": [
                "https://purl.imsglobal.org/spec/lti-ags/scope/lineitem",
                "https://purl.imsglobal.org/spec/lti-ags/scope/score",
                "https://purl.imsglobal.org/spec/lti-nrps/scope/contextmembership.readonly",
            ],
        }
