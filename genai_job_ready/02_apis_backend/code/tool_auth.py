import datetime as dt
import secrets

import jwt   # PyJWT

SECRET = secrets.token_hex(32)     # real life: from a secret manager, or the identity provider's public key


def issue(user, minutes=15):
    now = dt.datetime.now(dt.timezone.utc)
    claims = {"sub": user, "aud": "extract-api", "exp": now + dt.timedelta(minutes=minutes)}
    return jwt.encode(claims, SECRET, algorithm="HS256")


def who(token):
    # Fix the algorithm list and check the audience. Never decode without verification.
    return jwt.decode(token, SECRET, algorithms=["HS256"], audience="extract-api",
                      options={"require": ["exp", "sub"]})["sub"]


print("valid:", who(issue("asha")))
try:
    who(issue("asha", minutes=-1))
except jwt.ExpiredSignatureError as err:
    print("expired:", err)
