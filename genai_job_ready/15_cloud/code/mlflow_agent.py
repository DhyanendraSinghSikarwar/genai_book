"""The agent that MLflow packages ("models from code"). It has no LLM: it quotes a policy."""
import mlflow
from mlflow.pyfunc import ResponsesAgent
from mlflow.types.responses import ResponsesAgentRequest, ResponsesAgentResponse

from policies import DOCS, allowed_groups


@mlflow.trace(span_type="RETRIEVER")
def search(question, groups):
    words = set(question.lower().replace("?", "").split())
    hits = [d for d in DOCS if d["current"] and set(d["groups"]) & set(allowed_groups(groups))]
    best = max(hits, key=lambda d: len(words & set(d["text"].lower().split())))
    return {"id": best["id"], "text": best["text"]}


class PolicyAgent(ResponsesAgent):
    def predict(self, request: ResponsesAgentRequest) -> ResponsesAgentResponse:
        question = request.input[-1].content
        # custom_inputs is set by YOUR server after login. A public caller must not set it.
        groups = (request.custom_inputs or {}).get("groups", [])
        doc = search(question, groups)
        return ResponsesAgentResponse(output=[self.create_text_output_item(
            text=f"{doc['text']} [{doc['id']}]", id="msg_1")])


mlflow.models.set_model(PolicyAgent())
