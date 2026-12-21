import subprocess
import unittest
from cli_choice_contract import violations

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


if __name__ == "__main__":
    unittest.main()
