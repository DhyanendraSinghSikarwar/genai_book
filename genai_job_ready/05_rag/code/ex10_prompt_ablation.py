"""Which part of the prompt changes the score? Change one thing at a time."""
from corpus import GOLDEN
from ex02_retrieval import search
from ex03_generate_query import answer
from ex09_evaluate import UNANSWERABLE, correct, refused

if __name__ == "__main__":
    from models import llm
    for style in ["xml", "brackets"]:
        for examples in [False, True]:
            right = [correct(answer(q, search(q), llm, style, examples), exp) for q, _, exp in GOLDEN]
            no = [refused(answer(q, search(q), llm, style, examples)) for q in UNANSWERABLE]
            print(f"{style:8} examples={examples!s:5} answer_match={sum(right)/len(right):.3f} "
                  f"abstain={sum(no)/len(no):.2f}")
