"""Choose learning rate and rank on the VALIDATION set. One change at a time. Test set not touched."""
import sys

import common as c
from train_lora import train

s = c.splits()
rows = s["train"][:200]  # half the data and 2 epochs, to keep the sweep short


def run(lr, r):
    model, log = train(f"sweep_lr{lr:g}_r{r}", rows, lr=lr, r=r, epochs=2)
    acc = c.accuracy(c.forced_choice(model, s["val"]), s["val"])
    print(f"RESULT lr={lr:g} r={r} val_acc={acc:.2f} last_train_loss={log['train_loss'][-1]} "
          f"seconds={log['seconds']}", flush=True)
    return acc


if __name__ == "__main__":
    lrs = [2e-5, 2e-4, 1e-3, 5e-3, 1e-2]  # 2e-5 is the TRL 1.20 default
    by_lr = {lr: run(lr, 8) for lr in lrs}
    best = max(by_lr, key=by_lr.get)
    by_rank = {r: run(best, r) for r in [2, 32]}
    by_rank[8] = by_lr[best]
    c.save("sweep", {"lr": {str(k): v for k, v in by_lr.items()}, "best_lr": best,
                     "rank": {str(k): v for k, v in by_rank.items()}})
    print("BEST_LR", best, "| by rank:", by_rank, file=sys.stdout)
