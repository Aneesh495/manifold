"""Check the simulator's public -n argument and exit status."""
import subprocess
import sys
import unittest

BINARY = sys.argv.pop(1)


class StepCountTests(unittest.TestCase):
    def invoke(self, *args):
        return subprocess.run(
            [BINARY, *args], capture_output=True, text=True, timeout=4, check=False
        )

    def test_accepts_two_steps(self):
        result = self.invoke("-n", "2")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(result.stdout, r"Steps:\s+2\s+\|")

    def test_rejects_invalid_step_counts_before_starting(self):
        for args in (("-n",), ("-n", ""), ("-n", "two"), ("-n", "2x"),
                     ("-n", "+2"), ("-n", "-0"), ("-n", "4294967296")):
            with self.subTest(args=args):
                result = self.invoke(*args)
                self.assertEqual(result.returncode, 2)
                self.assertIn("step count", result.stderr)
                self.assertNotIn("simulation complete", result.stdout)


if __name__ == "__main__":
    unittest.main()
