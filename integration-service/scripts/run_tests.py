"""Run deterministic suites without credentials, dotenv files or network access."""
import argparse
from contextlib import ExitStack
from contextvars import ContextVar
import os
from pathlib import Path
import socket
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
GROUPS = {
    "all": ["test_*.py"],
    "forecast": ["test_forecasts.py"],
    "context": ["test_context_scope.py", "test_retrieval.py", "test_retrieval_audit.py"],
    "benchmark": ["test_retrieval_audit.py"],
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", choices=GROUPS, default="all", nargs="?")
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT))
    attempts = []
    internal_socketpair = ContextVar("internal_socketpair", default=False)
    original_connect = socket.socket.connect
    original_socketpair = socket.socketpair

    def deny_network(*args, **kwargs):
        attempts.append(True)
        raise AssertionError("Network access is forbidden in deterministic tests; mock the service")

    def guarded_connect(sock, address):
        # Windows implements socketpair using a private loopback connection.
        # Permit only that synchronous operation, never arbitrary localhost calls.
        if internal_socketpair.get():
            return original_connect(sock, address)
        return deny_network()

    def local_socketpair(*args, **kwargs):
        token = internal_socketpair.set(True)
        try:
            return original_socketpair(*args, **kwargs)
        finally:
            internal_socketpair.reset(token)

    # Preserve only OS plumbing. Never load developer credentials or personal data.
    environment = {key: value for key, value in os.environ.items()
                   if key.upper() in {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP"}}
    previous = Path.cwd()
    with ExitStack() as stack:
        directory = stack.enter_context(TemporaryDirectory(prefix="predictor-tests-"))
        stack.enter_context(patch.dict(os.environ, environment, clear=True))
        stack.enter_context(patch("dotenv.load_dotenv", return_value=False))
        stack.enter_context(patch("dotenv.dotenv_values", return_value={}))
        stack.enter_context(patch("socket.socket.connect", new=guarded_connect))
        stack.enter_context(patch("socket.socketpair", new=local_socketpair))
        for target in ("socket.socket.connect_ex", "socket.create_connection"):
            stack.enter_context(patch(target, side_effect=deny_network))
        os.chdir(directory)
        stack.callback(os.chdir, previous)
        suite = unittest.TestSuite()
        loader = unittest.TestLoader()
        for pattern in GROUPS[args.group]:
            selected = loader.discover(str(ROOT / "tests"), pattern=pattern)
            if selected.countTestCases() == 0:
                raise SystemExit(f"No tests discovered for {pattern}")
            suite.addTests(selected)
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        if attempts:
            print(f"FAIL: {len(attempts)} attempted network calls (including caught exceptions)", file=sys.stderr)
        return 0 if result.wasSuccessful() and not attempts and not result.skipped else 1


if __name__ == "__main__":
    sys.exit(main())
