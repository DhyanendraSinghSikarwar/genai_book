"""Point-in-time join: the core idea of a feature store. Each row sees only what was known then."""
import pandas as pd

tickets = pd.DataFrame({          # running total per customer, stamped when it became known
    "known_at": pd.to_datetime(["2026-01-01", "2026-03-01", "2026-05-01"]),
    "customer": ["c1", "c1", "c1"], "open_tickets": [0, 2, 7]})
labels = pd.DataFrame({           # what we want to predict, and when the decision was made
    "decided_at": pd.to_datetime(["2026-02-01", "2026-04-01"]),
    "customer": ["c1", "c1"], "churned": [0, 1]})

right = pd.merge_asof(labels, tickets, left_on="decided_at", right_on="known_at",
                      by="customer", direction="backward")
wrong = labels.assign(open_tickets=tickets.open_tickets.iloc[-1])   # latest value: leakage
print("point in time:", right.open_tickets.tolist())
print("latest value :", wrong.open_tickets.tolist())
