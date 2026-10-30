"""Optional developer helper: render the fictitious HTML example with local Edge."""

from pathlib import Path
import argparse
import json
import os
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "docs/assets/topology/demo-map.png")
    args = parser.parse_args()
    candidates = [Path(os.environ.get("PROGRAMFILES(X86)", "C:/Program Files (x86)")),
                  Path(os.environ.get("PROGRAMFILES", "C:/Program Files"))]
    edge = next((base / "Microsoft/Edge/Application/msedge.exe" for base in candidates
                 if (base / "Microsoft/Edge/Application/msedge.exe").exists()), None)
    if edge is None:
        raise SystemExit("Microsoft Edge não encontrado. Abra docs/demos/demo-topology.html manualmente.")
    profile = ROOT / "build" / "edge-demo-profile"
    profile.mkdir(parents=True, exist_ok=True)
    screenshot = args.output.resolve()
    screenshot.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run([
        str(edge), "--headless", "--disable-gpu", "--no-first-run", "--disable-background-networking",
        f"--user-data-dir={profile}", f"--screenshot={screenshot}", "--window-size=1440,1000",
        "--virtual-time-budget=1200", "--dump-dom", (ROOT / "docs/demos/demo-topology.html").as_uri(),
    ], capture_output=True, timeout=30)
    dom = result.stdout.decode("utf-8", errors="replace")
    data = re.search(r'<script id="graph-data" type="application/json">(.*?)</script>', dom, re.DOTALL)
    if (result.returncode != 0 or not screenshot.exists() or not data
            or len(json.loads(data.group(1))["nodes"]) != 6 or not re.search(r'class="[^"]*\btree-card\b', dom)):
        raise SystemExit("Falha ao renderizar o mapa; confira o HTML e a instalação do Edge.")
    print(f"Mapa renderizado: 6 equipamentos fictícios; screenshot em {screenshot}.")


if __name__ == "__main__":
    main()
