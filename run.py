"""Assembly entry point. Use python -I -B code/run.py from a recursive checkout."""

from pathlib import Path
import subprocess
import sys

CODE = Path(__file__).resolve().parent
ROOT = CODE.parent


def load_foundry():
    """Use only the mount selected and checked by this xMuscle assembly."""
    if CODE.name != "code":
        raise RuntimeError("not an assembly")
    subprocess.run(
        [sys.executable, "-E", "-s", "-B", "scripts/validate-foundry.py"],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        check=True,
        timeout=90,
    )
    source = ROOT / "components/openXfoundry/code/src"
    sys.path.insert(0, str(source))
    from openxfoundry import compare

    if Path(compare.__file__).resolve() != source / "openxfoundry/compare.py":
        raise RuntimeError("wrong Foundry reader")
    return compare


if __name__ == "__main__":
    sys.path.insert(0, str(CODE / "src"))
    from openxmuscle.__main__ import main

    sys.exit(main(load_foundry=load_foundry))
