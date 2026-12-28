"""Explicit, mutually exclusive engine selection for local simulations."""

from . import independent, managed, worker


def execute(engine, scenario, *, request=None, foundry=None):
    """Run the conformance workload or one worker decision with a trusted reader."""
    if request is not None:
        worker.check_request(request)
    executions = 0

    def perform():
        nonlocal executions
        if executions:
            raise RuntimeError("already executed")
        executions += 1
        return worker.simulate(request)

    if engine == "independent":
        status, result, evidence = independent.run(scenario, perform)
    elif engine == "foundry" and foundry is not None:
        status, result, evidence = managed.run(foundry, scenario, perform)
    else:
        raise ValueError("unavailable engine")
    return {
        "kind": "worker-simulation",
        "schema_version": 1,
        "engine": engine,
        "scenario": scenario,
        "status": status,
        "executions": executions,
        "evidence": evidence,
        "result": result,
    }
