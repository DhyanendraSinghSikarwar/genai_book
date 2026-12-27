"""Spend by release and tenant, cost per successful task, and a budget check."""
import calendar
import datetime
import sys

from app import ledger

BY = """SELECT {col} AS name, COUNT(*) AS requests, SUM(input_tokens) AS input, SUM(output_tokens) AS output,
 SUM(cost_usd) AS usd, SUM(outcome='answered' AND route!='shadow') AS answered FROM requests GROUP BY {col}"""


def burn(spent, budget, day_of_month, days=30):
    """Forecast month end from the run rate so far."""
    forecast = spent / day_of_month * days
    return forecast, forecast > budget


def main(budget=None):
    for col in ("release", "tenant"):
        print(f"by {col}: requests, in tokens, out tokens, USD, USD per cited answer")
        for r in ledger.rows(BY.format(col=col)):
            per = f"{r['usd'] / r['answered']:.6f}" if r["answered"] else "n/a"
            print(f"  {r['name']:<10} {r['requests']:>5} {r['input']:>8} {r['output']:>7} {r['usd']:.5f} {per}")
    if budget:  # a monthly budget: forecast from this month's spend only
        today = datetime.date.today()
        start = datetime.datetime(today.year, today.month, 1).timestamp()
        spent = ledger.rows("SELECT COALESCE(SUM(cost_usd),0) AS usd FROM requests WHERE ts>=?", (start,))[0]["usd"]
        forecast, over = burn(spent, budget, today.day, calendar.monthrange(today.year, today.month)[1])
        print(f"spent this month {spent:.5f}; month-end forecast {forecast:.4f}; budget {budget}; over={over}")


if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else None)
