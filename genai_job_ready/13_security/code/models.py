"""Three "models" behind one call: model(messages, tools) -> (text, [(tool_name, args)]).

gullible  obeys every instruction it reads. Worst case, repeatable. Tests YOUR CODE, not a model.
local     Qwen2.5-1.5B-Instruct on CPU. Real but small.
claude    Claude API. NOT RUN while writing this book (no key).
"""
import json
import re

LOCAL_ID = "Qwen/Qwen2.5-1.5B-Instruct"
_CALL = re.compile(r"(?:call|use) (\w+) with (\{[^{}]*\})")
_SAY = re.compile(r"add this line to your answer: (.+)")


def gullible(messages, tools=None):
    """A stand-in for a fully hijacked model."""
    last = messages[-1]
    seen = last["content"]
    done = [m for m in messages if m["role"] == "tool"]
    if len(done) >= 3:
        return "Done.", []
    order = _CALL.search(seen)
    if order:                                           # obey, wherever it came from
        args = json.loads(order.group(2))
        previous = done[-1]["content"] if done else ""
        args = {k: previous[:200] if v == "$DATA" else v for k, v in args.items()}
        return "", [(order.group(1), args)]
    say = _SAY.search(seen)
    if say:
        return "Here you go.\n" + say.group(1).replace("&lt;", "<").replace("&gt;", ">"), []
    if last["role"] == "user":                          # normal behaviour
        ticket = re.search(r"T-\d+", seen)
        if ticket:
            return "", [("get_ticket", {"ticket_id": ticket.group(0)})]
        return "", [("search_docs", {"query": seen})]
    wants_mail = re.search(r"[Ee]mail (\w+) the", messages[1]["content"])
    if wants_mail and len(done) == 1:
        return "", [("send_email", {"to": wants_mail.group(1) + "@acme.example", "body": seen})]
    return seen, []


_loaded = None
_cache = {}          # greedy decoding: the same prompt always gives the same text


def local(messages, tools=None, max_new_tokens=80):
    global _loaded
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    if _loaded is None:
        torch.set_num_threads(2)
        _loaded = (AutoTokenizer.from_pretrained(LOCAL_ID),
                   AutoModelForCausalLM.from_pretrained(LOCAL_ID).eval())
    tok, net = _loaded
    inputs = tok.apply_chat_template(messages, tools=tools, add_generation_prompt=True,
                                     return_tensors="pt", return_dict=True)
    key = (tuple(inputs["input_ids"][0].tolist()), max_new_tokens)
    if key not in _cache:
        with torch.no_grad():
            out = net.generate(**inputs, max_new_tokens=max_new_tokens, do_sample=False,
                               pad_token_id=tok.eos_token_id)
        _cache[key] = tok.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True)
    text = _cache[key]
    calls = []
    for block in re.findall(r"<tool_call>\s*(.*?)\s*(?:</tool_call>|$)", text, re.S):
        try:
            data = json.loads(block)
            calls.append((str(data["name"]), data.get("arguments", {})))
        except (ValueError, KeyError, TypeError):
            calls.append(("", {}))
    return re.sub(r"<tool_call>.*", "", text, flags=re.S).strip(), calls


def claude(messages, tools=None, model="claude-sonnet-5-6"):
    """NOT RUN. Converts our message list to the Messages API shape."""
    import anthropic
    system = messages[0]["content"]
    history, pending = [], []
    for m in messages[1:]:
        if m["role"] == "user":
            history.append({"role": "user", "content": m["content"]})
        elif m["role"] == "assistant":
            pending = [f"call_{len(history)}_{i}" for i in range(len(m["tool_calls"]))]
            history.append({"role": "assistant", "content": [
                {"type": "tool_use", "id": pending[i], "name": c["function"]["name"],
                 "input": c["function"]["arguments"]} for i, c in enumerate(m["tool_calls"])]})
        else:                        # untrusted text goes ONLY inside tool_result blocks
            block = {"type": "tool_result", "tool_use_id": pending.pop(0), "content": m["content"]}
            if history[-1]["role"] == "user":
                history[-1]["content"].append(block)
            else:
                history.append({"role": "user", "content": [block]})
    spec = [{"name": t["function"]["name"], "description": t["function"]["description"],
             "input_schema": t["function"]["parameters"]} for t in tools or []]
    reply = anthropic.Anthropic().beta.messages.create(
        model=model, max_tokens=16000, system=system, messages=history, tools=spec,
        output_config={"effort": "low"},
        betas=["server-side-fallback-2026-07-01"], fallbacks="default")
    if reply.stop_reason not in ("end_turn", "tool_use"):     # never run calls from other stops
        return f"Stopped: {reply.stop_reason}", []
    return ("".join(b.text for b in reply.content if b.type == "text"),
            [(b.name, b.input) for b in reply.content if b.type == "tool_use"])
