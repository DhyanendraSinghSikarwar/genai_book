"""A tool-using agent loop with the stops an interviewer looks for."""
import json


def run_agent(model, tools: dict, question: str, max_steps: int = 6) -> dict:
    """model(messages) returns {"tool": name, "args": {...}} or {"final": text}."""
    messages = [{"role": "user", "content": question}]
    seen = set()
    for step in range(1, max_steps + 1):
        action = model(messages)
        if "final" in action:
            return {"status": "done", "answer": action["final"], "steps": step, "messages": messages}
        name, args = action.get("tool"), action.get("args", {})
        messages.append({"role": "assistant", "content": json.dumps(action)})
        key = (name, json.dumps(args, sort_keys=True))
        if key in seen:  # same call again: the model is looping
            return {"status": "loop", "answer": None, "steps": step, "messages": messages}
        seen.add(key)
        if name not in tools:
            result = f"error: unknown tool {name!r}; available: {sorted(tools)}"
        else:
            try:
                result = tools[name](**args)
            except Exception as err:  # tell the model; do not crash the run
                result = f"error: {type(err).__name__}: {err}"
        messages.append({"role": "tool", "content": str(result)})
    return {"status": "max_steps", "answer": None, "steps": max_steps, "messages": messages}
