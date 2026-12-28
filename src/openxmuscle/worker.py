"""A bounded worker capability. Decisions are observations, never live sends."""

from hashlib import sha256
import json
from pathlib import Path

from .evaluate import decide, validate

DATA = Path(__file__).with_name("data")
TABLE = "add89392cba7d59326e868578087d76a291414a9506b52478dd475b7a6e4aa0a"
VECTORS = "614bea6b5eefb7dd6590cfefa53c53b13d3de084aa6c284ea6350d3da68db646"


def verified(name, digest):
    raw = (DATA / name).read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise RuntimeError("worker data drift")
    # The negative vectors intentionally include out-of-range values.
    return json.loads(raw)


def vectors():
    table = verified("worker.json", TABLE)
    suite = verified("worker-vectors.json", VECTORS)
    for case in suite["cases"]:
        fields = suite["base"] | case["patch"]
        yield case["id"], {
            "table": "worker",
            "edition": 1,
            "digest": TABLE,
            "state": {k: v for k, v in fields.items() if k not in table["policy"]},
            "policy": {k: fields[k] for k in table["policy"]},
        }, case["expected"]


def check_request(request):
    if not isinstance(request, dict) or request.get("digest") != TABLE:
        raise ValueError("invalid worker request")
    validate(request)


def evaluate(request):
    if not isinstance(request, dict) or request.get("digest") != TABLE:
        raise ValueError("invalid worker request")
    return decide(request)


def simulate(request=None):
    if request is not None:
        return evaluate(request)
    decisions = {}
    for name, example, expected in vectors():
        try:
            result = evaluate(example)
        except ValueError:
            if expected is not None:
                raise
            decisions[name] = "invalid"
        else:
            observed = result["decision"] + ":" + result["reason"]
            if observed != expected or result["effects"] != 0:
                raise RuntimeError("worker observation mismatch")
            decisions[name] = observed
    return {"table": "worker", "digest": TABLE, "cases": decisions, "effects": 0}
