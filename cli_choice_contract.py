"""Verify that related CLI entry points accept and reject the same flag values."""
import argparse
import json
from pathlib import Path
import re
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

OPTION = re.compile(r"-{1,2}[A-Za-z0-9][A-Za-z0-9_-]*\Z")


def listed_options(help_text):
    """Read option declarations, not usage examples or explanatory prose."""
    options = set()
    for line in help_text.splitlines():
        declaration = re.split(r"[ \t]{2,}|\t", line.lstrip(), maxsplit=1)[0]
        if not declaration.startswith("-"):
            continue
        for alias in declaration.split(","):
            name = re.split(r"[= \t]", alias.strip(), maxsplit=1)[0]
            if OPTION.fullmatch(name):
                options.add(name)
    return options


def output_violations(spec, run):
    cases = spec["output_cases"]
    if not isinstance(cases, dict) or not cases:
        raise ValueError("output_cases must be a nonempty object")
    for name, case in cases.items():
        if not isinstance(case, dict) or set(case) - {"argv", "exit", "stdout", "stderr", "stdout_options"}:
            raise ValueError(f"{name}: unexpected output case fields")
        argv = case.get("argv")
        streams = [stream for stream in ("stdout", "stderr") if stream in case]
        exit_code = case.get("exit", 0)
        options = case.get("stdout_options", [])
        if "stdout_options" in case and (
                not isinstance(options, list) or not options
                or any(not isinstance(option, str) or not OPTION.fullmatch(option) for option in options)
                or len(set(options)) != len(options)):
            raise ValueError(f"{name}: expected unique option names in stdout_options")
        if (not isinstance(argv, list) or not argv or not argv[0]
                or not all(isinstance(arg, str) for arg in argv)
                or not (streams or options) or any(not isinstance(case[s], str) for s in streams)
                or type(exit_code) is not int or not 0 <= exit_code <= 255):
            raise ValueError(f"{name}: invalid argv, exit code, or stream expectation")
        result = run(argv)
        if result.returncode != exit_code:
            yield f"{name}: exit {result.returncode}, expected {exit_code}"
        for stream in streams:
            actual, expected = getattr(result, stream), case[stream]
            if actual != expected:
                yield f"{name}: {stream} differs (expected {len(expected)} characters, got {len(actual)})"

        if options:
            listed = listed_options(result.stdout)
            missing = [option for option in options if option not in listed]
            if missing:
                yield f"{name}: help does not list {', '.join(missing)}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path, help="trusted JSON containing exact executable argv arrays")
    args = parser.parse_args()
    try:
        spec = json.loads(args.spec.read_text(encoding="utf-8"))
        def run(argv):
            return subprocess.run(argv, text=True, encoding="utf-8", errors="replace",
                                  capture_output=True, stdin=subprocess.DEVNULL, timeout=10)
        check = output_violations if 'output_cases' in spec else violations
        failures = list(check(spec, run))
        print("\n".join(failures) if failures else "Contract passed." if check is output_violations else "Choice contract passed.")
        return int(bool(failures))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.TimeoutExpired) as error:
        parser.exit(2, f"error: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
