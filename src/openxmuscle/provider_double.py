"""In-memory subset of the reference observer, without sockets or threads."""

from collections import Counter, defaultdict
import threading


class Observer:
    def __init__(self):
        self.attempts = []
        self.effects = []
        self.trace = []
        self.pending = {}
        self.config = defaultdict(dict)
        self.fences = Counter()
        self.lock = threading.RLock()

    def configure(self, ref, **options):
        with self.lock:
            self.config[ref].update(options)

    def count(self, ref=None):
        with self.lock:
            return tuple(
                sum(ref is None or e["ref"] == ref for e in events)
                for events in (self.attempts, self.effects)
            )

    def handle(self, msg):
        with self.lock:
            ref, op = msg["ref"], msg["op"]
            self.trace.append((ref, op))
            settings = self.config[ref]
            if op == "lookup":
                if settings.get("blind"):
                    return dict(status="unknown")
                return dict(
                    status="accepted" if self.count(ref)[1] else "absent",
                    authoritative=not settings.get("stale"),
                )
            if op == "fence":
                if not settings.get("fence", True):
                    return dict(status="unsupported")
                self.fences[ref] = max(self.fences[ref], msg["generation"])
                return dict(status="confirmed", generation=self.fences[ref])
            if op != "send":
                raise ValueError("unknown provider message")
            self.attempts.append(msg.copy())
            if settings.pop("hold", False):
                self.pending[ref] = msg.copy()
                return dict(status="held")
            result = self._commit(msg)
            if settings.pop("lose", False):
                return dict(status="lost")
            return result

    def release(self, ref):
        with self.lock:
            self.trace.append((ref, "release"))
            return self._commit(self.pending.pop(ref))

    def _commit(self, msg):
        ref = msg["ref"]
        options = self.config[ref]
        if options.get("reject") or msg["generation"] < self.fences[ref]:
            return dict(status="rejected")
        if not (options.get("dedup") and self.count(ref)[1]):
            self.effects.append(msg.copy())
        return dict(status="accepted")
