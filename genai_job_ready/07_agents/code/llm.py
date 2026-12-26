"""Two models behind one small interface: a scripted fake (repeatable) and a small local model."""
import json
import re
from dataclasses import dataclass, field


@dataclass
class Call:
    name: str             # "" means the model wrote a call we could not parse
    args: object
    id: str = "c1"


@dataclass
class Reply:
    text: str = ""
    calls: list = field(default_factory=list)
    tokens: int = 0


class Scripted:
    """Plays back fixed replies. It proves what the CODE does, never what a model would do."""

    def __init__(self, *replies):
        self.replies, self.seen = list(replies), []

    def complete(self, messages, tools=None):
        self.seen.append([dict(m) for m in messages])
        reply = self.replies.pop(0)
        if callable(reply):
            reply = reply(messages)
        return Reply(text=reply) if isinstance(reply, str) else reply


def call(name, call_id="c1", **args):
    return Reply(calls=[Call(name, args, call_id)], tokens=50)


def parse_tool_calls(text):
    """Qwen writes calls as <tool_call>{json}</tool_call>."""
    calls = []
    blocks = re.findall(r"<tool_call>\s*(.*?)\s*(?:</tool_call>|$)", text, re.S)
    for i, block in enumerate(blocks, 1):
        try:
            data = json.loads(block)
            calls.append(Call(str(data["name"]), data.get("arguments", {}), f"c{i}"))
        except (json.JSONDecodeError, KeyError, TypeError):
            calls.append(Call("", block, f"c{i}"))
    return re.sub(r"<tool_call>.*", "", text, flags=re.S).strip(), calls


class Local:
    """Qwen2.5-1.5B-Instruct on CPU (the same model as chapter 5). Small and often wrong."""

    def __init__(self, max_new_tokens=100):
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "05_rag" / "code"))
        from models import _local
        self.tok, self.model = _local()
        self.max_new_tokens = max_new_tokens

    def complete(self, messages, tools=None):
        inputs = self.tok.apply_chat_template(messages, tools=tools, add_generation_prompt=True,
                                              return_tensors="pt", return_dict=True)
        out = self.model.generate(**inputs, max_new_tokens=self.max_new_tokens, do_sample=False,
                                  pad_token_id=self.tok.eos_token_id)
        new = out[0][inputs["input_ids"].shape[1]:]
        text, calls = parse_tool_calls(self.tok.decode(new, skip_special_tokens=True))
        return Reply(text, calls, int(inputs["input_ids"].shape[1] + len(new)))

    def ask(self, prompt, system="You are a careful assistant. Be brief."):
        return self.complete([{"role": "system", "content": system},
                              {"role": "user", "content": prompt}]).text
