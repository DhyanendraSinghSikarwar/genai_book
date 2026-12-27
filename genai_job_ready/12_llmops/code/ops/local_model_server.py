"""A minimal OpenAI-compatible /v1/chat/completions server over a small open model (CPU).

Run with a Python that has torch and transformers. For real serving use vLLM (chapter 11).
"""
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

from transformers import AutoModelForCausalLM, AutoTokenizer

NAME = "Qwen/Qwen2.5-0.5B-Instruct"
tok = AutoTokenizer.from_pretrained(NAME)
model = AutoModelForCausalLM.from_pretrained(NAME)


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        x = tok.apply_chat_template(req["messages"], add_generation_prompt=True,
                                    return_tensors="pt", return_dict=True)
        limit = req.get("max_tokens", 120)
        out = model.generate(**x, max_new_tokens=limit, do_sample=False, pad_token_id=tok.eos_token_id)
        new = out[0][x["input_ids"].shape[1]:]
        body = json.dumps({"model": NAME, "choices": [{
            "message": {"role": "assistant", "content": tok.decode(new, skip_special_tokens=True)},
            "finish_reason": "length" if len(new) >= limit else "stop"}],
            "usage": {"prompt_tokens": x["input_ids"].shape[1], "completion_tokens": len(new)}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    HTTPServer(("127.0.0.1", int(sys.argv[1]) if len(sys.argv) > 1 else 8099), Handler).serve_forever()
