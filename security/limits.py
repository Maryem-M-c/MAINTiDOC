"""Limite locale par utilisateur. Pas de serveur Redis nécessaire."""
import threading
import time
from collections import defaultdict, deque

class RateLimiter:
    def __init__(self, limit=60, window=60, clock=time.monotonic):
        self.limit, self.window, self.clock = limit, window, clock
        self.calls = defaultdict(deque)
        self.lock = threading.Lock()

    def allow(self, user_id):
        with self.lock:
            now = self.clock()
            q = self.calls[user_id]
            while q and now - q[0] >= self.window:
                q.popleft()
            if len(q) >= self.limit:
                return False
            q.append(now)
            return True
