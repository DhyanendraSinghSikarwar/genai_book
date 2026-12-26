"""The tool calling loop, written by hand. Use one provider for a whole conversation."""
import asyncio
import json
import logging

from pydantic import BaseModel, ConfigDict, ValidationError

from core import Request, Usage

log = logging.getLogger("tools")


class OrderArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    order_id: str


def schema_for(model):
    s = model.model_json_schema()
    s["additionalProperties"] = False
    s["required"] = list(s["properties"])
    return s


ORDERS = {"A-1": "shipped", "A-2": "packing"}       # example data


async def order_status(args: OrderArgs):
    # A real tool also checks that the signed-in user owns this order.
    if args.order_id not in ORDERS:
        raise KeyError("no such order")
    return ORDERS[args.order_id]


TOOLS = {"order_status": (order_status, OrderArgs, "Look up the status of one order by its id.")}


async def run_tool(call, tools, timeout_s):
    """Never raise into the loop: a failed tool becomes an error result the model can read."""
    try:
        if call.name not in tools:
            raise KeyError(f"unknown tool {call.name}")
        fn, args_model, _ = tools[call.name]
        args = args_model.model_validate(call.args)        # model output is untrusted input
        output, is_error = await asyncio.wait_for(fn(args), timeout_s), False
    except (KeyError, ValidationError, TimeoutError) as err:
        output, is_error = f"{type(err).__name__}: {err}", True
    except Exception as err:       # other errors may hold secrets: log them, send only the type
        log.exception("tool %s failed", call.name)
        output, is_error = f"{type(err).__name__}: the tool failed", True
    return {"id": call.id, "name": call.name, "output": json.dumps(output), "is_error": is_error}


async def agent(provider, question, tools=TOOLS, max_turns=5, timeout_s=10.0):
    specs = [{"name": n, "description": d, "parameters": schema_for(m)} for n, (_, m, d) in tools.items()]
    messages = [{"role": "user", "content": question}]
    usage, seen = Usage(), set()
    for turn in range(1, max_turns + 1):
        reply = await provider.complete(Request(messages, tools=specs))
        usage = usage + reply.usage
        if reply.stop != "tool_use":
            return {"answer": reply.text, "stop": reply.stop, "turns": turn, "usage": usage}
        keys = {(c.name, json.dumps(c.args, sort_keys=True)) for c in reply.tool_calls}
        if keys <= seen:       # the model asks for exactly what it already got
            return {"answer": "", "stop": "repeating", "turns": turn, "usage": usage}
        seen |= keys
        messages.append({"role": "assistant", "content": reply.text,
                         "tool_calls": reply.tool_calls, "raw": reply.raw})
        results = await asyncio.gather(*(run_tool(c, tools, timeout_s) for c in reply.tool_calls))
        messages.append({"role": "tool", "results": list(results)})
    return {"answer": "", "stop": "max_turns", "turns": max_turns, "usage": usage}
