"""Rate-limit expensive inference on Raspberry Pi."""

import time
from typing import Dict, Optional


class FPSLimiter:
    def __init__(self, default_interval: float = 0.5):
        self.default_interval = default_interval
        self._last: Dict[str, float] = {}

    def should_run(self, key: str, interval: Optional[float] = None) -> bool:
        interval = interval if interval is not None else self.default_interval
        now = time.time()
        last = self._last.get(key, 0.0)
        if now - last >= interval:
            self._last[key] = now
            return True
        return False
