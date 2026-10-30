"""Exercise release privacy and provenance with disposable source/bundle fixtures."""

from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from scripts.build import package_release, release_support


class ReleaseFixture(unittest.TestCase):
    VERSION = "9.8.7"

    def setUp(self):
        temporary = TemporaryDirectory(prefix="scanner-release-test-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.destination = self.root / "dist" / "portfolio"
        self.binary = self.destination / self.VERSION / "IP_Scanner_Helper"
        self.executable = self.binary / "IP_Scanner_Helper.exe"
        self.validation = self.root / "build" / "validated-build.json"
        for name in ("README.md", "CHANGELOG.md", "pyproject.toml", ".gitignore",
                     ".editorconfig", ".gitattributes", "CONTRIBUTING.md",
                     "THIRD_PARTY_NOTICES.md"):
            self.write(self.root / name, f"Fixture: {name}\n")
        self.write(self.root / "pyproject.toml", '[project]\nname="fixture"\nversion="9.8.7"\n')
        for name in (
            "src/ip_scanner_helper/__init__.py",
            "src/ip_scanner_helper/presentation/qml/Dialog.qml",
            "scripts/build/package_release.py", "packaging/windows/application.spec",
            "tests/test_example.py", "docs/README.md", ".github/workflows/ci.yml",
        ):
            self.write(self.root / name, f"Public fixture: {name}\n")
        for name in ("LGPL-3.0-only.txt", "GPL-3.0-only.txt", "Python-3.14.txt",
                     "PyInstaller.txt", "Lucide-ISC.txt"):
            self.write(self.root / "docs" / "licenses" / name, f"License fixture: {name}\n")
            self.write(self.binary / "_internal" / "licenses" / name, f"License fixture: {name}\n")
        for name in (
            "IP_Scanner_Helper.exe", "LEIA-ME.txt", "_internal/python314.dll",
            "_internal/PySide6/Qt6Core.dll", "_internal/base_library.zip",
            "_internal/_sqlite3.pyd", "_internal/THIRD_PARTY_NOTICES.md",
            "_internal/ip_scanner_helper/presentation/qml/Dialog.qml",
            "_internal/ip_scanner_helper/presentation/qml/qmldir",
            "_internal/PySide6_Essentials-6.12.0.dist-info/METADATA",
        ):
            self.write(self.binary / name, f"Bundle fixture: {name}\n")

    @staticmethod
    def write(path, content):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def report(self, **changes):
        report = {
            "schema": 2,
            "version": self.VERSION,
            "self_check": "passed",
            "windows_helper": "passed",
            "validated_at": "2026-10-30T12:00:00+00:00",
            "application_fingerprint": "fixture-fingerprint",
            "executable_sha256": release_support.sha256(self.executable),
            "bundle_files": release_support.bundle_manifest(self.binary),
        }
        report.update(changes)
        self.write(self.validation, json.dumps(report))
        return report

    def packaging_context(self):
        stack = ExitStack()
        constants = {
            "ROOT": self.root, "VERSION": self.VERSION, "BINARY": self.binary,
            "EXECUTABLE": self.executable, "DESTINATION": self.destination,
            "VALIDATION": self.validation,
        }
        for name, value in constants.items():
            stack.enter_context(patch.object(package_release, name, value))
        stack.enter_context(patch.object(package_release, "application_fingerprint",
                                        return_value="fixture-fingerprint"))
        return stack

    def outputs(self):
        return (
            self.destination / f"IP_Scanner_Helper-{self.VERSION}-source.zip",
            self.destination / f"IP_Scanner_Helper-{self.VERSION}-windows.zip",
            self.destination / "SHA256SUMS.txt",
        )

    def seed_previous_outputs(self):
        previous = {}
        for path in self.outputs():
            content = f"Previously published: {path.name}".encode("utf-8")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            previous[path] = content
        return previous

    def assert_outputs_unchanged(self, previous):
        for path, content in previous.items():
            self.assertEqual(path.read_bytes(), content, str(path))


class ReleasePrivacyTests(ReleaseFixture):
    def test_common_filter_rejects_local_and_sensitive_files(self):
        for relative in (
            ".env", "docs/.env.production", "docs/debug.log", "docs/debug.LOG.2",
            "tests/inventory.db", "tests/inventory.db-wal", "tests/inventory.sqlite3-shm",
            "tests/credentials.vault", "tests/credentials.vault.lock",
            "docs/wire.pcap", "docs/wire.PCAPNG", "docs/traffic.cap",
            "docs/settings.json", "docs/credentials.json", "docs/result.tmp",
            "docs/result.bak", "src/__pycache__/module.pyc", ".backups/source.zip",
            "docs/.codex/notes.md", "docs/AGENTS.md", ".github/copilot-instructions.md",
        ):
            with self.subTest(relative=relative):
                self.assertFalse(release_support.public_release_file(self.root / relative, self.root))

    def test_common_filter_preserves_runtime_and_public_documentation(self):
        for relative in (
            "src/ip_scanner_helper/presentation/qml/Dialog.qml",
            "src/ip_scanner_helper/resources/demo_inventory.json",
            "docs/assets/screenshots/desktop-demo.png", "docs/licenses/Lucide-ISC.txt",
            "docs/releases/validation-interface.md", "scripts/build/package_release.py",
            "_internal/base_library.zip", "_internal/_sqlite3.pyd",
            "_internal/PySide6/Qt6Core.dll", "_internal/PySide6/qml/QtQuick/qmldir",
            "_internal/PySide6_Essentials-6.12.0.dist-info/METADATA",
        ):
            with self.subTest(relative=relative):
                self.assertTrue(release_support.public_release_file(self.root / relative, self.root))

    def test_source_filter_keeps_explicit_public_roots_only(self):
        with self.packaging_context():
            for relative in (
                "README.md", ".gitignore", "scripts/build/build_windows.py",
                "docs/releases/validation-interface.md", ".github/workflows/ci.yml",
            ):
                with self.subTest(relative=relative):
                    self.assertTrue(package_release.public_source_file(self.root / relative))
            for relative in (
                "scratch.txt", "dist/portfolio/release.zip", "build/report.json",
                "docs/internal/README.md", "docs/melhorias/08_andamento_da_implementacao.md",
                "src/project.egg-info/PKG-INFO", "src/runtime.dist-info/METADATA",
            ):
                with self.subTest(relative=relative):
                    self.assertFalse(package_release.public_source_file(self.root / relative))

    def test_common_filter_rejects_path_outside_the_selected_root(self):
        self.assertFalse(release_support.public_release_file(self.root.parent / "outside.txt", self.root))


class BundleManifestTests(ReleaseFixture):
    def test_manifest_hashes_every_runtime_file_with_relative_portable_names(self):
        manifest = release_support.bundle_manifest(self.binary)
        expected = {
            path.relative_to(self.binary).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in self.binary.rglob("*") if path.is_file()
        }
        self.assertEqual(manifest, expected)
        self.assertEqual(manifest, release_support.bundle_manifest(self.binary))
        self.assertIn("_internal/PySide6_Essentials-6.12.0.dist-info/METADATA", manifest)

    def test_manifest_requires_application_and_complete_bundle_structure(self):
        for name in ("IP_Scanner_Helper.exe", "LEIA-ME.txt"):
            with self.subTest(name=name):
                path = self.binary / name
                original = path.read_bytes()
                path.unlink()
                try:
                    with self.assertRaises(ValueError):
                        release_support.bundle_manifest(self.binary)
                finally:
                    path.write_bytes(original)
        empty = self.root / "empty-bundle"
        self.write(empty / "IP_Scanner_Helper.exe", "fixture")
        self.write(empty / "LEIA-ME.txt", "fixture")
        with self.assertRaises(ValueError):
            release_support.bundle_manifest(empty)

    def test_manifest_rejects_private_file_instead_of_silently_omitting_it(self):
        for relative in ("_internal/.env", "_internal/scanner.log", "_internal/inventory.db",
                         "_internal/credentials.vault", "_internal/traffic.pcapng"):
            with self.subTest(relative=relative):
                path = self.binary / relative
                self.write(path, "Private fixture")
                try:
                    with self.assertRaises(ValueError):
                        release_support.bundle_manifest(self.binary)
                finally:
                    path.unlink()

    def test_manifest_rejects_unexpected_file_at_bundle_root(self):
        self.write(self.binary / "scratch.txt", "Unvalidated fixture")
        with self.assertRaises(ValueError):
            release_support.bundle_manifest(self.binary)

    def test_manifest_rejects_file_links(self):
        target = self.root / "outside.dll"
        self.write(target, "External fixture")
        link = self.binary / "_internal" / "linked.dll"
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("Creating symbolic links is not permitted on this system")
        with self.assertRaises(ValueError):
            release_support.bundle_manifest(self.binary)


class ReleaseFingerprintTests(ReleaseFixture):
    def test_build_tool_and_license_changes_invalidate_source_fingerprint(self):
        baseline = release_support.application_fingerprint(self.root)
        for relative in ("scripts/build/package_release.py", "docs/licenses/Lucide-ISC.txt",
                         "THIRD_PARTY_NOTICES.md", "src/ip_scanner_helper/__init__.py",
                         "packaging/windows/application.spec", "pyproject.toml"):
            with self.subTest(relative=relative):
                path = self.root / relative
                original = path.read_bytes()
                path.write_bytes(original + b"changed\n")
                try:
                    self.assertNotEqual(release_support.application_fingerprint(self.root), baseline)
                finally:
                    path.write_bytes(original)

    def test_optional_project_license_is_part_of_fingerprint(self):
        baseline = release_support.application_fingerprint(self.root)
        self.write(self.root / "LICENSE", "Project license fixture")
        self.assertNotEqual(release_support.application_fingerprint(self.root), baseline)

    def test_disposable_runtime_files_do_not_change_source_fingerprint(self):
        baseline = release_support.application_fingerprint(self.root)
        for relative in ("src/ip_scanner_helper/__pycache__/module.pyc",
                         "src/ip_scanner_helper/scanner.log", "docs/licenses/.env",
                         "scripts/build/run.tmp"):
            self.write(self.root / relative, "Private fixture")
        self.assertEqual(release_support.application_fingerprint(self.root), baseline)


class BundleResourceTests(ReleaseFixture):
    def prepare_matching_resources(self):
        package = self.root / "src" / "ip_scanner_helper"
        for relative in (
            "presentation/assets/app.png", "presentation/assets/app.ico",
            "presentation/qml/qmldir", "resources/templates/demo.html",
            "resources/demo_inventory.json", "resources/demo_topology.json", "resources/master_oui.json",
        ):
            self.write(package / relative, f"External resource fixture: {relative}\n")
        for folder in ("presentation/assets", "presentation/qml", "resources/templates"):
            for source in (package / folder).rglob("*"):
                if source.is_file():
                    target = self.binary / "_internal" / "ip_scanner_helper" / source.relative_to(package)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(source.read_bytes())
        for name in ("demo_inventory.json", "demo_topology.json", "master_oui.json"):
            source = package / "resources" / name
            target = self.binary / "_internal" / "ip_scanner_helper" / "resources" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read_bytes())
        for source in (self.root / "docs" / "licenses").iterdir():
            (self.binary / "_internal" / "licenses" / source.name).write_bytes(source.read_bytes())
        (self.binary / "_internal" / "THIRD_PARTY_NOTICES.md").write_bytes(
            (self.root / "THIRD_PARTY_NOTICES.md").read_bytes())

    def test_external_runtime_resources_and_licenses_match_source_bytes(self):
        self.prepare_matching_resources()
        release_support.verify_bundle_resources(self.binary, self.root)

    def test_missing_or_modified_shipped_resources_are_rejected(self):
        self.prepare_matching_resources()
        for relative in (
            "_internal/ip_scanner_helper/presentation/qml/Dialog.qml",
            "_internal/ip_scanner_helper/presentation/assets/app.ico",
            "_internal/ip_scanner_helper/resources/templates/demo.html",
            "_internal/ip_scanner_helper/resources/demo_inventory.json",
            "_internal/licenses/Lucide-ISC.txt", "_internal/THIRD_PARTY_NOTICES.md",
        ):
            with self.subTest(relative=relative):
                path = self.binary / relative
                original = path.read_bytes()
                path.unlink()
                try:
                    with self.assertRaises(ValueError):
                        release_support.verify_bundle_resources(self.binary, self.root)
                    path.write_bytes(original + b"Modified fixture\n")
                    with self.assertRaises(ValueError):
                        release_support.verify_bundle_resources(self.binary, self.root)
                finally:
                    path.write_bytes(original)

    def test_existing_project_license_must_be_present_and_match_in_bundle(self):
        self.prepare_matching_resources()
        self.write(self.root / "LICENSE", "Project license fixture")
        target = self.binary / "_internal" / "licenses" / "LICENSE"
        with self.assertRaises(ValueError):
            release_support.verify_bundle_resources(self.binary, self.root)
        self.write(target, "Project license fixture")
        release_support.verify_bundle_resources(self.binary, self.root)
        self.write(target, "Modified project license fixture")
        with self.assertRaises(ValueError):
            release_support.verify_bundle_resources(self.binary, self.root)


class ReleasePackagingTests(ReleaseFixture):
    def test_packaging_fixture_contains_public_sources_complete_runtime_and_checksums(self):
        for relative in ("docs/debug.log", "docs/.env", "tests/inventory.sqlite3",
                         "src/ip_scanner_helper/settings.json", "docs/capture.pcapng",
                         "docs/internal/notes.md", "scripts/.codex/context.md"):
            self.write(self.root / relative, "Private fixture")
        expected_bundle = self.report()["bundle_files"]
        readme_before = (self.binary / "LEIA-ME.txt").read_bytes()
        with self.packaging_context(), patch("subprocess.run", side_effect=AssertionError("No build is allowed")):
            package_release.main()
        source_zip, windows_zip, checksum_path = self.outputs()
        with ZipFile(source_zip) as archive:
            source_names = set(archive.namelist())
            self.assertIn("IP_Scanner_Helper-source/README.md", source_names)
            self.assertIn("IP_Scanner_Helper-source/scripts/build/package_release.py", source_names)
            self.assertIn("IP_Scanner_Helper-source/docs/licenses/Lucide-ISC.txt", source_names)
            for relative in ("docs/debug.log", "docs/.env", "tests/inventory.sqlite3",
                             "src/ip_scanner_helper/settings.json", "docs/capture.pcapng",
                             "docs/internal/notes.md", "scripts/.codex/context.md"):
                self.assertNotIn(f"IP_Scanner_Helper-source/{relative}", source_names)
        with ZipFile(windows_zip) as archive:
            self.assertEqual(set(archive.namelist()), {f"IP_Scanner_Helper/{name}" for name in expected_bundle})
            for relative, digest in expected_bundle.items():
                self.assertEqual(hashlib.sha256(archive.read(f"IP_Scanner_Helper/{relative}")).hexdigest(), digest)
        self.assertEqual((self.binary / "LEIA-ME.txt").read_bytes(), readme_before)
        recorded = {}
        for line in checksum_path.read_text(encoding="ascii").splitlines():
            digest, filename = line.split("  ", 1)
            recorded[filename] = digest
        self.assertEqual(recorded, {path.name: release_support.sha256(path) for path in (source_zip, windows_zip)})

    def test_existing_project_license_is_included_in_source_archive(self):
        self.write(self.root / "LICENSE", "Project license fixture")
        self.report()
        with self.packaging_context():
            package_release.main()
        with ZipFile(self.outputs()[0]) as archive:
            self.assertEqual(archive.read("IP_Scanner_Helper-source/LICENSE"), b"Project license fixture")

    def test_legacy_or_incomplete_validation_is_rejected_without_overwriting_packages(self):
        for change in ({"schema": 1}, {"bundle_files": None}, {"bundle_files": {}},
                       {"version": "0.0.0"}, {"self_check": "failed"},
                       {"windows_helper": "failed"}, {"application_fingerprint": "old"}):
            with self.subTest(change=change):
                self.report(**change)
                previous = self.seed_previous_outputs()
                with self.packaging_context(), self.assertRaises(SystemExit):
                    package_release.main()
                self.assert_outputs_unchanged(previous)

    def test_malformed_validation_is_rejected_without_overwriting_packages(self):
        previous = self.seed_previous_outputs()
        for content in ("not JSON", "[]", "null", "[" * 2000 + "0" + "]" * 2000):
            with self.subTest(content=content):
                self.write(self.validation, content)
                with self.packaging_context(), self.assertRaises(SystemExit):
                    package_release.main()
                self.assert_outputs_unchanged(previous)

    def test_missing_validation_or_executable_is_rejected_without_overwriting_packages(self):
        self.report()
        previous = self.seed_previous_outputs()
        self.validation.unlink()
        with self.packaging_context(), self.assertRaises(SystemExit):
            package_release.main()
        self.assert_outputs_unchanged(previous)
        self.report()
        self.executable.unlink()
        with self.packaging_context(), self.assertRaises(SystemExit):
            package_release.main()
        self.assert_outputs_unchanged(previous)

    def test_modified_executable_qml_dll_license_and_readme_are_rejected(self):
        for relative in ("IP_Scanner_Helper.exe", "LEIA-ME.txt", "_internal/PySide6/Qt6Core.dll",
                         "_internal/ip_scanner_helper/presentation/qml/Dialog.qml",
                         "_internal/licenses/Lucide-ISC.txt"):
            with self.subTest(relative=relative):
                self.report()
                previous = self.seed_previous_outputs()
                path = self.binary / relative
                original = path.read_bytes()
                path.write_bytes(original + b"modified\n")
                try:
                    with self.packaging_context(), self.assertRaises(SystemExit):
                        package_release.main()
                    self.assert_outputs_unchanged(previous)
                finally:
                    path.write_bytes(original)

    def test_added_or_removed_runtime_file_is_rejected(self):
        self.report()
        previous = self.seed_previous_outputs()
        added = self.binary / "_internal" / "new-plugin.dll"
        self.write(added, "Unvalidated plugin fixture")
        try:
            with self.packaging_context(), self.assertRaises(SystemExit):
                package_release.main()
            self.assert_outputs_unchanged(previous)
        finally:
            added.unlink()
        removed = self.binary / "_internal" / "licenses" / "Lucide-ISC.txt"
        removed.unlink()
        with self.packaging_context(), self.assertRaises(SystemExit):
            package_release.main()
        self.assert_outputs_unchanged(previous)

    def test_private_bundle_file_prevents_packaging_and_preserves_existing_archives(self):
        self.report()
        previous = self.seed_previous_outputs()
        self.write(self.binary / "_internal" / "settings.json", '{"fixture":true}')
        with self.packaging_context(), self.assertRaises((SystemExit, ValueError)):
            package_release.main()
        self.assert_outputs_unchanged(previous)

    def test_zip_write_failure_preserves_previous_packages_and_cleans_staging(self):
        self.report()
        previous = self.seed_previous_outputs()
        original_open = ZipFile.open

        def interrupted_open(archive, name, *args, **kwargs):
            filename = getattr(name, "filename", name)
            if str(archive.filename).endswith("-windows.zip") and str(filename).endswith("Dialog.qml"):
                raise OSError("Simulated archive write failure")
            return original_open(archive, name, *args, **kwargs)

        with self.packaging_context(), patch.object(ZipFile, "open", interrupted_open):
            with self.assertRaises(SystemExit):
                package_release.main()
        self.assert_outputs_unchanged(previous)
        self.assertEqual(list(self.destination.glob(".release-*")), [])

    def test_source_change_during_packaging_is_rejected_before_publication(self):
        self.report()
        previous = self.seed_previous_outputs()
        with self.packaging_context(), patch.object(
                package_release, "application_fingerprint", side_effect=["fixture-fingerprint", "changed"]):
            with self.assertRaises(SystemExit):
                package_release.main()
        self.assert_outputs_unchanged(previous)
        self.assertEqual(list(self.destination.glob(".release-*")), [])

    def test_runtime_change_between_archives_is_rejected_before_publication(self):
        self.report()
        previous = self.seed_previous_outputs()
        original_write_zip = package_release._write_zip

        def changing_bundle(target, *args, **kwargs):
            result = original_write_zip(target, *args, **kwargs)
            if target.name.endswith("-source.zip"):
                self.write(self.binary / "_internal" / "PySide6" / "Qt6Core.dll", "Changed during packaging")
            return result

        with self.packaging_context(), patch.object(package_release, "_write_zip", changing_bundle):
            with self.assertRaises(SystemExit):
                package_release.main()
        self.assert_outputs_unchanged(previous)
        self.assertEqual(list(self.destination.glob(".release-*")), [])

    def test_readme_change_after_source_zip_is_rejected_before_publication(self):
        self.report()
        previous = self.seed_previous_outputs()
        original_write_zip = package_release._write_zip

        def changing_sources(target, *args, **kwargs):
            result = original_write_zip(target, *args, **kwargs)
            if target.name.endswith("-source.zip"):
                self.write(self.root / "README.md", "Changed documentation during packaging")
            return result

        with self.packaging_context(), patch.object(package_release, "_write_zip", changing_sources):
            with self.assertRaises(SystemExit):
                package_release.main()
        self.assert_outputs_unchanged(previous)
        self.assertEqual(list(self.destination.glob(".release-*")), [])

    def test_transient_source_mutation_is_detected_in_the_written_zip(self):
        self.report()
        previous = self.seed_previous_outputs()
        readme = self.root / "README.md"
        original_readme = readme.read_bytes()
        original_write_zip = package_release._write_zip

        def changing_sources(target, *args, **kwargs):
            if not target.name.endswith("-source.zip"):
                return original_write_zip(target, *args, **kwargs)
            readme.write_bytes(b"Transient change that must not be published\n")
            try:
                return original_write_zip(target, *args, **kwargs)
            finally:
                readme.write_bytes(original_readme)

        with self.packaging_context(), patch.object(package_release, "_write_zip", changing_sources):
            with self.assertRaises(SystemExit):
                package_release.main()
        self.assertEqual(readme.read_bytes(), original_readme)
        self.assert_outputs_unchanged(previous)
        self.assertEqual(list(self.destination.glob(".release-*")), [])

    def test_failed_publication_restores_previous_archives_and_checksums(self):
        self.report()
        original_replace = Path.replace
        for failure_name in (self.outputs()[1].name, "SHA256SUMS.txt"):
            with self.subTest(failure_name=failure_name):
                previous = self.seed_previous_outputs()

                def interrupted_replace(path, target):
                    if path.parent.name.startswith(".release-") and path.name == failure_name:
                        raise OSError("Simulated publication failure")
                    return original_replace(path, target)

                with self.packaging_context(), patch.object(Path, "replace", interrupted_replace):
                    with self.assertRaises(SystemExit):
                        package_release.main()
                self.assert_outputs_unchanged(previous)
                self.assertEqual(list(self.destination.glob(".release-*")), [])

    def test_failed_first_publication_removes_partially_published_archives(self):
        self.report()
        original_replace = Path.replace

        def interrupted_replace(path, target):
            if path.parent.name.startswith(".release-") and path.name == "SHA256SUMS.txt":
                raise OSError("Simulated first publication failure")
            return original_replace(path, target)

        with self.packaging_context(), patch.object(Path, "replace", interrupted_replace):
            with self.assertRaises(SystemExit):
                package_release.main()
        self.assertTrue(all(not path.exists() for path in self.outputs()))
        self.assertEqual(list(self.destination.glob(".release-*")), [])

    def test_failed_restore_preserves_recovery_backups_and_restores_other_outputs(self):
        self.report()
        previous = self.seed_previous_outputs()
        source_zip, windows_zip, checksums = self.outputs()
        original_replace = Path.replace

        def interrupted_replace(path, target):
            target = Path(target)
            if path.parent.name.startswith(".release-") and path.name == "SHA256SUMS.txt":
                raise OSError("Simulated publication failure")
            if (any(part.startswith(".release-recovery-") for part in path.parts)
                    and target == windows_zip):
                raise OSError("Simulated rollback failure")
            return original_replace(path, target)

        with self.packaging_context(), patch.object(Path, "replace", interrupted_replace):
            with self.assertRaises(SystemExit) as rejected:
                package_release.main()
        self.assertEqual(source_zip.read_bytes(), previous[source_zip])
        self.assertEqual(checksums.read_bytes(), previous[checksums])
        recovery = list(self.destination.glob(".release-recovery-*"))
        self.assertEqual(len(recovery), 1)
        preserved_files = [path for path in recovery[0].rglob("*") if path.is_file()]
        self.assertTrue(any(path.read_bytes() == previous[windows_zip] for path in preserved_files))
        self.assertIn(str(recovery[0]), str(rejected.exception))
        self.assertEqual([path for path in self.destination.glob(".release-*") if path not in recovery], [])


if __name__ == "__main__":
    unittest.main()
