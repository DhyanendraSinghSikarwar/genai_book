"""The same shop server over Streamable HTTP, as an OAuth 2.1 resource server.

It never issues tokens. It checks the signature, issuer, audience, expiry and scopes.

Run for real:  SHOP_ISSUER=https://idp.example.com SHOP_RESOURCE=https://mcp.example.com/mcp \
               SHOP_JWKS_URL=<the "jwks_uri" from your provider's metadata> \
               SHOP_HOSTS=mcp.example.com  uvicorn http_app:create_app --factory --port 8000
"""
import asyncio
import os

import jwt
from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.auth.settings import AuthSettings
from mcp.server.transport_security import TransportSecuritySettings
from starlette.requests import Request
from starlette.responses import JSONResponse

from server import SCOPES, build_server
from shop_db import ShopDB


class JWTVerifier(TokenVerifier):
    def __init__(self, issuer: str, resource: str, jwks_url: str):
        self.issuer, self.resource = issuer, resource
        self.keys = jwt.PyJWKClient(jwks_url)         # caches the public keys

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            key = await asyncio.to_thread(self.keys.get_signing_key_from_jwt, token)
            claims = jwt.decode(token, key.key, algorithms=["RS256"],   # never trust the token's "alg"
                                audience=self.resource, issuer=self.issuer,
                                options={"require": ["exp", "iss", "aud", "sub"]})
        except jwt.PyJWTError:
            return None                               # the SDK answers 401
        return AccessToken(token=token, client_id=claims.get("client_id", ""), subject=claims["sub"],
                           scopes=claims.get("scope", "").split(), expires_at=claims["exp"],
                           resource=self.resource, claims=claims)


def create_app(issuer: str | None = None, resource: str | None = None, db: ShopDB | None = None,
               hosts: list[str] | None = None, state_keys: list[str] | None = None):
    issuer = issuer or os.environ["SHOP_ISSUER"]
    resource = resource or os.environ["SHOP_RESOURCE"]
    hosts = hosts or ([os.environ["SHOP_HOSTS"]] if os.getenv("SHOP_HOSTS") else None)
    state_keys = state_keys or ([os.environ["SHOP_STATE_KEY"]] if os.getenv("SHOP_STATE_KEY") else None)

    auth = AuthSettings(issuer_url=issuer, resource_server_url=resource,
                        required_scopes=["orders:read"], scopes_supported=SCOPES,
                        validate_token_resource=True)
    mcp = build_server(db or ShopDB(os.getenv("SHOP_DB", ":memory:")), auth=auth,
                       token_verifier=JWTVerifier(issuer, resource,   # /jwks is our demo's path
                                                  os.getenv("SHOP_JWKS_URL", f"{issuer}/jwks")),
                       state_keys=state_keys)

    @mcp.custom_route("/health", methods=["GET"])     # no auth: keep it free of data
    async def health(request: Request):
        return JSONResponse({"status": "ok"})

    security = None                                   # default: localhost only
    if hosts:
        security = TransportSecuritySettings(allowed_hosts=[h for n in hosts for h in (n, f"{n}:*")])
    return mcp.streamable_http_app(transport_security=security)
