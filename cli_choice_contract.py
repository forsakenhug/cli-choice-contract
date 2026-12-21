"""Verify that related CLI entry points accept and reject the same flag values."""
import argparse
import json
from pathlib import Path
import subprocess


def violations(spec, run):
    flag = spec["flag"]
    allowed = spec["accept"]
    rejected = spec["reject"]
    if (not isinstance(flag, str) or not flag.startswith("--") or len(flag) < 3
            or not isinstance(spec["commands"], dict) or not spec["commands"]
            or any(not isinstance(values, list) or not values
                   or not all(isinstance(v, str) for v in values) for values in (allowed, rejected))):
        raise ValueError("expected a long flag, commands, and nonempty accept/reject lists")
    if set(allowed) & set(rejected):
        raise ValueError("accept and reject values must be distinct")
    for name, command in spec["commands"].items():
        if not isinstance(command, list) or not command or not all(isinstance(arg, str) for arg in command):
            raise ValueError(f"{name}: expected a nonempty argv array")
        for value in allowed + rejected:
            result = run([*command, flag, value])
            if value in allowed and result.returncode != 0:
                yield f"{name} {value!r}: valid value exited {result.returncode}"
            elif value in rejected:
                if result.returncode == 0:
                    yield f"{name} {value!r}: invalid value was accepted"
                elif result.returncode < 0 or flag not in result.stdout + result.stderr:
                    yield f"{name} {value!r}: rejection lacked a {flag} diagnostic"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path, help="trusted JSON containing exact executable argv arrays")
    args = parser.parse_args()
    try:
        spec = json.loads(args.spec.read_text(encoding="utf-8"))
        def run(argv):
            return subprocess.run(argv, text=True, encoding="utf-8", errors="replace",
                                  capture_output=True, stdin=subprocess.DEVNULL, timeout=10)
        failures = list(violations(spec, run))
        print("\n".join(failures) if failures else "Choice contract passed.")
        return int(bool(failures))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.TimeoutExpired) as error:
        parser.exit(2, f"error: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
