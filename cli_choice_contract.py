"""Verify that related CLI entry points accept and reject the same flag values."""
import argparse
import json
from pathlib import Path
import re
import subprocess


def stream_text(raw):
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8", errors="replace")
    return raw.replace("\r\n", "\n").replace("\r", "\n")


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
                elif result.returncode < 0 or flag not in stream_text(result.stdout) + stream_text(result.stderr):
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
        if not isinstance(case, dict) or set(case) - {"argv", "exit", "stdout", "stderr", "stdout_options", "stdout_eol"}:
            raise ValueError(f"{name}: unexpected output case fields")
        argv = case.get("argv")
        streams = [stream for stream in ("stdout", "stderr") if stream in case]
        exit_code = case.get("exit", 0)
        options = case.get("stdout_options", [])
        eol = case.get("stdout_eol")
        if "stdout_eol" in case and (not isinstance(eol, str) or eol not in ("LF", "CRLF", "CR")):
            raise ValueError(f"{name}: stdout_eol must be LF, CRLF or CR")
        if "stdout_options" in case and (
                not isinstance(options, list) or not options
                or any(not isinstance(option, str) or not OPTION.fullmatch(option) for option in options)
                or len(set(options)) != len(options)):
            raise ValueError(f"{name}: expected unique option names in stdout_options")
        if (not isinstance(argv, list) or not argv or not argv[0]
                or not all(isinstance(arg, str) for arg in argv)
                or not (streams or options or eol) or any(not isinstance(case[s], str) for s in streams)
                or type(exit_code) is not int or not 0 <= exit_code <= 255):
            raise ValueError(f"{name}: invalid argv, exit code, or stream expectation")
        result = run(argv)
        if result.returncode != exit_code:
            yield f"{name}: exit {result.returncode}, expected {exit_code}"
        for stream in streams:
            actual, expected = stream_text(getattr(result, stream)), case[stream]
            if actual != expected:
                yield f"{name}: {stream} differs (expected {len(expected)} characters, got {len(actual)})"

        if options:
            listed = listed_options(stream_text(result.stdout))
            missing = [option for option in options if option not in listed]
            if missing:
                yield f"{name}: help does not list {', '.join(missing)}"


        if eol:
            raw = result.stdout
            if not isinstance(raw, bytes):
                raise ValueError(f"{name}: raw stdout bytes required for stdout_eol")
            endings = {b"\r\n": "CRLF", b"\r": "CR", b"\n": "LF"}
            observed = {endings[token] for token in re.findall(rb"\r\n|\r|\n", raw)}
            if observed != {eol}:
                yield f"{name}: stdout expected only {eol}; observed {', '.join(sorted(observed)) or 'no line endings'}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path, help="trusted JSON containing exact executable argv arrays")
    args = parser.parse_args()
    try:
        spec = json.loads(args.spec.read_text(encoding="utf-8"))
        def run(argv):
            return subprocess.run(argv, capture_output=True, stdin=subprocess.DEVNULL, timeout=10)
        check = output_violations if 'output_cases' in spec else violations
        failures = list(check(spec, run))
        print("\n".join(failures) if failures else "Contract passed." if check is output_violations else "Choice contract passed.")
        return int(bool(failures))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.TimeoutExpired) as error:
        parser.exit(2, f"error: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
