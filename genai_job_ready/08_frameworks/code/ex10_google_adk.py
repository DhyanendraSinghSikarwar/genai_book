"""Google Agent Development Kit (ADK): agent, runner, session service, tool confirmation.

    python ex10_google_adk.py

ADK is built for Gemini. Here it reaches our OpenAI-style server through LiteLLM.
With a key, use model="<a gemini model id>" instead of LiteLlm(...).
"""
import asyncio
import os
import warnings

os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"    # no download at start-up
warnings.filterwarnings("ignore")                      # ADK marks some features experimental

from google.adk.agents import LlmAgent                 # noqa: E402
from google.adk.models.lite_llm import LiteLlm         # noqa: E402
from google.adk.runners import Runner                  # noqa: E402
from google.adk.sessions.sqlite_session_service import SqliteSessionService  # noqa: E402
from google.adk.tools import FunctionTool              # noqa: E402
from google.genai import types                         # noqa: E402

import fake_llm                                        # noqa: E402
import shop                                            # noqa: E402

CONFIRM = "adk_request_confirmation"


def make_runner(db):
    agent = LlmAgent(
        name="support",
        model=LiteLlm(model="openai/" + fake_llm.MODEL_NAME, api_base=fake_llm.openai_url(),
                      api_key="x"),
        instruction=shop.SYSTEM,
        tools=[shop.get_order, FunctionTool(shop.refund_order, require_confirmation=True)])
    return Runner(app_name="shop", agent=agent, session_service=SqliteSessionService(str(db)))


async def send(runner, part):
    """Send one message; print the events; return a confirmation request if there is one."""
    pending = None
    message = types.Content(role="user", parts=[part])
    async for event in runner.run_async(user_id="u1", session_id="s1", new_message=message):
        for p in (event.content.parts if event.content else []):
            if p.function_call and p.function_call.name == CONFIRM:
                pending = p.function_call
            elif p.function_call:
                print("tool call:", p.function_call.name, p.function_call.args)
            elif p.text:
                print("text:", p.text)
    return pending


async def main():
    shop.reset()
    db = shop.WORKDIR / "adk.db"
    db.unlink(missing_ok=True)
    runner = make_runner(db)
    await runner.session_service.create_session(app_name="shop", user_id="u1", session_id="s1")
    ask = await send(runner, types.Part(text=shop.TASK))
    print("paused:", ask.args["originalFunctionCall"]["args"], "| refunds now:", shop.refunds())

    runner = make_runner(db)                  # a new runner: the session comes from SQLite
    answer = types.FunctionResponse(id=ask.id, name=CONFIRM, response={"confirmed": True})
    await send(runner, types.Part(function_response=answer))
    print("refunds:", shop.refunds())


asyncio.run(main())
