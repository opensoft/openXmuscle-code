"""Independent in-memory connector. One original reference per simulation."""

from .provider_double import Observer

OPTIONS = {
    "normal": {},
    "duplicate": {"dedup": True},
    "lost": {"lose": True},
    "uncertain": {"lose": True, "blind": True},
    "stale": {"lose": True, "stale": True},
    "rejected": {"reject": True},
    "fenced": {"hold": True},
}


def run(scenario, perform):
    if scenario not in OPTIONS:
        raise ValueError("unknown independent scenario")
    provider = Observer()
    ref = "worker-simulation"
    provider.configure(ref, **OPTIONS[scenario])
    message = dict(ref=ref, op="send", generation=1)
    reply = provider.handle(message)
    if scenario == "duplicate":
        reply = provider.handle(message)
    if reply["status"] == "held":
        provider.handle(dict(ref=ref, op="fence", generation=2))
        reply = provider.release(ref)

    submissions, effects = provider.count(ref)
    if effects > 1:
        raise RuntimeError("duplicate provider effect")
    output = perform() if effects else None
    if reply["status"] == "lost":
        lookup = provider.handle(dict(ref=ref, op="lookup"))
        if lookup.get("authoritative") and lookup["status"] == "accepted":
            reply = lookup
    evidence = dict(submissions=submissions, effects=effects,
                    operations=[op for _, op in provider.trace])
    if reply["status"] == "accepted" and effects:
        return "completed", output, evidence
    return ("uncertain" if effects else "blocked"), None, evidence
