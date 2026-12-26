"""Small made-up HR/IT policy corpus for "Acme India" (fictional). Used by every example."""

# Each document: id, title, version date, groups allowed to read it, text.
DOCS = [
    {"id": "leave-2025", "title": "Leave Policy 2025", "date": "2025-01-01", "groups": {"all"}, "current": False,
     "text": "Annual leave. Employees get 18 days of paid annual leave each calendar year. "
             "Unused annual leave of up to 5 days carries forward to the next year."},
    {"id": "leave-2026", "title": "Leave Policy 2026", "date": "2026-01-01", "groups": {"all"}, "current": True,
     "text": "Annual leave. Employees get 24 days of paid annual leave each calendar year. "
             "Unused annual leave of up to 10 days carries forward to the next year. "
             "Sick leave. Employees get 12 days of paid sick leave. "
             "A medical certificate is needed for sick leave longer than 2 days."},
    {"id": "travel", "title": "Travel Policy", "date": "2026-03-15", "groups": {"all"}, "current": True,
     "text": "Domestic travel. Economy class is required for flights shorter than 6 hours. "
             "Hotel cost is capped at INR 7000 per night in metro cities and INR 4500 elsewhere. "
             "Claims. Submit expense claims within 30 days of the trip with original bills."},
    {"id": "security", "title": "IT Security Policy", "date": "2026-06-01", "groups": {"all"}, "current": True,
     "text": "Passwords. Passwords must have at least 14 characters. "
             "Lost devices. Report a lost laptop to the security desk within 1 hour. "
             "Error code SEC-4012 means the VPN certificate has expired."},
    {"id": "payroll", "title": "Payroll Bands", "date": "2026-04-01", "groups": {"hr"}, "current": True,
     "text": "Salary bands. Band L5 ranges from INR 38 lakh to INR 52 lakh per year. "
             "Annual increments are reviewed in April."},
]

# Golden set: question, ids of documents that answer it, short expected answer.
GOLDEN = [
    ("How many days of annual leave do I get?", {"leave-2026"}, "24"),
    ("When do I need a doctor's note for being ill?", {"leave-2026"}, "2 days"),
    ("What is the hotel limit in Mumbai?", {"travel"}, "7000"),
    ("My laptop was stolen. What should I do?", {"security"}, "security desk"),
    ("What does SEC-4012 mean?", {"security"}, "certificate"),
    ("By when must I claim travel expenses?", {"travel"}, "30 days"),
]


def visible(docs, groups, current_only=True):
    """Permission and freshness filter. Always apply it BEFORE ranking."""
    allowed = set(groups) | {"all"}
    return [d for d in docs if d["groups"] & allowed and (d["current"] or not current_only)]
