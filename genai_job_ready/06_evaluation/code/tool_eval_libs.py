"""Ragas, DeepEval, Braintrust and Opik on the same two answers, with no model and no account.

Only code-based metrics are used. Their LLM-judge metrics need a model key and are NOT RUN.
"""
import asyncio
import os

os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")
os.environ.setdefault("RAGAS_DO_NOT_TRACK", "true")
os.environ.setdefault("OPIK_ANALYTICS_ENABLE", "false")
os.environ.setdefault("OPIK_SENTRY_ENABLE", "false")

from braintrust import Eval
from deepeval.metrics import BaseMetric
from deepeval.test_case import LLMTestCase
from opik.evaluation.metrics import Contains
from ragas.metrics.collections import ExactMatch, NonLLMStringSimilarity

CASES = [  # question, answer from the system, expected fact
    ("How many days of leave?", "You get 24 days.", "24 days"),
    ("Notice period?", "It is 30 days.", "60 days"),
]


class HasFact(BaseMetric):
    """A custom DeepEval metric: your own code check inside its test runner."""

    def __init__(self):
        self.threshold = 1.0

    def measure(self, test_case):
        self.score = float(test_case.expected_output in test_case.actual_output)
        self.success = self.score >= self.threshold
        return self.score

    async def a_measure(self, test_case):
        return self.measure(test_case)

    def is_successful(self):
        return self.success

    @property
    def __name__(self):
        return "has_fact"


async def ragas_scores(answer, fact):
    exact = await ExactMatch().ascore(reference=fact, response=answer)
    close = await NonLLMStringSimilarity().ascore(reference=fact, response=answer)
    return exact.value, round(close.value, 2)


def has_fact(input, output, expected):          # a Braintrust scorer is a plain function
    return float(expected in output)


if __name__ == "__main__":
    for question, answer, fact in CASES:
        case = LLMTestCase(input=question, actual_output=answer, expected_output=fact)
        print(question, "| deepeval", HasFact().measure(case),
              "| ragas exact, similarity", asyncio.run(ragas_scores(answer, fact)),
              "| opik", Contains().score(output=answer, reference=fact).value)
    answers = {q: a for q, a, _ in CASES}
    result = Eval("policy-assistant",
                  data=[{"input": q, "expected": f} for q, _, f in CASES],
                  task=lambda q: answers[q], scores=[has_fact],
                  no_send_logs=True)             # local run: nothing is uploaded
    print("braintrust mean", result.summary.scores["has_fact"].score)
