#!/usr/bin/env python3
"""Check that the nightly lock workflow and both mups run the same lock command."""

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

    def test_windows_mup_matches_mup(self):
        self.assertEqual(
            lock_args("dot_config/powershell/Microsoft.PowerShell_profile.ps1"),
            lock_args("dot_local/bin/executable_mup.tmpl"),
        )


if __name__ == "__main__":
    unittest.main()
