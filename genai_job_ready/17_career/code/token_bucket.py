"""Token bucket: allows bursts up to capacity, then a steady refill rate."""
import threading
import time


class TokenBucket:
    def __init__(self, capacity: float, refill_per_second: float, clock=time.monotonic):
        if capacity <= 0 or refill_per_second <= 0:
            raise ValueError("capacity and refill rate must be positive")
        self.capacity, self.rate, self.clock = capacity, refill_per_second, clock
        self.level = capacity
        self.updated = clock()
        self.lock = threading.Lock()

    def _refill(self) -> None:
        now = self.clock()
        self.level = min(self.capacity, self.level + (now - self.updated) * self.rate)
        self.updated = now

    def try_acquire(self, cost: float = 1) -> float:
        """Take cost and return 0.0, or take nothing and return seconds to wait."""
        if not 0 < cost <= self.capacity:  # negative adds tokens; too large never fits
            raise ValueError("cost must be above 0 and at most the capacity")
        with self.lock:  # check and subtract must be one step
            self._refill()
            if self.level >= cost:
                self.level -= cost
                return 0.0
            return (cost - self.level) / self.rate
