import subprocess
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


if __name__ == "__main__":
    unittest.main()
