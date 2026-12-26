"""A tiny OAuth authorization server for local tests. DEMO ONLY.

In a real system this is your identity provider (Entra ID, Okta, Auth0, Keycloak,
Amazon Cognito). You do not write it. It is here so the whole flow can run offline.
"""
import base64
import time

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

# client_id -> (secret, customer the client acts for, scopes it may get). Demo values.
CLIENTS = {
    "support-agent": ("demo-secret-1", "C001", ["orders:read", "tickets:write"]),
    "refund-agent": ("demo-secret-2", "C001", ["orders:read", "tickets:write", "refunds:write"]),
}


class AuthServer:
    def __init__(self, issuer: str):
        self.issuer = issuer
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.issued = []                              # for the demo printout

    def mint(self, sub: str, scopes: list[str], audience: str, client_id: str, ttl: int = 300) -> str:
        now = int(time.time())
        claims = {"iss": self.issuer, "sub": sub, "aud": audience, "client_id": client_id,
                  "scope": " ".join(scopes), "iat": now, "exp": now + ttl}
        return jwt.encode(claims, self.key, algorithm="RS256", headers={"kid": "demo-1"})

    async def metadata(self, request: Request):
        return JSONResponse({
            "issuer": self.issuer,
            "authorization_endpoint": f"{self.issuer}/authorize",
            "token_endpoint": f"{self.issuer}/token",
            "jwks_uri": f"{self.issuer}/jwks",
            "response_types_supported": ["code"],
            "grant_types_supported": ["client_credentials"],
            "token_endpoint_auth_methods_supported": ["client_secret_basic", "client_secret_post"],
            "code_challenge_methods_supported": ["S256"],
        })

    async def jwks(self, request: Request):
        public = jwt.algorithms.RSAAlgorithm.to_jwk(self.key.public_key(), as_dict=True)
        return JSONResponse({"keys": [{**public, "kid": "demo-1", "use": "sig", "alg": "RS256"}]})

    async def token(self, request: Request):
        form = await request.form()
        client_id, secret = form.get("client_id"), form.get("client_secret")
        header = request.headers.get("authorization", "")
        if header.startswith("Basic "):
            client_id, secret = base64.b64decode(header[6:]).decode().split(":", 1)
        known = CLIENTS.get(client_id)
        if not known or known[0] != secret:
            return JSONResponse({"error": "invalid_client"}, status_code=401)
        if form.get("grant_type") != "client_credentials":
            return JSONResponse({"error": "unsupported_grant_type"}, status_code=400)
        resource = form.get("resource")               # RFC 8707: which server the token is for
        if not resource:
            return JSONResponse({"error": "invalid_target"}, status_code=400)
        wanted = (form.get("scope") or " ".join(known[2])).split()
        granted = [s for s in wanted if s in known[2]]
        token = self.mint(known[1], granted, resource, client_id)
        self.issued.append({"client_id": client_id, "resource": resource, "scope": " ".join(granted)})
        return JSONResponse({"access_token": token, "token_type": "Bearer", "expires_in": 300,
                             "scope": " ".join(granted)})

    def app(self) -> Starlette:
        return Starlette(routes=[
            Route("/.well-known/oauth-authorization-server", self.metadata),
            Route("/jwks", self.jwks),
            Route("/token", self.token, methods=["POST"]),
        ])
