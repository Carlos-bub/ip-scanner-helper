"""Build and self-check a versioned Windows bundle using pyproject metadata."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

if __package__:
    from .release_support import (ROOT, VERSION, BUILD, DESTINATION, EXECUTABLE,
                                 SPEC, VALIDATION, VALIDATION_SCHEMA, application_fingerprint,
                                 bundle_manifest, verify_bundle_resources, write_bundle_readme, sha256)
else:
    from release_support import (ROOT, VERSION, BUILD, DESTINATION, EXECUTABLE,
                                 SPEC, VALIDATION, VALIDATION_SCHEMA, application_fingerprint,
                                 bundle_manifest, verify_bundle_resources, write_bundle_readme, sha256)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clean", action="store_true", help="Rebuild PyInstaller analysis cache")
    args = parser.parse_args()
    if os.name != "nt":
        raise SystemExit("O build Windows precisa ser gerado no Windows.")
    BUILD.mkdir(parents=True, exist_ok=True)
    VALIDATION.unlink(missing_ok=True)
    fingerprint = application_fingerprint()
    command = [sys.executable, "-m", "PyInstaller", "--noconfirm",
               "--distpath", str(DESTINATION / VERSION), "--workpath", str(BUILD)]
    if args.clean:
        command.append("--clean")
    subprocess.run([*command, str(SPEC)], cwd=ROOT, check=True)
    subprocess.run([str(EXECUTABLE), "--self-check", "--log-dir", str(BUILD / "validation")],
                   cwd=BUILD, check=True, timeout=30, creationflags=subprocess.CREATE_NO_WINDOW)
    with tempfile.TemporaryDirectory(prefix="scanner-helper-check-") as directory:
        helper = subprocess.run([str(EXECUTABLE), "--windows-helper"],
                                input=b'{"action":"protocol_self_check","ip":"192.0.2.2"}',
                                capture_output=True, timeout=15, cwd=directory,
                                env=dict(os.environ, LOCALAPPDATA=directory), creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            response = json.loads(helper.stdout)
        except ValueError:
            raise SystemExit("O auxiliar Windows não respondeu pelo protocolo JSON.") from None
        if helper.returncode or not isinstance(response, dict) or not response.get("error"):
            raise SystemExit("O auxiliar Windows não recusou a operação de teste.")
        if any(Path(directory).iterdir()):
            raise SystemExit("O auxiliar Windows criou arquivos pessoais durante a autoverificação.")
    write_bundle_readme(EXECUTABLE.parent, VERSION)
    verify_bundle_resources(EXECUTABLE.parent)
    manifest = bundle_manifest(EXECUTABLE.parent)
    if application_fingerprint() != fingerprint:
        raise SystemExit("As fontes mudaram durante o build. Gere novamente antes de empacotar.")
    VALIDATION.write_text(json.dumps({
        "schema": VALIDATION_SCHEMA, "version": VERSION, "self_check": "passed", "windows_helper": "passed",
        "validated_at": datetime.now(timezone.utc).isoformat(),
        "application_fingerprint": fingerprint, "executable_sha256": sha256(EXECUTABLE),
        "bundle_files": manifest,
    }, indent=2) + "\n", encoding="utf-8")
    print(f"Build {VERSION} e autoverificação aprovados: {EXECUTABLE}")


if __name__ == "__main__":
    main()
