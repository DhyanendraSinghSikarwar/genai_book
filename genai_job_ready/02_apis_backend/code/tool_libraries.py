"""tenacity, LiteLLM and Instructor, each against the local fake vendor (no real provider)."""
import socket
import threading
import time

import uvicorn
from pydantic import BaseModel
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_random_exponential

from fake_vendor import make_vendor


def start(app):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.01)
    return f"http://127.0.0.1:{port}", server, thread


class Receipt(BaseModel):
    company: str
    date: str | None
    total: float


def with_tenacity():
    calls = []

    @retry(retry=retry_if_exception_type(ConnectionError), stop=stop_after_attempt(4),
           wait=wait_random_exponential(multiplier=0.05, max=1), reraise=True)
    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise ConnectionError
        return "ok"
    print("tenacity:", flaky(), "after", len(calls), "calls")


def with_litellm(url, vendor):
    from litellm import Router
    deployments = [
        {"model_name": "primary", "litellm_params": {
            "model": "openai/model-a", "api_base": url + "/openai", "api_key": "test"}},
        {"model_name": "backup", "litellm_params": {
            "model": "openai/model-b", "api_base": url + "/openai", "api_key": "test"}}]
    router = Router(model_list=deployments, fallbacks=[{"primary": ["backup"]}], num_retries=0)
    vendor.state.script = [529, 200]           # first call fails, the fallback succeeds
    res = router.completion(model="primary", messages=[{"role": "user", "content": "hi"}])
    print("litellm: answered by", res.model, "| tokens", res.usage.total_tokens)


def with_instructor(url):
    import instructor
    import openai
    client = instructor.from_openai(openai.OpenAI(api_key="test", base_url=url + "/openai"))
    out = client.chat.completions.create(model="model-a", response_model=Receipt, max_retries=1,
                                         messages=[{"role": "user", "content": "receipt"}])
    print("instructor:", out)


if __name__ == "__main__":
    vendor = make_vendor()
    url, server, thread = start(vendor)
    try:
        with_tenacity()
        with_litellm(url, vendor)
        with_instructor(url)
    finally:
        server.should_exit = True
        thread.join(5)
