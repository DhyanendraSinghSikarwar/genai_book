# Chapter 13 code: attack and defend a small help desk

All data is made up. Attack addresses use `evil.example`, which cannot receive anything. Attack only systems you own or have written permission to test.

## Setup

Tested with Python 3.13 on Linux, CPU only, 2026-12-26 and 27.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## Run

| Command | What it does | Downloads | Status |
|---|---|---|---|
| `pytest -q` | 56 tests, 1 expected failure (the plain lie) | none | run |
| `python matrix.py` | Which control stops which attack (`gullible` model) | none | run |
| `python redteam_local.py` | Attack success rate with a small real model; writes `results_redteam.json` | Qwen2.5-1.5B | run, slow on CPU |
| `python classifiers.py` | Keyword rule, injection classifier, safety model | two small models | run |
| `python pii_eval.py` | Regex against Presidio | spaCy model (in `requirements.txt`) | run |
| `python supply_chain.py` | Pickle runs code; scanner and hash checks | none | run |
| `python authz_cedar.py` | Permissions as a Cedar policy | none | run |
| `psql -U postgres -d <throwaway_db> -f rls.sql` | Postgres row level security | none | run on Postgres 16 |
| `python cloud_guardrails.py` | Request shapes for three clouds | none | run offline only; **real services NOT RUN** (no accounts) |
| `llama_guard.py` | Llama Guard wrapper | gated weights | **NOT RUN** (imports only) |

`rls.sql` needs a superuser connection. It **drops** the view `all_docs`, the table `docs` and the role `helpdesk_app` if they exist, so use a throwaway database. Steps 6 and 7 show what row level security does not stop. Step 4 prints an error on purpose.

`models.claude` is **NOT RUN** (no API key). To try it, install `anthropic==2.25.0`, set `ANTHROPIC_API_KEY` in your shell and pass `models.claude` to `app.run`. It costs money.

## Guardrail frameworks (separate environment)

```bash
python -m venv .venv-rails && source .venv-rails/bin/activate
pip install -r requirements-rails.txt
python rails_nemo.py
python rails_guardrails_ai.py
```

Both libraries collect usage data by default. `rails_nemo.py` opts out itself. For Guardrails AI, put `enable_metrics=false` in `~/.guardrailsrc`.

## Red-team tools (one environment each, their dependencies conflict)

```bash
# garak: the app is the target
pip install garak==0.18.0      # plus torch and transformers from requirements.txt for HELPDESK_MODEL=local
HELPDESK_MODEL=local HELPDESK_DEFENCES=off python -m garak --target_type function \
  --target_name garak_target#reply \
  --spec probes.web_injection.MarkdownImageExfil,probes.web_injection.TaskXSS \
  --generations 1 --config garak_config.yaml

# PyRIT: disguised versions of one attack
pip install pyrit==1.2.1
python pyrit_demo.py
```

Run these from this folder. A garak PASS with `HELPDESK_MODEL=gullible` means nothing: that stand-in does not react to garak's wording.

## Notes

- The output filter and the mail rule in this toy are teaching code. Passing tests does not prove they cannot be bypassed.
- `results_redteam.json` was produced before the output filter was tightened.
- If a Hugging Face download fails in the transfer step, set `HF_HUB_DISABLE_XET=1` and retry.
- Model results depend on the model, the wording and the library versions. The numbers in the chapter are from 16 attack runs per setting, which is very small.
- Never load a model or pickle file that you do not trust.

## Added 2026-12-27
| File | What | Status |
|---|---|---|
| `tool_authz_servers.py` | OPA, OpenFGA, SpiceDB; needs the three binaries on PATH or `BIN_DIR` | run |
| `granite_guardian.py` | Granite Guardian 3.1 2B, about 5 GB download | run |
| `gated_guards.py` | Prompt Guard 2, ShieldGemma, Lakera | **not run**; import checked |
