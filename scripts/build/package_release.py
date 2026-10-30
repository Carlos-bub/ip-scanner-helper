"""Package public sources and a Windows bundle whose complete contents were validated."""

import hashlib
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory, mkdtemp
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

if __package__:
    from .release_support import (
        ROOT, VERSION, BINARY, EXECUTABLE, DESTINATION, VALIDATION, VALIDATION_SCHEMA,
        SOURCE_ROOT_FILES, SOURCE_FOLDERS, SOURCE_SUFFIXES, application_fingerprint,
        bundle_manifest, public_release_file, release_files, sha256,
    )
else:
    from release_support import (
        ROOT, VERSION, BINARY, EXECUTABLE, DESTINATION, VALIDATION, VALIDATION_SCHEMA,
        SOURCE_ROOT_FILES, SOURCE_FOLDERS, SOURCE_SUFFIXES, application_fingerprint,
        bundle_manifest, public_release_file, release_files, sha256,
    )


def public_source_file(path):
    path = Path(path)
    if not public_release_file(path, ROOT):
        return False
    relative = path.absolute().relative_to(Path(ROOT).absolute())
    if len(relative.parts) == 1:
        return path.name in SOURCE_ROOT_FILES
    if relative.parts[0] not in SOURCE_FOLDERS:
        return False
    if any(part.lower().endswith((".egg-info", ".dist-info")) for part in relative.parts):
        return False
    return path.suffix.lower() in SOURCE_SUFFIXES or path.name == "qmldir"


def source_files(root):
    files = [root / name for name in SOURCE_ROOT_FILES
             if (root / name).is_file() and public_source_file(root / name)]
    for name in sorted(SOURCE_FOLDERS):
        folder = root / name
        if folder.is_dir():
            files.extend(path for path in release_files(folder, root=root, include=public_release_file)
                         if public_source_file(path))
    return sorted(files)


def _source_manifest():
    manifest = {}
    for path in source_files(ROOT):
        if not public_source_file(path):
            raise ValueError(f"Arquivo de fonte alterado durante a seleção: {path}")
        key = path.relative_to(ROOT).as_posix()
        manifest[key] = sha256(path)
    return manifest


def _validated_bundle():
    if not EXECUTABLE.is_file() or not VALIDATION.is_file():
        raise ValueError("Execute python scripts/build/build_windows.py antes de empacotar a versão.")
    with VALIDATION.open("rb") as stream:
        content = stream.read(16 * 1024 * 1024 + 1)
    if len(content) > 16 * 1024 * 1024:
        raise ValueError("Relatório de validação excede o limite permitido.")
    report = json.loads(content)
    fingerprint = application_fingerprint()
    if (not isinstance(report, dict) or report.get("schema") != VALIDATION_SCHEMA
            or report.get("version") != VERSION or report.get("self_check") != "passed"
            or report.get("windows_helper") != "passed"
            or report.get("application_fingerprint") != fingerprint
            or report.get("executable_sha256") != sha256(EXECUTABLE)
            or not isinstance(report.get("bundle_files"), dict)):
        raise ValueError("Build desatualizado ou sem validação completa. Gere e valide novamente.")
    manifest = bundle_manifest(BINARY)
    if report["bundle_files"] != manifest:
        raise ValueError("Os arquivos do aplicativo mudaram após a validação. Gere o build novamente.")
    return fingerprint, manifest


def _write_zip(target, files, base, prefix, expected=None):
    with ZipFile(target, "w", ZIP_DEFLATED) as archive:
        for path in files:
            if not public_release_file(path, base):
                raise ValueError(f"Arquivo privado ou link durante o empacotamento: {path}")
            relative = path.relative_to(base).as_posix()
            info = ZipInfo.from_file(path, f"{prefix}/{relative}", strict_timestamps=False)
            info.compress_type = ZIP_DEFLATED
            digest = hashlib.sha256()
            with path.open("rb") as stream, archive.open(info, "w", force_zip64=True) as output:
                while chunk := stream.read(1024 * 1024):
                    digest.update(chunk)
                    output.write(chunk)
            if expected is not None and digest.hexdigest() != expected[relative]:
                raise ValueError(f"Arquivo alterado durante o empacotamento: {relative}")


def _publish(staged, destination):
    backups = {}
    published = []
    recovery = None
    try:
        for path in staged:
            target = destination / path.name
            if target.exists():
                if recovery is None:
                    recovery = Path(mkdtemp(prefix=".release-recovery-", dir=destination))
                backup = recovery / path.name
                shutil.copy2(target, backup)
                backups[target] = backup
        for path in staged:
            target = destination / path.name
            path.replace(target)
            published.append(target)
    except OSError as error:
        failures = []
        for target in reversed(published):
            try:
                if target in backups:
                    backups[target].replace(target)
                else:
                    target.unlink(missing_ok=True)
            except OSError as restore_error:
                failures.append(f"{target.name}: {restore_error}")
        if failures:
            raise OSError(f"Falha na publicação e restauração: {'; '.join(failures)}. "
                          f"Cópias anteriores preservadas em {recovery}") from error
        if recovery is not None:
            for path in recovery.iterdir():
                path.unlink()
            recovery.rmdir()
        raise
    if recovery is not None:
        for path in recovery.iterdir():
            path.unlink()
        recovery.rmdir()


def main():
    try:
        fingerprint, manifest = _validated_bundle()
        sources = _source_manifest()
        DESTINATION.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix=".release-", dir=DESTINATION) as directory:
            temporary = Path(directory)
            source_zip = temporary / f"IP_Scanner_Helper-{VERSION}-source.zip"
            binary_zip = temporary / f"IP_Scanner_Helper-{VERSION}-windows.zip"
            _write_zip(source_zip, [ROOT / key for key in sources], ROOT,
                       "IP_Scanner_Helper-source", sources)
            _write_zip(binary_zip, [BINARY / key for key in manifest], BINARY,
                       "IP_Scanner_Helper", manifest)
            if (application_fingerprint() != fingerprint or bundle_manifest(BINARY) != manifest
                    or _source_manifest() != sources):
                raise ValueError("Fontes ou aplicativo mudaram durante o empacotamento.")
            checksums = temporary / "SHA256SUMS.txt"
            checksums.write_text("".join(f"{sha256(path)}  {path.name}\n"
                                         for path in (source_zip, binary_zip)), encoding="ascii")
            _publish([source_zip, binary_zip, checksums], DESTINATION)
        for name in (source_zip.name, binary_zip.name):
            path = DESTINATION / name
            print(f"{path.name}: {path.stat().st_size / 1024 / 1024:.1f} MB")
    except (OSError, ValueError, TypeError, RecursionError) as error:
        raise SystemExit(f"Não foi possível empacotar a versão: {error}") from None


if __name__ == "__main__":
    main()
