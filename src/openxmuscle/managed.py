"""Translate verified Foundry observations into one offline execution."""

import re


def observations(reader, scenario):
    if not re.fullmatch(r"[A-Z][0-9]{2}/[a-z0-9-]+", scenario):
        raise ValueError("invalid Foundry scenario")
    family, variant = scenario.split("/")
    for sample, expected in reader.collect(family):
        if sample["variant"] == variant:
            report = reader.run(sample)
            try:
                reader.compare(expected, report)
                reader.compare(expected, reader.independent(sample))
            except reader.Difference as exc:
                raise RuntimeError("Foundry disagreement") from exc
            return sample["events"], report["steps"]
    raise ValueError("unknown Foundry scenario")


def run(reader, scenario, perform):
    events, steps = observations(reader, scenario)
    evidence = {"decisions": [], "replays": 0}
    reservations = {}
    delivered = None
    accepted = False
    output = None
    for event, step in zip(events, steps, strict=True):
        req = event["request"]
        decision = step["decision"]
        if decision["operation_id"] != req["operation_id"]:
            raise RuntimeError("uncorrelated decision")
        evidence["decisions"].append(decision["reason"])
        if step["replayed"]:
            evidence["replays"] += 1
            continue
        if decision["outcome"] != "allow":
            continue
        action = req["operation"], decision["reason"]
        if action == ("reserve", "reserved"):
            attempt = req["payload"]["attempt"]
            reservations[attempt["attempt"]] = attempt
        elif action == ("deliver", "delivered"):
            attempt = req["payload"]["attempt"]
            if delivered is not None or reservations.get(attempt["attempt"]) != attempt:
                raise RuntimeError("unmatched or multiple deliveries")
            delivered = attempt
            output = perform()
        elif action == ("accept_result", "accepted") and delivered is not None:
            if accepted or req["payload"]["attempt"] != delivered or step["accepted_results"] != 1:
                raise RuntimeError("unmatched result")
            accepted = True
    if accepted:
        return "completed", output, evidence
    return ("withheld" if delivered is not None else "blocked"), None, evidence
