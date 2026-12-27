# Code for chapter 16

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python report.py            # print every calculation
python report.py d07        # one design
python report.py --write    # refresh the tables in ../chapter.md after a change
python -m pytest -q
python check_design.py ../my_design.md   # structure check for project P16
```

Ran on 2026-12-27 on CPU, Python standard library plus pytest. No model or network call.

| File | What it is |
|---|---|
| `estimator.py` | Prices, rate limits, formulas and the `Sheet` class |
| `designs.py` | Assumptions and steps for the framework and 12 designs |
| `report.py` | Prints them, or writes them into the chapter |
| `check_design.py` | Required sections in your design document (structure only) |
| `test_estimator.py` | Formulas checked by hand or by a loop; chapter in step with code |

- All workload inputs are **examples**. Prices, limits and spend caps are list values read on 27 December 2026; change them at the top of `estimator.py`.
- **Search only:** the OCR price (4.4), Amazon Transcribe (4.6) and Amazon Polly (4.7).
- Not modelled: discounts, residency premiums, retries, compute, storage, network, staff (except where a row says so).
