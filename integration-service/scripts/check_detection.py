"""Prove each suite rejects a representative regression in disposable copies."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
MUTATIONS = {
    "all": ("app/routers/prediction.py", '{"complete": "completed"}',
            '{"complete": "wrong-status"}', "test_completed_contract"),
    "forecast": ("tests/test_forecasts.py", 'fromisoformat(expected) < datetime',
                 'fromisoformat(expected) <= datetime', "test_boundary_and_time_zone"),
    "context": ("app/services/retrieval.py", "yield -matches, source_id, text",
                "yield matches, source_id, text", "test_duplicates_do_not_inflate_scores"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", choices=MUTATIONS)
    group = parser.parse_args().group
    baseline = subprocess.run([sys.executable, str(ROOT / "scripts/run_tests.py"), group],
                              cwd=ROOT, capture_output=True, text=True, timeout=90)
    if baseline.returncode != 0:
        print(baseline.stdout + baseline.stderr)
        raise SystemExit("Baseline must pass before checking regression detection")
    relative, old, new, expected_test = MUTATIONS[group]
    with TemporaryDirectory(prefix="predictor-mutation-") as directory:
        root = Path(directory)
        for name in ("app", "tests", "scripts"):
            shutil.copytree(ROOT / name, root / name, ignore=shutil.ignore_patterns("__pycache__"))
        target = root / relative
        original = target.read_text(encoding="utf-8")
        if original.count(old) != 1:
            raise SystemExit("Mutation target changed; update this detection check")
        target.write_text(original.replace(old, new), encoding="utf-8")
        result = subprocess.run([sys.executable, str(root / "scripts/run_tests.py"), group],
                                cwd=root, capture_output=True, text=True, timeout=90)
        output = result.stdout + result.stderr
        if result.returncode == 0 or f"FAIL: {expected_test}" not in output:
            print(output)
            raise SystemExit("Expected assertion failure was not detected")
        print(f"PASS: {group} rejects regression in {relative} ({expected_test})")


if __name__ == "__main__":
    main()
