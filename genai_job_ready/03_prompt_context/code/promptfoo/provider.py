"""promptfoo calls call_api once per test and prompt. It runs our local model."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import chat, intents  # noqa: E402


def call_api(prompt, options, context):
    system = prompt.replace("INTENT_LIST", ", ".join(intents()))
    message = context["vars"]["message"]
    reply = chat([{"role": "system", "content": system}, {"role": "user", "content": f"<message>{message}</message>"}], 12)
    return {"output": reply}
