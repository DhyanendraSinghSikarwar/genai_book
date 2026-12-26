"""The same request through hosted providers and a local server. NOT RUN: needs keys or a server.

Run one:  python ex10_providers.py claude|openai|gemini|local
"""
import os
import sys

PROMPT = "Name one risk of using a single large model for every request."


def claude():
    import anthropic
    client = anthropic.Anthropic()
    messages = [{"role": "user", "content": PROMPT}]
    print("input tokens:", client.messages.count_tokens(model="claude-sonnet-5-6", messages=messages))
    r = client.messages.create(model="claude-sonnet-5-6", max_tokens=16000, messages=messages,
                               output_config={"effort": "low"})
    print("".join(b.text for b in r.content if b.type == "text"))
    print(r.stop_reason, r.usage)


def openai():
    from openai import OpenAI
    r = OpenAI().responses.create(model="gpt-6.1-terra", input=PROMPT,
                                  reasoning={"effort": "low"}, max_output_tokens=2000)
    print(r.output_text)
    print(r.status, r.usage)


def gemini():
    from google import genai
    model = os.environ["GEMINI_MODEL"]                 # copy a current ID from Google's model page
    r = genai.Client().models.generate_content(model=model, contents=PROMPT)
    print(r.text)
    print(r.usage_metadata)


def local():
    """Any OpenAI-compatible server: Ollama, llama.cpp server, vLLM, LM Studio."""
    from openai import OpenAI
    client = OpenAI(base_url=os.getenv("LOCAL_URL", "http://localhost:11434/v1"), api_key="unused")
    r = client.chat.completions.create(
        model=os.getenv("LOCAL_MODEL", "qwen2.5:0.5b"), temperature=0.2,
        messages=[{"role": "user", "content": PROMPT}])
    print(r.choices[0].message.content)
    print(r.usage)


if __name__ == "__main__":
    {"claude": claude, "openai": openai, "gemini": gemini, "local": local}[sys.argv[1]]()
