"""One async Django view in a single file, the way an AI feature sits inside a Django app.

Run:  python tool_django.py   (uses Django's test client; no server)
"""
import asyncio
import json

import django
from django.conf import settings
from django.http import JsonResponse
from django.urls import path

settings.configure(ROOT_URLCONF=__name__, ALLOWED_HOSTS=["testserver"], SECRET_KEY="test-only")


async def chars(request):
    if request.method != "POST":
        return JsonResponse({"error": "POST only"}, status=405)
    try:
        text = json.loads(request.body)["text"]
    except (ValueError, KeyError, TypeError):
        return JsonResponse({"error": "text is required"}, status=422)
    await asyncio.sleep(0.01)          # where the model call goes; run under ASGI to benefit
    return JsonResponse({"chars": len(text)})


urlpatterns = [path("chars", chars)]

if __name__ == "__main__":
    django.setup()
    from django.test import Client
    c = Client()
    ok = c.post("/chars", {"text": "abc"}, content_type="application/json")
    bad = c.post("/chars", {}, content_type="application/json")
    print(ok.status_code, ok.json(), bad.status_code)
