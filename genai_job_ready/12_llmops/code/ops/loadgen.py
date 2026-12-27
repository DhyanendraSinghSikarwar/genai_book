"""Send made-up traffic.  python -m ops.loadgen --n 300 --url http://127.0.0.1:8012 --feedback"""
import argparse
import random

import httpx

QUESTIONS = ["How many days of paid annual leave do full-time employees get?",
             "How many sick leave days per year?", "Which class for flights under 6 hours?",
             "When must travel claims be filed?", "How often are passwords rotated?",
             "How many days can I work from home per week?", "What is the parking policy?",
             "Can I paste company data into public AI tools? Mail me at asha@example.com"]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://127.0.0.1:8012")
    p.add_argument("--n", type=int, default=200)
    p.add_argument("--users", type=int, default=100)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--feedback", action="store_true", help="thumbs down on some refusals")
    o = p.parse_args()
    rng, codes = random.Random(o.seed), {}
    with httpx.Client(base_url=o.url, timeout=120) as http:
        for _ in range(o.n):
            r = http.post("/ask", json={"question": rng.choice(QUESTIONS),
                                        "tenant": rng.choice(["hr", "sales", "engineering"])},
                          headers={"X-User-Id": f"user{rng.randrange(o.users)}"})
            codes[r.status_code] = codes.get(r.status_code, 0) + 1
            if o.feedback and r.status_code == 200 and r.json()["outcome"] == "refused" and rng.random() < 0.3:
                http.post("/feedback", json={"request_id": r.json()["request_id"], "rating": -1,
                                             "reason": "I expected an answer, call 98765 43210"})
    print("status codes:", codes)


if __name__ == "__main__":
    main()
