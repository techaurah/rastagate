import os
import tempfile
import unittest

import rastagate


def write(root, rel, text=""):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


def codes(findings):
    return {f["code"] for f in findings}


class RastaGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_clean_repo_passes(self):
        write(self.root, "README.md", "Runs on Windows and Linux.\n")
        write(self.root, ".github/workflows/ci.yml", "jobs:\n  test:\n    runs-on: windows-latest\n")
        write(self.root, "install.ps1", "Write-Host ok\n")
        write(self.root, "main.py", "import tempfile\nprint(tempfile.gettempdir())\n")
        self.assertEqual(rastagate.scan(self.root), [])

    @unittest.skipIf(os.name == "nt", "Windows itself refuses to create reserved names, which is the point")
    def test_reserved_name_is_high(self):
        write(self.root, "aux.txt", "x")
        findings = rastagate.scan(self.root)
        self.assertIn("reserved-name", codes(findings))
        self.assertEqual(findings[0]["severity"], "high")

    def test_case_collision(self):
        write(self.root, "Config.json", "{}")
        write(self.root, "config.json", "{}")
        if len(os.listdir(self.root)) == 2:
            self.assertIn("case-collision", codes(rastagate.scan(self.root)))

    def test_posix_path_in_code_is_high(self):
        write(self.root, "agent.py", "CACHE = '/tmp/agent-cache'\n")
        findings = [f for f in rastagate.scan(self.root) if f["code"] == "posix-path"]
        self.assertEqual(findings[0]["severity"], "high")

    def test_posix_path_in_tests_is_low(self):
        write(self.root, "test_agent.py", "CACHE = '/tmp/agent-cache'\n")
        findings = [f for f in rastagate.scan(self.root) if f["code"] == "posix-path"]
        self.assertEqual(findings[0]["severity"], "low")

    def test_windows_claim_without_windows_ci(self):
        write(self.root, "README.md", "Install on Windows in one minute.\n")
        write(self.root, ".github/workflows/ci.yml", "jobs:\n  test:\n    runs-on: ubuntu-latest\n")
        self.assertIn("no-windows-ci", codes(rastagate.scan(self.root)))

    def test_shell_only_installer_flagged(self):
        write(self.root, "README.md", "Windows supported.\n")
        write(self.root, ".github/workflows/ci.yml", "runs-on: windows-latest\n")
        write(self.root, "install.sh", "#!/bin/sh\nchmod +x ./agent\nln -s ./agent /usr/local/bin/agent\n")
        found = codes(rastagate.scan(self.root))
        self.assertIn("no-windows-installer", found)
        self.assertIn("unix-commands", found)

    def test_powershell_equivalent_clears_installer_flag(self):
        write(self.root, "README.md", "Windows supported.\n")
        write(self.root, ".github/workflows/ci.yml", "runs-on: windows-latest\n")
        write(self.root, "install.sh", "#!/bin/sh\necho ok\n")
        write(self.root, "install.ps1", "Write-Host ok\n")
        self.assertNotIn("no-windows-installer", codes(rastagate.scan(self.root)))

    def test_fail_on_gate_exit_codes(self):
        write(self.root, "agent.py", "CACHE = '/tmp/agent-cache'\n")
        self.assertEqual(rastagate.main([self.root, "--fail-on", "high"]), 1)
        self.assertEqual(rastagate.main([self.root]), 0)

    def test_missing_folder_exit_code(self):
        self.assertEqual(rastagate.main([os.path.join(self.root, "nope")]), 2)

    def test_roman_urdu_summary_counts(self):
        summary = rastagate.roman_urdu_summary(
            [{"severity": "high"}, {"severity": "low"}])
        self.assertIn("kul 2 maslay", summary)


if __name__ == "__main__":
    unittest.main()
