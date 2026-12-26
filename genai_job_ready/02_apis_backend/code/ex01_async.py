"""Why one blocking call hurts, and what a concurrency limit does. The 'model' is a 0.2 s sleep."""
import asyncio
import time


async def blocking():
    time.sleep(0.2)                      # WRONG inside async code: freezes the whole event loop


async def awaiting():
    await asyncio.sleep(0.2)             # yields while waiting, like an async SDK call


async def in_thread():
    await asyncio.to_thread(time.sleep, 0.2)     # a sync library, moved off the loop


async def measure(fn, n=20, limit=None):
    gate = asyncio.Semaphore(limit or n)

    async def one():
        async with gate:
            await fn()

    worst = 0.0

    async def heartbeat():               # how late does a 10 ms timer fire?
        nonlocal worst
        while True:
            t = time.perf_counter()
            await asyncio.sleep(0.01)
            worst = max(worst, time.perf_counter() - t - 0.01)

    beat = asyncio.create_task(heartbeat())
    await asyncio.sleep(0.02)
    start = time.perf_counter()
    await asyncio.gather(*(one() for _ in range(n)))
    total = time.perf_counter() - start
    await asyncio.sleep(0.02)
    beat.cancel()
    return total, worst


async def main():
    for name, fn, limit in (("blocking call", blocking, None), ("await", awaiting, None),
                            ("to_thread", in_thread, None), ("await, limit 5", awaiting, 5)):
        total, lag = await measure(fn, limit=limit)
        print(f"{name:16} total {total:5.2f} s   worst event loop delay {lag:5.2f} s")


if __name__ == "__main__":
    asyncio.run(main())
