"""Shared paths and provenance checks for local Windows release tooling."""

import hashlib
import os
from pathlib import Path
import re
import tomllib

ROOT = Path(__file__).resolve().parents[2]
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
PACKAGE = ROOT / "src" / "ip_scanner_helper"
SPEC = ROOT / "packaging" / "windows" / "IP_Scanner_Helper.spec"
BUILD = ROOT / "build" / "windows" / VERSION
DESTINATION = ROOT / "dist" / "portfolio"
BINARY = DESTINATION / VERSION / "IP_Scanner_Helper"
EXECUTABLE = BINARY / "IP_Scanner_Helper.exe"
VALIDATION = BUILD / "validated-build.json"
VALIDATION_SCHEMA = 2

SOURCE_ROOT_FILES = frozenset({
    "README.md", "CHANGELOG.md", "pyproject.toml", ".gitignore", ".editorconfig",
    ".gitattributes", "CONTRIBUTING.md", "THIRD_PARTY_NOTICES.md", "LICENSE",
})
SOURCE_FOLDERS = frozenset({"src", "tests", "scripts", "packaging", "docs", ".github"})
SOURCE_SUFFIXES = frozenset({
    ".py", ".qml", ".js", ".mjs", ".json", ".html", ".png", ".ico", ".svg",
    ".csv", ".xml", ".drawio", ".dot", ".md", ".txt", ".spec", ".toml",
    ".cmd", ".ps1", ".bat", ".yaml", ".yml",
})
_LOCAL_DIRECTORIES = frozenset({
    ".git", ".venv", "venv", "__pycache__", ".backups", ".pytest_cache", ".cache",
    ".mypy_cache", ".ruff_cache", ".tox", ".nox", ".idea", ".vscode", "htmlcov",
    "exports", "logs", ".agents", ".codex", ".claude", ".cursor", ".continue",
    ".cline", ".windsurf", ".clinerules", ".windsurfrules",
})
_LOCAL_FILES = frozenset({
    "settings.json", "credentials.json", "secrets.json", ".coverage", "thumbs.db",
    "desktop.ini", ".ds_store", "agents.md", "agents.override.md", "claude.md",
    "claude.local.md", "codex.md", "gemini.md",
})


def _is_link(path):
    if path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction()):
        return True
    attributes = getattr(path.lstat(), "st_file_attributes", 0) if path.exists() else 0
    return bool(attributes & 0x400) if os.name == "nt" else False


def public_release_file(path, root):
    """Reject local data and links without excluding legitimate Qt runtime files."""
    root = Path(root).absolute()
    path = Path(path).absolute()
    try:
        relative = path.relative_to(root)
    except ValueError:
        return False
    if not relative.parts or ".." in relative.parts:
        return False
    candidate = path
    while candidate != root:
        if _is_link(candidate):
            return False
        candidate = candidate.parent
    parts = tuple(part.lower() for part in relative.parts)
    if any(part in _LOCAL_DIRECTORIES or part.startswith(".aider") for part in parts):
        return False
    if parts[:2] in (("docs", "internal"), ("docs", "melhorias")):
        return False
    if len(parts) > 1 and parts[0] == ".github" and parts[1] in {
        "copilot-instructions.md", "instructions", "agents", "prompts", "skills",
    }:
        return False
    name = parts[-1]
    if name in _LOCAL_FILES or name == ".env" or name.startswith(".env.") or name.endswith(".env"):
        return False
    if ".vault" in name or re.search(r"\.(?:db|db3|sqlite\d*)(?:$|[-.])", name):
        return False
    if re.search(r"\.(?:log|pcap|pcapng|cap)(?:$|[.-])", name):
        return False
    if re.search(r"\.(?:tmp|temp|bak|swp|swo|old)(?:$|[.-])", name) or name.endswith("~"):
        return False
    return path.suffix.lower() not in {".pyc", ".pyo", ".key", ".pfx", ".p12"}


def release_files(folder, *, root=None, include=None):
    """Walk files without following directory links or junctions."""
    folder = Path(folder)
    pending = [folder]
    while pending:
        directory = pending.pop()
        if _is_link(directory):
            raise ValueError(f"Link não permitido na distribuição: {directory}")
        for path in sorted(directory.iterdir()):
            if include is not None and not include(path, root):
                continue
            if _is_link(path):
                raise ValueError(f"Link não permitido na distribuição: {path}")
            if path.is_dir():
                pending.append(path)
            elif path.is_file():
                yield path
            else:
                raise ValueError(f"Arquivo não regular na distribuição: {path}")


def bundle_manifest(binary):
    """Hash the complete distributable folder; unexpected/private files are errors."""
    binary = Path(binary)
    if not binary.is_dir():
        raise ValueError("Pasta do aplicativo não encontrada.")
    manifest = {}
    folded = set()
    for path in release_files(binary):
        relative = path.relative_to(binary)
        if (not public_release_file(path, binary)
                or (relative.parts[0] != "_internal" and relative.as_posix() not in {
                    "IP_Scanner_Helper.exe", "LEIA-ME.txt",
                })):
            raise ValueError(f"Arquivo privado ou inesperado no aplicativo: {relative.as_posix()}")
        key = relative.as_posix()
        if key.casefold() in folded:
            raise ValueError(f"Caminho duplicado no aplicativo: {key}")
        folded.add(key.casefold())
        manifest[key] = sha256(path)
    if (not {"IP_Scanner_Helper.exe", "LEIA-ME.txt"}.issubset(manifest)
            or not any(key.startswith("_internal/") for key in manifest)):
        raise ValueError("Aplicativo incompleto: executável, instruções e _internal são obrigatórios.")
    return dict(sorted(manifest.items()))


def write_bundle_readme(binary, version):
    (Path(binary) / "LEIA-ME.txt").write_text(
        f"IP Scanner Helper {version}\n\n"
        "Extraia e mantenha esta pasta inteira, incluindo _internal.\n"
        "Abra IP_Scanner_Helper.exe para usar o inventário de rede.\n"
        "Demonstração sem sondagens: IP_Scanner_Helper.exe --demo\n"
        "Autoverificação: IP_Scanner_Helper.exe --self-check\n"
        "Logs: %LOCALAPPDATA%\\IPScannerHelper\\scanner.log\n"
        "Preferências: %LOCALAPPDATA%\\IPScannerHelper\\settings.json\n"
        "Licença do projeto e avisos de terceiros: _internal/licenses e _internal/THIRD_PARTY_NOTICES.md\n",
        encoding="utf-8",
    )


def verify_bundle_resources(binary, root=ROOT):
    """Check the external resources and license texts copied by the Windows spec."""
    root, binary = Path(root), Path(binary)
    package = root / "src" / "ip_scanner_helper"
    pairs = [(root / "THIRD_PARTY_NOTICES.md", binary / "_internal" / "THIRD_PARTY_NOTICES.md")]
    if (root / "LICENSE").is_file():
        pairs.append((root / "LICENSE", binary / "_internal" / "licenses" / "LICENSE"))
    for source, target in (
        (root / "docs" / "licenses", binary / "_internal" / "licenses"),
        (package / "presentation" / "assets", binary / "_internal/ip_scanner_helper/presentation/assets"),
        (package / "presentation" / "qml", binary / "_internal/ip_scanner_helper/presentation/qml"),
        (package / "resources" / "templates", binary / "_internal/ip_scanner_helper/resources/templates"),
    ):
        if source.is_dir():
            pairs.extend((path, target / path.relative_to(source))
                         for path in release_files(source, root=root, include=public_release_file))
    for name in ("demo_inventory.json", "demo_topology.json", "master_oui.json"):
        source = package / "resources" / name
        if source.is_file():
            pairs.append((source, binary / "_internal" / "ip_scanner_helper" / "resources" / name))
    for source, target in pairs:
        if (not public_release_file(target, binary) or not target.is_file()
                or sha256(source) != sha256(target)):
            raise ValueError(f"Recurso ausente ou diferente das fontes: {target.relative_to(binary).as_posix()}")


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def application_fingerprint(root=ROOT):
    """Hash runtime inputs, build tooling, notices and shipped licenses."""
    root = Path(root)
    paths = [root / "pyproject.toml", root / "THIRD_PARTY_NOTICES.md"]
    if (root / "LICENSE").is_file():
        paths.append(root / "LICENSE")
    for folder in (root / "src" / "ip_scanner_helper", root / "packaging",
                   root / "scripts" / "build", root / "docs" / "licenses"):
        if folder.is_dir():
            paths.extend(release_files(folder, root=root, include=public_release_file))
    digest = hashlib.sha256()
    for path in sorted(paths):
        digest.update(path.relative_to(root).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes().replace(b"\r\n", b"\n")
                      if path.suffix in {".py", ".spec", ".toml", ".qml", ".html", ".json", ".js", ".md", ".txt"}
                      or path.name == "LICENSE"
                      else path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()
