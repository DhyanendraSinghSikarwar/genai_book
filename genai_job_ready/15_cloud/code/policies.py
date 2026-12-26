"""A small made-up policy corpus for "Acme India" (fictional), cut down from chapter 5.

Every example in this folder uses it. "groups" says who may read a document.
"""

DOCS = [
    {"id": "leave-2025", "title": "Leave Policy 2025", "groups": ["all"], "current": False,
     "text": "Employees get 18 days of paid annual leave each calendar year."},
    {"id": "leave-2026", "title": "Leave Policy 2026", "groups": ["all"], "current": True,
     "text": "Employees get 24 days of paid annual leave each calendar year. "
             "A medical certificate is needed for sick leave longer than 2 days."},
    {"id": "travel", "title": "Travel Policy", "groups": ["all"], "current": True,
     "text": "Hotel cost is capped at INR 7000 per night in metro cities. "
             "Submit expense claims within 30 days of the trip."},
    {"id": "payroll", "title": "Payroll Bands", "groups": ["hr"], "current": True,
     "text": "Band L5 ranges from INR 38 lakh to INR 52 lakh per year."},
]


def allowed_groups(groups):
    """Every user also belongs to "all". Groups must come from the login system."""
    return sorted(set(groups) | {"all"})
