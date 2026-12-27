"""Four drift checks on synthetic traffic: PSI, KS, a proportion test and a domain classifier."""
import random

import numpy as np
from scipy.stats import fisher_exact, ks_2samp
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_score

HR = ["how many leave days do i get", "is sick leave paid", "can unused leave carry over",
      "when do i need a medical certificate", "how many days can i work from home",
      "who approves remote work", "when must travel claims be filed", "what is the hotel limit"]
NEW = ["how do i claim health insurance for my parents", "what is the maternity benefit",
       "is there a gym reimbursement", "how do i add a dependent to insurance",
       "does the insurance cover dental treatment", "what is the notice period after resignation"]
PREFIX = ["", "hi, ", "please tell me ", "quick question: ", "for my team, "]


def sample(n, share_new, seed):
    rng = random.Random(seed)
    return [rng.choice(PREFIX) + rng.choice(NEW if rng.random() < share_new else HR) for _ in range(n)]


def psi(expected, actual, bins=10):
    """Population Stability Index on a number. Bins come from the reference data."""
    edges = np.unique(np.quantile(expected, np.linspace(0, 1, bins + 1)))
    edges[0], edges[-1] = -np.inf, np.inf
    e = np.histogram(expected, edges)[0] / len(expected)
    a = np.histogram(actual, edges)[0] / len(actual)
    e, a = np.clip(e, 1e-4, None), np.clip(a, 1e-4, None)
    return float(np.sum((a - e) * np.log(a / e)))


def domain_auc(reference, current):
    """Can a model tell old questions from new ones? 0.5 means no, 1.0 means easily."""
    # Deduplicate, or a repeated question lands in both train and test folds.
    texts_r, texts_c = sorted(set(reference)), sorted(set(current))
    X = TfidfVectorizer().fit_transform(texts_r + texts_c)
    y = [0] * len(texts_r) + [1] * len(texts_c)
    model = LogisticRegression(max_iter=1000, class_weight="balanced")
    return float(cross_val_score(model, X, y, cv=5, scoring="roc_auc").mean())


def report(reference, current, refused_ref, refused_cur):
    len_r = [len(t.split()) for t in reference]
    len_c = [len(t.split()) for t in current]
    table = [[sum(refused_cur), len(refused_cur) - sum(refused_cur)],
             [sum(refused_ref), len(refused_ref) - sum(refused_ref)]]
    return {"psi_length": round(psi(len_r, len_c), 3),
            "ks_p_length": float(f"{ks_2samp(len_r, len_c).pvalue:.3g}"),
            "refusal_ref": sum(refused_ref) / len(refused_ref),
            "refusal_cur": sum(refused_cur) / len(refused_cur),
            "refusal_p": float(f"{fisher_exact(table).pvalue:.3g}"),
            "unseen_share": round(sum(t not in set(reference) for t in current) / len(current), 3),
            "domain_auc": round(domain_auc(reference, current), 3)}


def refusals(questions):
    from app import llm, pipeline
    from app.corpus import DOCS
    out = []
    for q in questions:
        context = [(d, DOCS[d]) for d, _ in pipeline.INDEX.search(q, 2)]
        out.append(llm.fake("", q, context, {}).text == "I do not know.")
    return out


if __name__ == "__main__":
    ref = sample(500, 0.0, seed=1)
    for name, cur in (("same mix", sample(500, 0.0, seed=2)), ("40% new topic", sample(500, 0.4, seed=3))):
        print(name, report(ref, cur, refusals(ref), refusals(cur)))
