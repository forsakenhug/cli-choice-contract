import subprocess
import sys
import unittest
from cli_choice_contract import output_violations, violations

SPEC = {"flag": "--theme", "accept": ["dark", "light"], "reject": ["ligth"],
        "commands": {"view": ["dummy", "view"], "export": ["dummy", "export"]}}


def result(args, code, stderr=""):
    return subprocess.CompletedProcess(args, code, "", stderr)


class TestChoiceContract(unittest.TestCase):
    def test_silent_fallback(self):
        def run(a):
            return result(a, 2, "--theme: invalid") if a[1] == "export" and a[-1] == "ligth" else result(a, 0)
        self.assertEqual(list(violations(SPEC, run)), ["view 'ligth': invalid value was accepted"])

    def test_both_validate(self):
        self.assertEqual(list(violations(SPEC, lambda a: result(a, 2, "--theme: invalid")
                                         if a[-1] == "ligth" else result(a, 0))), [])

    def test_unrelated_failures_are_not_validation(self):
        self.assertEqual(len(list(violations(SPEC, lambda a: result(a, 1, "file not found")
                                             if a[-1] == "ligth" else result(a, 0)))), 2)

    def test_valid_value_regression(self):
        def run(a):
            return result(a, 2 if a[-1] in ("light", "ligth") else 0, "--theme")
        self.assertEqual(len(list(violations(SPEC, run))), 2)

    def test_requires_a_suite(self):
        with self.assertRaises(ValueError):
            list(violations({**SPEC, "commands": {}}, lambda _: None))


    def test_quiet_on_real_subprocesses(self):
        import sys

        def evaluate(source):
            spec = {"output_cases": {"quiet": {
                "argv": [sys.executable, "-c", source],
                "stdout": "", "stderr": "",
            }}}
            return list(output_violations(spec, lambda argv: subprocess.run(
                argv, capture_output=True, text=True, timeout=5)))

        self.assertEqual(evaluate("pass"), [])
        self.assertEqual(evaluate("print(' [JFIF]')"), [
            "quiet: stdout differs (expected 0 characters, got 8)"])
        self.assertTrue(any("stderr differs" in v for v in evaluate(
            "import sys; print(' [JFIF]', file=sys.stderr)")))
        self.assertEqual(evaluate("raise SystemExit(1)"), ["quiet: exit 1, expected 0"])

    def test_output_contract_validates_and_keeps_csv_exact(self):
        case = {"argv": ["dummy", "--csv"], "stdout": "name,bytes\n", "stderr": ""}
        snap = {"output_cases": {"csv": case}}
        self.assertEqual(list(output_violations(snap, lambda a: subprocess.CompletedProcess(
            a, 0, "name,bytes\n", ""))), [])
        for patch in ({"exit": True}, {"argv": "dummy"}, {"stdout": False}):
            with self.assertRaises(ValueError):
                list(output_violations({"output_cases": {"bad": {**case, **patch}}}, lambda a: None))

    def test_help_catches_argument_declared_after_first_parse(self):
        source = """import argparse
p = argparse.ArgumentParser()
p.add_argument('--model', required=True)
p.add_argument('--ckpt-cache')
{early}
p.add_argument('-c', '--ckpt')
p.parse_args()
"""
        def run(argv):
            return subprocess.run(argv, text=True, capture_output=True, timeout=5)
        broken = [sys.executable, "-c", source.format(early="p.parse_known_args()")]
        good = [sys.executable, "-c", source.format(early="")]
        self.assertEqual(run([*broken, "--model", "sample", "-c", "sample.ckpt"]).returncode, 0)
        def check(cmd):
            return list(output_violations({"output_cases": {"help": {
                "argv": [*cmd, "--help"], "stdout_options": ["-c", "--ckpt"]
            }}}, run))
        self.assertEqual(check(broken), ["help: help does not list -c, --ckpt"])
        self.assertEqual(check(good), [])

    def test_help_ignores_usage_similar_options_and_prose(self):
        spec = {"output_cases": {"help": {"argv": ["dummy", "--help"], "stdout_options": ["--ckpt"]}}}
        text = "usage: dummy [--ckpt FILE]\n  --ckpt-cache FILE  Use --ckpt for export\n"
        run = lambda a: subprocess.CompletedProcess(a, 0, text, "")
        self.assertEqual(list(output_violations(spec, run)), ["help: help does not list --ckpt"])
        for invalid in ([], "--ckpt", ["--ckpt", "--ckpt"], ["checkpoint"]):
            spec["output_cases"]["help"]["stdout_options"] = invalid
            with self.assertRaises(ValueError):
                list(output_violations(spec, run))


    def test_stdout_eol_distinguishes_lf_crlf_cr_and_mixed(self):
        for wanted, output, good in [
            ("LF", b"a\nb\n", True),
            ("CRLF", b"a\r\nb\r\n", True),
            ("CR", b"a\rb\r", True),
            ("LF", b"a\r\nb\r\n", False),
            ("CRLF", b"a\r\nb\n", False),
            ("CR", b"a\r\nb\r", False),
            ("LF", b"", False),
        ]:
            with self.subTest(wanted=wanted, output=output):
                fixture = {"output_cases": {"format": {
                    "argv": ["dummy"], "stdout_eol": wanted
                }}}
                run = lambda argv: subprocess.CompletedProcess(argv, 0, output, b"")
                self.assertEqual(not list(output_violations(fixture, run)), good)

    def test_raw_and_normalized_contracts_can_be_combined(self):
        fixture = {"output_cases": {"format": {
            "argv": ["dummy"], "stdout": "ok\n", "stdout_eol": "CRLF"
        }}}
        self.assertEqual(list(output_violations(fixture, lambda a:
            subprocess.CompletedProcess(a, 0, b"ok\r\n", b""))), [])
        for invalid in (None, "mixed", True):
            fixture["output_cases"]["format"]["stdout_eol"] = invalid
            with self.assertRaises(ValueError):
                list(output_violations(fixture, lambda _: None))


if __name__ == "__main__":
    unittest.main()
