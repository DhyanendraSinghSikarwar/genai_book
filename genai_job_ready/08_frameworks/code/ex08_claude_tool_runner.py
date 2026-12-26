"""Claude API tool runner (anthropic SDK): the SDK runs the loop, you write the tools.

    python ex08_claude_tool_runner.py            # against the local fake server
    python ex08_claude_tool_runner.py --real     # real Claude: needs a key, costs money

With the runner, an approval check goes INSIDE the tool. To stop, save the state and
resume tomorrow, write the loop yourself (ex01) instead.

thread=False: recent SDKs keep the conversation on Anthropic's side ("message threads")
and send only the new messages. Gateways and test servers may not support that. Threads
also interfere with server-side fallbacks, so this script turns them off.
"""
import sys

import anthropic
from anthropic import beta_tool

import fake_llm
import shop

APPROVE = True                                   # stands in for a person's click


@beta_tool
def get_order(order_id: str) -> str:
    """Look up one order by its id.

    Args:
        order_id: The order id, for example A-1001.
    """
    return shop.get_order(order_id)


@beta_tool
def refund_order(order_id: str, amount: float) -> str:
    """Refund money for an order. Call this only for damaged items.

    Args:
        order_id: The order id.
        amount: Money to refund.
    """
    print("asked: refund", order_id, amount, "| refunds now:", shop.refunds())
    return shop.refund_order(order_id, amount) if APPROVE else "A person refused this."


client = (anthropic.Anthropic() if "--real" in sys.argv
          else anthropic.Anthropic(base_url=fake_llm.ensure(), api_key="not-needed"))
shop.reset()
runner = client.beta.messages.tool_runner(
    model="claude-opus-5-6",
    max_tokens=16000,
    max_iterations=6,                             # a hard stop for the loop
    system=shop.SYSTEM,
    output_config={"effort": "medium"},           # no temperature on current models
    betas=["server-side-fallback-2026-07-01"],    # retry a refused request on another model
    fallbacks="default",
    thread=False,
    tools=[get_order, refund_order],
    messages=[{"role": "user", "content": shop.TASK}],
)
final = runner.until_done()
if final.stop_reason == "refusal":
    print("the model refused")
else:
    print("answer:", " ".join(b.text for b in final.content if b.type == "text"))
print("refunds:", shop.refunds())
