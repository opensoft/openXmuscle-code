# openXmuscle-code

The **code leg** of the `openxmuscle` project: the implementation and its
tests. The requirements it implements live in
[`opensoft/openXmuscle-spec`](https://github.com/opensoft/openXmuscle-spec).

**Clone the assembly root, not this repository.** This leg is mounted as a
submodule at `code/` inside
[`opensoft/openXmuscle`](https://github.com/opensoft/openXmuscle), which
is what pins the commit of this repository that the project currently is:

```sh
git clone --recurse-submodules https://github.com/opensoft/openXmuscle.git
cd openXmuscle
make bootstrap
```

Working here directly is fine — it is an ordinary repository with an ordinary
branch. What advancing this leg does NOT do is advance the project: that is a
commit in the assembly root moving the gitlink, `contracts/code-pin.yaml` and
any workflow `@<sha>` reference together.

Being the code leg confers no authority over the implementation. The split is
navigation; authority travels in grants, and a project that keeps spec and
code in one repository is reviewed identically.

Topic: `xf-project-openxmuscle`.

## Worker recovery simulation

The two engines run the same worker decision simulation. The standard
workload checks 43 synthetic worker vectors, including five deliberately
invalid requests. It evaluates a decision such as send, verify or suspend.
It never performs a live operation. Each invocation is isolated.

### Independent engine

From the code leg with Python 3.12, run the following without any checkout
of Foundry or openXfactory.

```sh
python -I -B run.py --engine independent --scenario duplicate
```

For an installed CLI, use a new Python 3.12 virtual environment.

```sh
python -m pip install --only-binary=:all: --require-hashes -r requirements.txt
python -m pip install --no-index --no-deps --no-build-isolation .
python -I -B -m unittest discover -s tests
openxmuscle --engine independent --scenario lost
```

| Scenario | Observable behavior |
| --- | --- |
| normal | One submission and one completed simulation |
| duplicate | Two submissions under one reference with one effect |
| lost | One submission, then an authoritative lookup recovers the result |
| stale, uncertain | One modeled effect, no blind retry or exposed result |
| fenced, rejected | Zero executions |

### Managed engine

Run from the recursive xMuscle assembly, with its selected Foundry
dependencies installed. The assembly entry point validates the mount
before loading either reader. Bare installations cannot select a managed
engine. The Python and Node readers must both match the recorded example.

```sh
python -I -B code/run.py --engine foundry --scenario R12/transfer
python -I -B code/run.py --engine foundry --scenario R11/recheck
```

The first trace models delivery and acceptance. The second revokes
authority before delivery. Only a new delivery after reservation starts
work. A matching acceptance releases its result. A replay or a result
from another attempt cannot substitute for delivery.

### API and evidence

Use `from openxmuscle import execute` and call
`execute("independent", "normal")` for the worker corpus. To evaluate a
single example, use the optional `request` argument or pass one JSON
request on stdin with `--stdin`. For example, from the installed CLI

```sh
python -c 'import json; from openxmuscle.worker import vectors; print(json.dumps(next(vectors())[1]))' |
  openxmuscle --engine independent --scenario normal --stdin
```

The report distinguishes a completed simulation, blocked delivery, a
withheld result and uncertain acceptance. Inspect `status` and
`executions` even on exit 0. Input errors exit 2. Dependency and
comparison failures return nonzero with no successful report.

Only synthetic inputs belong here. There is no network, cross-invocation
deduplication, production dispatch, settlement or admission grant.
[Provenance](provenance.json) records the public originals and adaptations.
