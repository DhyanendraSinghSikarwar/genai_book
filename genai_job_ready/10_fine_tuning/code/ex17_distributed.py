"""Data parallel (DDP) and sharded training (FSDP2), shown on CPU with 2 processes.

torchrun --nproc_per_node 2 ex17_distributed.py
"""
import torch
import torch.distributed as dist
from torch import nn
from torch.distributed.device_mesh import init_device_mesh
from torch.distributed.fsdp import fully_shard
from torch.nn.parallel import DistributedDataParallel as DDP


def build():
    torch.manual_seed(0)
    return nn.Sequential(nn.Linear(16, 256), nn.ReLU(), nn.Linear(256, 256), nn.ReLU(), nn.Linear(256, 4))


torch.set_num_threads(1)
dist.init_process_group("gloo")  # "gloo" for CPU; GPU clusters use "nccl"
rank, world = dist.get_rank(), dist.get_world_size()
torch.manual_seed(1)
x, y = torch.randn(8, 16), torch.randint(0, 4, (8,))
mine = slice(rank * 8 // world, (rank + 1) * 8 // world)  # each process takes its share of the batch


def say(message):
    if rank == 0:
        print(message, flush=True)


# The reference: one process, the whole batch.
single = build()
nn.functional.cross_entropy(single(x), y).backward()
reference = torch.cat([p.grad.flatten() for p in single.parameters()])

# DDP: every process holds the WHOLE model; gradients are averaged in backward.
model = DDP(build())
nn.functional.cross_entropy(model(x[mine]), y[mine]).backward()
grads = torch.cat([p.grad.flatten() for p in model.parameters()])
say(f"processes: {world}")
say(f"DDP gradient vs single-process gradient, largest difference: {(grads - reference).abs().max().item():.2e}")

# FSDP2: every process holds only a SHARD of each layer's parameters and optimizer state.
mesh = init_device_mesh("cpu", (world,))
sharded = build()
total = sum(p.numel() for p in sharded.parameters())
for layer in sharded:
    if isinstance(layer, nn.Linear):
        fully_shard(layer, mesh=mesh)
fully_shard(sharded, mesh=mesh)
held = sum(p.to_local().numel() for p in sharded.parameters())
print(f"  process {rank}: holds {held:,} of {total:,} parameters", flush=True)
dist.barrier()
opt = torch.optim.AdamW(sharded.parameters(), lr=1e-2)  # its state is sharded too
loss = nn.functional.cross_entropy(sharded(x[mine]), y[mine])
loss.backward()
opt.step()
say("FSDP2 forward, backward and optimizer step: done")
dist.destroy_process_group()
