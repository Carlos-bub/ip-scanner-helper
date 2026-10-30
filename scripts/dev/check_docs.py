"""Check local links in public Markdown without network requests."""

from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]


def check_links(root=ROOT):
    root = Path(root).resolve()
    broken, checked = [], 0
    for path in [*root.glob("*.md"), *(root / "docs").rglob("*.md")]:
        relative = path.relative_to(root)
        if relative.parts[:2] == ("docs", "internal"):
            continue
        text = path.read_text(encoding="utf-8")
        for match in re.finditer(r"\]\(([^)\n]+)\)", text):
            raw = match.group(1).strip()
            target = raw[1:raw.index(">")] if raw.startswith("<") and ">" in raw else raw.split()[0]
            parts = urlsplit(target)
            if parts.scheme and parts.scheme != "file" or parts.netloc:
                continue
            if not parts.path:
                continue
            checked += 1
            destination = (path.parent / unquote(parts.path)).resolve()
            if (parts.scheme == "file" or not destination.is_relative_to(root)
                    or not destination.exists()
                    or destination.relative_to(root).parts[:2] == ("docs", "internal")):
                broken.append((relative.as_posix(), text.count("\n", 0, match.start()) + 1, target))
    return checked, broken


def main():
    checked, broken = check_links()
    for path, line, target in broken:
        print(f"{path}:{line}: invalid local link: {target}")
    print(f"Public documentation: {checked} local links, {len(broken)} broken.")
    return bool(broken)


if __name__ == "__main__":
    raise SystemExit(main())
