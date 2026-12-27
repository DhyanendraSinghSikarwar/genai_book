"""Prompt caching with OpenAI and Gemini, and a TextGrad step. NOT RUN here (no API keys).

Parameter names were checked against openai 3.76.1 and google-genai 3.12.0. TextGrad is not installed here:
that function follows the library's README. Set the model names to current ones from each provider's page.
"""
import os


def openai_cached_answer(long_policy, question):
    """OpenAI caches a long identical prefix automatically. The key helps route similar requests together."""
    from openai import OpenAI
    response = OpenAI().responses.create(
        model=os.environ["OPENAI_MODEL"], instructions=long_policy, input=question,
        prompt_cache_key="support-policy-v1")
    print("input", response.usage.input_tokens, "cached", response.usage.input_tokens_details.cached_tokens)
    return response.output_text


def gemini_cached_answer(long_policy, question):
    """Gemini explicit caching: create the cache once, then refer to it by name. It has a storage time (ttl)."""
    from google import genai
    from google.genai import types
    client, model = genai.Client(), os.environ["GEMINI_MODEL"]
    cache = client.caches.create(model=model, config=types.CreateCachedContentConfig(
        system_instruction=long_policy, ttl="3600s"))
    response = client.models.generate_content(
        model=model, contents=question, config=types.GenerateContentConfig(cached_content=cache.name))
    print("cached", response.usage_metadata.cached_content_token_count)
    return response.text


def textgrad_step(question, expected):
    """TextGrad: one model criticises an answer in words, and that text is used to rewrite the system prompt."""
    import textgrad as tg
    tg.set_backward_engine(os.environ["TEXTGRAD_ENGINE"])
    system = tg.Variable("You are a concise assistant.", requires_grad=True, role_description="system prompt")
    model = tg.BlackboxLLM(os.environ["TEXTGRAD_ENGINE"], system_prompt=system)
    answer = model(tg.Variable(question, requires_grad=False, role_description="question"))
    loss = tg.TextLoss(f"The correct answer is {expected}. Criticise the given answer.")(answer)
    loss.backward()
    tg.TGD(parameters=[system]).step()
    return system.value
