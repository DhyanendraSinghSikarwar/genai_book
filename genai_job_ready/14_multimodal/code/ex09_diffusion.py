"""Diffusion from scratch on 2-D points: training, step count and guidance.

    python -B ex09_diffusion.py          # about a minute on CPU
Three clusters stand in for three "prompts". The same ideas drive image models:
add noise, learn to predict it, then remove it step by step.
"""
import time

import torch
from torch import nn

from common import set_threads

T = 100
CENTRES = torch.tensor([[2.0, 0.0], [-1.0, 1.7], [-1.0, -1.7]])
NONE = 3                                            # the "no prompt" class

beta = torch.linspace(1e-4, 0.08, T)
alpha_bar = torch.cumprod(1 - beta, dim=0)          # how much signal is left at step t


def data(n):
    y = torch.randint(0, 3, (n,))
    return CENTRES[y] + 0.35 * torch.randn(n, 2), y


class Denoiser(nn.Module):
    def __init__(self):
        super().__init__()
        self.label = nn.Embedding(4, 16)
        self.net = nn.Sequential(nn.Linear(2 + 1 + 16, 128), nn.SiLU(), nn.Linear(128, 128), nn.SiLU(),
                                 nn.Linear(128, 2))

    def forward(self, x, t, y):
        return self.net(torch.cat([x, t[:, None] / T, self.label(y)], dim=1))


def train(steps=4000):
    model = Denoiser()
    optimiser = torch.optim.Adam(model.parameters(), lr=3e-3)
    for _ in range(steps):
        x0, y = data(256)
        y = torch.where(torch.rand(256) < 0.15, NONE, y)          # drop the label sometimes
        t, noise = torch.randint(0, T, (256,)), torch.randn(256, 2)
        a = alpha_bar[t][:, None]
        xt = a.sqrt() * x0 + (1 - a).sqrt() * noise               # add noise in one jump
        loss = ((model(xt, t, y) - noise) ** 2).mean()            # predict that noise
        optimiser.zero_grad()
        loss.backward()
        optimiser.step()
    return model, loss.item()


@torch.no_grad()
def sample(model, label, n=2000, steps=20, guidance=1.0, seed=0):
    """DDIM sampling with classifier-free guidance."""
    x = torch.randn(n, 2, generator=torch.Generator().manual_seed(seed))
    y, empty = torch.full((n,), label), torch.full((n,), NONE)
    times = torch.linspace(T - 1, 0, steps).round().long()
    for i, t in enumerate(times):
        tt = torch.full((n,), int(t))
        plain, told = model(x, tt, empty), model(x, tt, y)
        noise = plain + guidance * (told - plain)                 # push towards the prompt
        a = alpha_bar[t]
        x0 = (x - (1 - a).sqrt() * noise) / a.sqrt()
        a_next = alpha_bar[times[i + 1]] if i + 1 < steps else torch.tensor(1.0)
        x = a_next.sqrt() * x0 + (1 - a_next).sqrt() * noise
    return x


def score(x, label):
    right = (torch.cdist(x, CENTRES).argmin(1) == label).float().mean().item()
    return right, x.std(0).mean().item()


if __name__ == "__main__":
    set_threads()
    torch.manual_seed(0)
    start = time.perf_counter()
    model, loss = train()
    print(f"trained in {time.perf_counter() - start:.0f} s, last loss {loss:.3f}")
    print("true spread inside one cluster: 0.35")
    print("\nsteps (guidance 1)   in the right cluster   spread   seconds")
    for steps in (2, 5, 20, 100):
        start = time.perf_counter()
        right, spread = score(sample(model, 0, steps=steps), 0)
        print(f"{steps:5}                {right:18.1%} {spread:8.2f} {time.perf_counter() - start:9.3f}")
    print("\nguidance (20 steps)  in the right cluster   spread")
    for g in (0.0, 1.0, 3.0, 8.0):
        right, spread = score(sample(model, 0, guidance=g), 0)
        print(f"{g:5}                {right:18.1%} {spread:8.2f}")
