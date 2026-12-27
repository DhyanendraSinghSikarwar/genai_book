# Project P10: fine-tune a small model and prove the gain

Build it yourself. No full solution unless you ask.

## Business problem
A support team routes customer messages by hand. A hosted large model can do it, but the team wants something cheaper that runs in their own systems. Your job is to decide, with numbers, **whether a fine-tuned small model is worth it**. "No, use the simpler method" is a passing answer if you prove it.

## Data
A public classification set with a clear licence. Suggested: `PolyAI/banking77` (CC-BY-4.0) with 20 or more intents, or all 77. Do not reuse only the ten intents of the chapter. Record the licence and revision.

## Architecture
Data script (dedupe, leakage check, frozen splits), then baselines, then training config files, then one evaluation script used by **every** model, then a model card and a small serving endpoint.

## Milestones
| # | Deliverable |
|---|---|
| 1 | Frozen train, validation and test splits with a data report |
| 2 | Baselines: word-count classifier, zero-shot and few-shot prompt |
| 3 | A 10-row overfit run that reaches near-zero loss |
| 4 | LoRA run, hyperparameters chosen on validation only |
| 5 | QLoRA run (or LoRA with a smaller rank if you have no 4-bit support) |
| 6 | Comparison with intervals and paired differences, per-class errors |
| 7 | Forgetting and safety check before and after |
| 8 | Serve the adapter and confirm the server's answers match your evaluation |
| 9 | One-page decision: ship, do not ship, or try something else |

Optional GPU path: repeat milestone 4 on a model of 1 to 8 billion parameters with TRL, Unsloth or Axolotl, or with a hosted service. Note the price **before** you start.

## Acceptance tests
- A script fails if any test text (normalised) appears in training or validation.
- The data report counts near-duplicates across splits (for example 80% of words shared), and the results table also shows scores without those test rows.
- One command rebuilds the splits and gives the same file hashes.
- All models are scored by the same code on the same test rows.
- The test set is used once per final model; the log shows it.
- The report states model and data revisions, seed, settings, time and memory.
- The served model and the offline script give the same labels on 50 rows.
- Adapters and data are not committed to git.

## Metrics to report
Accuracy and macro F1 with a 95% interval, paired difference against the best baseline, invalid-output rate, general-question score before and after, training time, peak memory, latency per message, estimated monthly cost.

## Hints
- Beat the word-count classifier before you celebrate.
- Print one tokenised row and read it, including which positions are scored.
- Change one thing per run and write it down.
- If two learning rates tie at the edge of your search, search further.
- Read at least 30 wrong predictions; some labels may be wrong or overlapping.

## Stretch goals
- Distil your best model into a smaller student.
- Add DPO to make the output format stricter, and measure what else changes.
- Add a "none of these" class with out-of-scope messages.
- Serve two adapters on one base with vLLM.
- Run the same job on Amazon Bedrock or SageMaker AI and compare effort and cost.

## Mock interview questions
1. Why did you fine-tune instead of improving the prompt?
2. How do you know the gain is not luck?
3. How did you prevent leakage?
4. Why that rank and learning rate?
5. What got worse after fine-tuning?
6. How would you retrain when a new intent appears?
7. What would you do with no GPU budget?

## Resume bullet template (fill with your own measured numbers)
- "Fine-tuned ______ (LoRA, rank ___) to classify ___ intents, reaching ___% accuracy on ___ held-out messages against ___% for the best baseline; training took ___ on ______."
- "Built a leakage-checked data and evaluation pipeline that compares ___ approaches with confidence intervals and blocks release on regression."
