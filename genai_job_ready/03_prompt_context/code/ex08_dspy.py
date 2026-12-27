"""DSPy: declare the task, then let an optimiser choose the examples. Runs on the small local model."""
import dspy
from dspy import lm15

from common import chat, count_tokens, intents, parse_label, splits

LABELS = intents()


class LocalEngine:
    """DSPy 3.5 calls any object with complete(Request) -> Response."""

    def complete(self, request):
        messages = [{"role": m.role, "content": m.text} for m in request.messages]
        if request.system:
            system = request.system if isinstance(request.system, str) else "".join(p.text for p in request.system)
            messages.insert(0, {"role": "system", "content": system})
        text = chat(messages, max_new_tokens=request.config.max_tokens or 40)
        sent, got = sum(count_tokens(m["content"]) for m in messages), count_tokens(text)
        return lm15.Response(id=None, model=request.model, message=lm15.Message.assistant(text), finish_reason="stop",
                             usage=lm15.Usage(input_tokens=sent, output_tokens=got, total_tokens=sent + got))


class Route(dspy.Signature):
    """Choose the one intent that matches the customer's message."""

    message: str = dspy.InputField()
    intent: str = dspy.OutputField(desc="one of: " + ", ".join(LABELS))


def metric(example, prediction, trace=None):
    return parse_label(prediction.intent or "", LABELS) == example.intent


def examples(rows):
    return [dspy.Example(message=r["instruction"], intent=r["intent"]).with_inputs("message") for r in rows]


if __name__ == "__main__":
    import random

    dspy.configure(lm=dspy.BaseLM("local/qwen", engine=LocalEngine(), cache=False, max_tokens=40),
                   adapter=dspy.ChatAdapter(use_json_adapter_fallback=False))
    pool, dev, test = splits()
    train = examples(random.Random(1).sample(pool, 120))
    devset = examples(dev)
    program = dspy.Predict(Route)
    evaluate = dspy.Evaluate(devset=devset, metric=metric, num_threads=1, display_progress=False,
                             max_errors=len(devset))
    print("zero-shot dev:", evaluate(program).score)
    optimiser = dspy.BootstrapFewShot(metric=metric, max_bootstrapped_demos=4, max_labeled_demos=4)
    compiled = optimiser.compile(dspy.Predict(Route), trainset=train)
    print("demos chosen:", [d["intent"] for d in compiled.demos])
    print("BootstrapFewShot dev:", evaluate(compiled).score)
    held_out = dspy.Evaluate(devset=examples(test), metric=metric, num_threads=1, display_progress=False,
                             max_errors=len(test))
    print("test zero-shot:", held_out(program).score, "| test compiled:", held_out(compiled).score)
