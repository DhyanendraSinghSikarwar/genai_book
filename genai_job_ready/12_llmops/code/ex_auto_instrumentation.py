"""Auto-instrumentation: GenAI spans from the OpenAI SDK with no span code of our own.

Uses a stub server, so no key and no model (separate environment).
"""
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

os.environ.setdefault("OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT", "NO_CONTENT")
from opentelemetry.instrumentation.genai.openai import OpenAIInstrumentor
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter


class Stub(BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        body = json.dumps({"id": "1", "object": "chat.completion", "created": 0, "model": "stub-model",
                           "choices": [{"index": 0, "finish_reason": "stop",
                                        "message": {"role": "assistant", "content": "hello"}}],
                           "usage": {"prompt_tokens": 7, "completion_tokens": 1, "total_tokens": 8}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


server = HTTPServer(("127.0.0.1", 0), Stub)
threading.Thread(target=server.serve_forever, daemon=True).start()
memory = InMemorySpanExporter()
provider = TracerProvider()
provider.add_span_processor(SimpleSpanProcessor(memory))
OpenAIInstrumentor().instrument(tracer_provider=provider)   # one line

from openai import OpenAI  # noqa: E402

client = OpenAI(base_url=f"http://127.0.0.1:{server.server_port}/v1", api_key="not-used")
client.chat.completions.create(model="stub-model", messages=[{"role": "user", "content": "secret text"}])
for span in memory.get_finished_spans():
    print(span.name)
    for key, value in sorted(span.attributes.items()):
        print("  ", key, "=", value)
server.shutdown()
