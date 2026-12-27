# Code for chapter 6

```bash
pip install -r requirements.txt
pytest -q
python run_suite.py current.json
python ex07_regression.py baseline.json current.json
```

- `ex01` to `ex07`, `run_suite.py` and the 11 tests ran on 2026-12-26. `eval.yml` was parsed as YAML but **not run**.
- `baseline.json` is the accepted run. Replace it only after review.
- `shared.py` imports the chapter 5 code.
- `ex06` samples with a fixed seed; other hardware or versions may give different counts.

## Evaluation libraries (added 2026-12-27)
`tool_eval_libs.py` (own environment, `requirements-tools.txt`): Ragas, DeepEval, Braintrust, Opik with code metrics only. Run.
