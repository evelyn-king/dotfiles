#!/usr/bin/env python3
"""Check that the nightly lock workflow runs the same lock command as mup."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def lock_args(path):
    matches = re.findall(r"\block --global (.+)", (ROOT / path).read_text())
    assert len(matches) == 1, f"expected one lock command in {path}"
    return matches[0].split()


class LockWorkflowTest(unittest.TestCase):
    def test_matches_mup(self):
        self.assertEqual(
            lock_args(".github/workflows/mise-lock.yml"),
            lock_args("dot_local/bin/executable_mup.tmpl"),
        )


if __name__ == "__main__":
    unittest.main()
