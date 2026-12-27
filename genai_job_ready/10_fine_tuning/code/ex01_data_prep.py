"""Check the data before training: duplicates, leakage, balance, format and the loss mask."""
import collections

import datasets
from trl import SFTConfig, SFTTrainer

import common as c

raw = datasets.load_dataset(c.DATA, revision=c.DATA_REV)
train_keys = [c.norm(t) for t in raw["train"]["text"]]
test_keys = {c.norm(t) for t in raw["test"]["text"]}
print("raw train rows:", len(train_keys))
print("duplicates inside train (ignoring case and spaces):", len(train_keys) - len(set(train_keys)))
print("train texts that also appear in test:", len(set(train_keys) & test_keys))
names = raw["train"].features["label"].names
ours = {c.norm(r["text"]) for r in raw["train"] if names[r["label"]] in c.INTENTS}
print("  of those, in our 10 intents:", len(ours & test_keys))

s = c.splits()
print({k: len(v) for k, v in s.items()})
print("train rows per class:", sorted(set(collections.Counter(l for _, l in s["train"]).values())))
for a, b in [("train", "val"), ("train", "test"), ("val", "test"), ("pool", "test")]:
    assert not {c.norm(t) for t, _ in s[a]} & {c.norm(t) for t, _ in s[b]}, (a, b)
print("no text is shared between train, val, pool and test")
for name in ["val", "test"]:
    print(f"{name} rows with a near-duplicate in train: {sum(c.near_duplicates(s[name], s['train']))}/{len(s[name])}")

# What the model really sees, and which tokens are scored.
trainer = SFTTrainer(model=c.base_model(), processing_class=c.tokenizer(), train_dataset=c.to_dataset(s["train"][:2]),
                     args=SFTConfig(output_dir=str(c.WORK / "tmp"), use_cpu=True, bf16=False,
                                    gradient_checkpointing=False, report_to=[]))
row = trainer.train_dataset[0]
batch = trainer.data_collator([row])
ids, labels = batch["input_ids"][0], batch["labels"][0]
tok = c.tokenizer()
print("\ntokens in the example:", len(ids), "| tokens that count in the loss:", int((labels != -100).sum()))
print("scored text:", repr(tok.decode([i for i, l in zip(ids.tolist(), labels.tolist()) if l != -100])))
print("end of the input:", repr(tok.decode(ids[-25:].tolist())))

lengths = [len(c.prompt_ids(c.prompt_messages(t))) for t, _ in s["train"]]
print("\nprompt tokens: min", min(lengths), "max", max(lengths))
