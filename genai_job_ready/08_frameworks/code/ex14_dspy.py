"""DSPy: you declare inputs, outputs and tools; DSPy writes the prompt. Chapter 3 covers
optimisers. Here: the ReAct module, run with DSPy's own scripted test model.

    python ex14_dspy.py

DummyLM returns the answers we give it, so this shows the machinery, not model quality.
With a model: dspy.configure(lm=dspy.LM("anthropic/claude-sonnet-5-6")).
"""
import dspy
from dspy.utils import DummyLM

import shop



def turn(thought, name, **args):
    return {"next_thought": thought, "tool_calls": {"tool_calls": [{"name": name, "args": args}]}}


# ReAct ends when the model calls the built-in tool "submit" with the output fields.
lm = DummyLM([
    turn("Look up the order.", "get_order", order_id="A-1001"),
    turn("I have the facts.", "submit",
         reply="Order A-1001 can be refunded.", needs_refund=True),
])
dspy.configure(lm=lm)


class Support(dspy.Signature):
    """Answer a customer of an online shop."""

    request: str = dspy.InputField()
    reply: str = dspy.OutputField()
    needs_refund: bool = dspy.OutputField()


shop.reset()
agent = dspy.ReAct(Support, tools=[shop.get_order], max_iters=4)
result = agent(request=shop.TASK)
print("reply:", result.reply, "| needs_refund:", result.needs_refund)
print("ended because:", result.termination_reason)
print("history:", str(result.history)[:150])
# The refund itself stays in ordinary code, behind your own approval step.
print("model calls:", len(lm.history))
print("system prompt DSPy wrote (first lines):")
print("\n".join(lm.history[0]["messages"][0]["content"].splitlines()[:6]))
