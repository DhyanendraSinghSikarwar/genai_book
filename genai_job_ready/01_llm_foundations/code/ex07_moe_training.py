"""A tiny mixture-of-experts layer, and the preference-tuning (DPO) loss by hand."""
import torch
import torch.nn as nn
import torch.nn.functional as F


class MoE(nn.Module):
    def __init__(self, width=32, experts=8, top_k=2):
        super().__init__()
        self.router = nn.Linear(width, experts, bias=False)
        self.experts = nn.ModuleList(
            nn.Sequential(nn.Linear(width, 4 * width), nn.GELU(), nn.Linear(4 * width, width))
            for _ in range(experts))
        self.top_k = top_k

    def forward(self, x):                              # x: (tokens, width)
        weights, chosen = self.router(x).topk(self.top_k, dim=-1)
        weights = weights.softmax(-1)
        out = torch.zeros_like(x)
        for i, expert in enumerate(self.experts):
            rows, slot = (chosen == i).nonzero(as_tuple=True)
            if len(rows):                              # an expert only sees its own tokens
                out[rows] += weights[rows, slot, None] * expert(x[rows])
        return out, torch.bincount(chosen.flatten(), minlength=len(self.experts))


def dpo_loss(chosen, rejected, ref_chosen, ref_rejected, beta=0.1):
    """Inputs are log-probabilities of whole answers under the new and the frozen model."""
    margin = (chosen - rejected) - (ref_chosen - ref_rejected)
    return -F.logsigmoid(beta * margin).mean()


if __name__ == "__main__":
    torch.manual_seed(0)
    moe = MoE()
    out, load = moe(torch.randn(1000, 32))
    total = sum(p.numel() for p in moe.parameters())
    one = sum(p.numel() for p in moe.experts[0].parameters())
    router = sum(p.numel() for p in moe.router.parameters())
    print(f"parameters: total {total}, used per token {router + 2 * one}")
    print("tokens sent to each expert:", load.tolist())

    t = torch.tensor
    base = dpo_loss(t([-10.0]), t([-10.0]), t([-10.0]), t([-10.0]))
    good = dpo_loss(t([-5.0]), t([-15.0]), t([-10.0]), t([-10.0]))
    bad = dpo_loss(t([-15.0]), t([-5.0]), t([-10.0]), t([-10.0]))
    print(f"DPO loss: unchanged {base:.3f}, prefers chosen {good:.3f}, prefers rejected {bad:.3f}")
