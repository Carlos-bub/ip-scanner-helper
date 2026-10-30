"""Guard links, private planning and tool entrypoints after repository moves."""

from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from scripts.build.package_release import public_source_file
from scripts.build.release_support import ROOT
from scripts.dev.check_docs import check_links


class RepositoryLayoutTests(unittest.TestCase):
    def test_generated_directories_do_not_hide_build_scripts(self):
        if not (ROOT / ".git").exists() or not shutil.which("git"):
            self.skipTest("A Git checkout is required to inspect ignore rules")
        for location, expected_code in (
            ("scripts/build/build_windows.py", 1),
            ("scripts/build/package_release.py", 1),
            ("scripts/build/release_support.py", 1),
            ("scripts/build/build_icons.py", 1),
            ("build/functionality/results.json", 0),
            ("dist/portfolio/application.zip", 0),
        ):
            with self.subTest(location=location):
                result = subprocess.run(
                    ["git", "check-ignore", "--no-index", "-q", location],
                    cwd=ROOT, capture_output=True, text=True, timeout=10,
                )
                self.assertEqual(result.returncode, expected_code, result.stderr)

    def test_public_documentation_has_no_broken_local_links(self):
        checked, broken = check_links(ROOT)
        self.assertGreater(checked, 0)
        self.assertEqual(broken, [])

    def test_private_planning_stays_out_of_source_release(self):
        for location in ("docs/internal", "docs/melhorias"):
            for name in ("README.md", "00_todas_as_melhorias_unificadas.md", "08_andamento_da_implementacao.md"):
                with self.subTest(location=location, name=name):
                    self.assertFalse(public_source_file(ROOT / location / name))

    def test_public_docs_and_assets_remain_in_source_release(self):
        for location in ("docs/README.md", "docs/assets/screenshots/desktop-demo.png",
                         "docs/demos/demo-topology.drawio", "docs/architecture/architecture.md"):
            with self.subTest(location=location):
                path = ROOT / location
                self.assertTrue(path.is_file())
                self.assertTrue(public_source_file(path))

    def test_build_tool_help_works_outside_repository_without_building(self):
        with TemporaryDirectory() as directory:
            result = subprocess.run(
                [sys.executable, "-B", str(ROOT / "scripts/build/build_windows.py"), "--help"],
                cwd=directory, capture_output=True, text=True, encoding="utf-8", timeout=10,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--clean", result.stdout)
