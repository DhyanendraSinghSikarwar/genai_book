"""Strands Agents (AWS open-source SDK): a hook that interrupts before a tool, and a
session saved to files so another process can resume.

    python ex17_strands.py       # own virtual environment (requirements-strands.txt)

By default Strands calls Amazon Bedrock. Here it gets an OpenAI-style model that points
at our local server. On AWS: BedrockModel(model_id="<id from your Bedrock console>").
"""
import shutil

from strands import Agent, tool
from strands.hooks import BeforeToolCallEvent, HookProvider
from strands.models.openai import OpenAIModel
from strands.session import SnapshotSessionManager
from strands.storage import LocalFileStorage

import fake_llm
import shop


class Approval(HookProvider):
    def register_hooks(self, registry, **kwargs):
        registry.add_callback(BeforeToolCallEvent, self.check)

    def check(self, event: BeforeToolCallEvent):
        if event.tool_use["name"] != "refund_order":
            return
        answer = event.interrupt("approve-refund", reason=event.tool_use["input"])
        if answer != "approve":
            event.cancel_tool = "A person refused this."


def make_agent(folder):
    model = OpenAIModel(client_args={"base_url": fake_llm.openai_url(), "api_key": "x"},
                        model_id=fake_llm.MODEL_NAME)
    return Agent(model=model, system_prompt=shop.SYSTEM, callback_handler=None,
                 tools=[tool(shop.get_order), tool(shop.refund_order)], hooks=[Approval()],
                 session_manager=SnapshotSessionManager(session_id="t1",
                                                        storage=LocalFileStorage(str(folder))))


def main():
    shop.reset()
    folder = shop.WORKDIR / "strands"
    shutil.rmtree(folder, ignore_errors=True)
    result = make_agent(folder)(shop.TASK)
    ask = result.interrupts[0]
    print("stop reason:", result.stop_reason)
    print("paused:", ask.name, ask.reason, "| refunds now:", shop.refunds())

    agent = make_agent(folder)                    # a new object: state comes from the files
    result = agent([{"interruptResponse": {"interruptId": ask.id, "response": "approve"}}])
    print("answer:", str(result).strip())
    print("refunds:", shop.refunds())


if __name__ == "__main__":
    main()
