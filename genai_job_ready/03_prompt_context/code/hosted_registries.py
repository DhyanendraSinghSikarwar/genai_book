"""The same release pattern in hosted tools. NOT RUN here (no accounts or keys); method names checked.

Langfuse: LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY, LANGFUSE_BASE_URL.  LangSmith: LANGSMITH_API_KEY.
"""


def langfuse_release_and_fetch(message):
    from langfuse import Langfuse
    client = Langfuse()
    client.create_prompt(name="intent_router", prompt="Classify: {{message}}", labels=["production"], type="text")
    prompt = client.get_prompt("intent_router", label="production", fallback="Classify: {{message}}")
    return prompt.compile(message=message)


def langsmith_push_and_pull():
    from langchain_core.prompts import ChatPromptTemplate
    from langsmith import Client
    client = Client()
    client.push_prompt("intent-router", object=ChatPromptTemplate.from_messages(
        [("system", "You route support messages."), ("human", "{message}")]))
    return client.pull_prompt("intent-router")


def promptlayer_fetch_and_run(message):
    """PromptLayer (needs PROMPTLAYER_API_KEY and a model key). Names checked in promptlayer 1.5.17."""
    from promptlayer import PromptLayer
    client = PromptLayer()
    template = client.templates.get("intent-router", {"label": "prod"})        # fetch only
    reply = client.run(prompt_name="intent-router", prompt_release_label="prod",
                       input_variables={"message": message})                   # fetch, call, log
    return template, reply
