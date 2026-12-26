"""Agent patterns in plain Python. `model.complete(messages, tools)` and `ask(prompt)` are the only
things they need from a model, so each one runs with a scripted fake or a real model."""
import json
import re
from concurrent.futures import ThreadPoolExecutor

from shop import TOOLS, Ctx, ToolError, as_text, specs


def call_tool(ctx, name, args, tools):
    try:
        tool = tools[name]
        if tool.needs_approval:                  # these patterns have no gate: use agent.py
            return {"error": f"{name} needs a person's approval and cannot run here"}
        return tool.fn(ctx, tool.args.model_validate(args))
    except KeyError:
        return {"error": f"unknown tool {name}"}
    except (ValueError, ToolError) as err:      # pydantic's ValidationError is a ValueError
        return {"error": str(err)}


def read_only(tools=TOOLS):
    return {n: t for n, t in tools.items() if n in ("list_orders", "get_order", "search_policy")}


def first_json(text):
    match = re.search(r"[\[{].*[\]}]", text, re.S)
    try:
        return json.loads(match.group()) if match else None
    except json.JSONDecodeError:
        return None


# ---------------------------------------------------------------- ReAct, text form
REACT = """Answer the question with these tools:
{tools}
Write exactly one of:
Thought: <why>
Action: <tool name>
Action Input: <JSON>
or:
Thought: <why>
Final Answer: <answer>

Question: {question}
{pad}"""


def react(ask, ctx, question, tools=None, max_steps=4):
    """The original ReAct shape: actions are plain text that we parse. Modern APIs return
    structured tool calls instead; use this form only for models without tool calling."""
    tools = tools or read_only()
    listing = "\n".join(f"- {n}: {t.description} Input keys: {list(t.args.model_fields)}" for n, t in tools.items())
    pad, steps = "", []
    for _ in range(max_steps):
        text = ask(REACT.format(tools=listing, question=question, pad=pad))
        action = re.search(r"Action:\s*([\w.]+)\s*\n\s*Action Input:\s*(\{.*?\})", text, re.S)
        if action:          # check the action first: models often invent the rest of the story
            args = first_json(action.group(2))
            result = call_tool(ctx, action.group(1), args or {}, tools)
            steps.append((action.group(1), args))
            pad += f"{text[:action.end()]}\nObservation: {as_text(result)}\n"
            continue
        final = re.search(r"Final Answer:\s*(.+)", text, re.S)
        if final:
            return {"answer": final.group(1).strip(), "steps": steps, "stop": "answer"}
        pad += f"{text}\nObservation: wrong format. Follow the format exactly.\n"
    return {"answer": "", "steps": steps, "stop": "max_steps"}


# ---------------------------------------------------------------- plan and execute
PLAN = """Make a plan to do this task. Tools:
{tools}
Task: {task}
{feedback}Reply with a JSON list only, for example:
[{{"tool": "get_order", "args": {{"order_id": "O-1001"}}}}]"""


def check_plan(plan, tools, max_steps=5):
    """Reject a bad plan BEFORE anything runs."""
    if not isinstance(plan, list) or not 1 <= len(plan) <= max_steps:
        return f"the plan must be a list of 1 to {max_steps} steps"
    for i, step in enumerate(plan, 1):
        if not isinstance(step, dict) or not isinstance(step.get("tool"), str) or step["tool"] not in tools:
            return f"step {i}: unknown tool"
        try:
            tools[step["tool"]].args.model_validate(step.get("args", {}))
        except ValueError as err:
            return f"step {i}: bad arguments ({err.errors()[0]['msg']})"
    return ""


def plan_execute(ask, ctx, task, tools=None, replans=1):
    tools = tools or read_only()
    listing = "\n".join(f"- {n}{list(t.args.model_fields)}: {t.description}" for n, t in tools.items())
    feedback = ""
    for attempt in range(replans + 1):
        plan = first_json(ask(PLAN.format(tools=listing, task=task, feedback=feedback)))
        problem = check_plan(plan, tools)
        if problem:
            feedback = f"Your last plan was rejected: {problem}\n"
            continue
        results = []
        for step in plan:
            result = call_tool(ctx, step["tool"], step.get("args", {}), tools)
            results.append({"tool": step["tool"], "result": result})
            if isinstance(result, dict) and "error" in result:
                feedback = f"Done so far: {as_text(results)}. Plan the remaining work differently.\n"
                break
        else:
            return {"ok": True, "results": results, "plans": attempt + 1}
    return {"ok": False, "why": feedback, "plans": replans + 1}


# ---------------------------------------------------------------- reflection
def reflect(generate, critique, task, rounds=2):
    """Draft, check, revise. `critique` returns a list of problems; empty means pass.
    It can be code (best), another model call, or a person."""
    draft = generate(task)
    for round_ in range(rounds):
        problems = critique(draft)
        if not problems:
            return draft, round_, True
        draft = generate(f"{task}\nYour draft: {draft}\nFix these problems: {'; '.join(problems)}")
    return draft, rounds, not critique(draft)


# ---------------------------------------------------------------- routing
def route(classify, text, handlers, fallback):
    """One cheap decision, then fixed code. An unknown label goes to the fallback, never to a guess."""
    label = classify(text).strip().lower()
    return label if label in handlers else fallback, handlers.get(label, handlers[fallback])(text)


# ---------------------------------------------------------------- supervisor (orchestrator-worker)
SUPERVISOR = """You lead these workers: {workers}.
Task: {task}
Results so far: {results}
Reply with JSON only: {{"next": "<worker or finish>", "input": "<what to do, or the final answer>"}}"""


def supervisor(ask, task, workers, max_rounds=4):
    """Workers see only the instruction they are given (isolated context), and return a result."""
    results = []
    for _ in range(max_rounds):
        choice = first_json(ask(SUPERVISOR.format(workers=list(workers), task=task, results=as_text(results))))
        if not isinstance(choice, dict):
            return {"ok": False, "why": "unreadable", "results": results}
        if choice.get("next") == "finish":
            return {"ok": True, "answer": choice.get("input", ""), "results": results}
        if not isinstance(choice.get("next"), str) or choice["next"] not in workers:
            return {"ok": False, "why": "unknown worker", "results": results}
        results.append({"worker": choice["next"], "result": workers[choice["next"]](choice.get("input", ""))})
    return {"ok": False, "why": "max_rounds", "results": results}


def fan_out(worker, items, max_parallel=4):
    """Independent subtasks in parallel. Bounded, so you do not hit the provider's rate limit."""
    with ThreadPoolExecutor(max_parallel) as pool:
        return list(pool.map(worker, items))


# ---------------------------------------------------------------- handoff and swarm
def transfer_spec(target):
    return {"type": "function", "function": {
        "name": f"transfer_to_{target}", "description": f"Hand this conversation to the {target} agent.",
        "parameters": {"type": "object", "properties": {}}}}


def handoff_run(model, ctx, agents, start, messages, max_steps=8, max_handoffs=3):
    """One conversation, one ACTIVE agent at a time. An agent is (instructions, tools, may_transfer_to).
    Only the start agent can transfer: a triage desk. Everyone can transfer to everyone: a swarm."""
    active, path, handoffs = start, [start], 0
    for _ in range(max_steps):
        instructions, tool_names, targets = agents[active]
        tools = {n: TOOLS[n] for n in tool_names}
        reply = model.complete([{"role": "system", "content": instructions}, *messages],
                               specs(tools) + [transfer_spec(t) for t in targets])
        if not reply.calls:
            return {"answer": reply.text, "active": active, "path": path, "stop": "answer"}
        for call in reply.calls[:1]:                     # one action per step keeps ownership clear
            messages.append({"role": "assistant", "content": reply.text, "tool_calls": [
                {"type": "function", "function": {"name": call.name, "arguments": call.args or {}}}]})
            target = call.name.removeprefix("transfer_to_")
            if call.name.startswith("transfer_to_") and target in targets:
                handoffs += 1
                if handoffs > max_handoffs:               # two agents passing the customer back and forth
                    return {"answer": "", "active": active, "path": path, "stop": "max_handoffs"}
                active = target
                path.append(target)
                result = {"transferred_to": target}
            elif tools.get(call.name) and not tools[call.name].needs_approval:
                result = call_tool(ctx, call.name, call.args, tools)
            else:                                          # approval tools belong in agent.py's gate
                result = {"error": "not allowed here"}
            messages.append({"role": "tool", "name": call.name, "content": as_text(result)})
    return {"answer": "", "active": active, "path": path, "stop": "max_steps"}


TRIAGE = {
    "triage": ("You route shop customers. Transfer to orders or billing.", [], ["orders", "billing"]),
    "orders": ("You handle order status and cancellation.", ["list_orders", "get_order", "cancel_order"], []),
    "billing": ("You explain money and refund rules.", ["get_order", "search_policy"], []),
}
SWARM = {name: (text, tools, [t for t in ("orders", "billing") if t != name])
         for name, (text, tools, _) in TRIAGE.items() if name != "triage"}
