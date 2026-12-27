"""LoRA from scratch: the whole method in one small class plus three helpers."""
import math

import torch
from torch import nn


class LoRALinear(nn.Module):
    """h = W x + (alpha / r) * B A x. W is frozen; only A and B learn."""

    def __init__(self, base: nn.Linear, r: int = 8, alpha: float = 16, dropout: float = 0.0):
        super().__init__()
        self.base = base
        self.base.requires_grad_(False)
        self.scaling = alpha / r
        self.dropout = nn.Dropout(dropout)
        self.A = nn.Parameter(torch.empty(r, base.in_features))
        self.B = nn.Parameter(torch.zeros(base.out_features, r))  # zero: starts as a no-op
        nn.init.kaiming_uniform_(self.A, a=math.sqrt(5))

    def forward(self, x):
        update = (self.dropout(x) @ self.A.T) @ self.B.T  # two thin products, never build B @ A
        return self.base(x) + self.scaling * update

    @torch.no_grad()
    def merge(self) -> nn.Linear:
        """Fold the update into W and return a plain Linear layer."""
        self.base.weight += self.scaling * (self.B @ self.A)
        return self.base


def add_lora(model, r=8, alpha=16, dropout=0.0, skip=("lm_head",)):
    """Freeze the model, then wrap every Linear layer except the output head."""
    model.requires_grad_(False)
    for name, module in list(model.named_modules()):
        if isinstance(module, nn.Linear) and name not in skip:
            parent_name, _, child = name.rpartition(".")
            setattr(model.get_submodule(parent_name), child, LoRALinear(module, r, alpha, dropout))
    return model


def merge_all(model):
    for name, module in list(model.named_modules()):
        if isinstance(module, LoRALinear):
            parent_name, _, child = name.rpartition(".")
            setattr(model.get_submodule(parent_name), child, module.merge())
    return model
