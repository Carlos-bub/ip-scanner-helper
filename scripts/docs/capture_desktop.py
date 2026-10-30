"""Capture the Qt interface using isolated, synthetic smoke-test fixtures."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
SCENARIOS = {
    "inventory": "qt_smoke",
    "navigation": "smoke_navigation",
    "identification": "smoke_recognition",
    "windows": "smoke_operations",
    "history": "smoke_history",
    "database": "smoke_database",
    "collection": "smoke_preferences",
    "credentials": "smoke_vault",
    "schedule": "smoke_schedule",
    "l2": "smoke_l2",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenarios", nargs="*", help="Optional scenario names: " + ", ".join(SCENARIOS))
    args = parser.parse_args()
    selected = args.scenarios or list(SCENARIOS)
    unknown = set(selected) - SCENARIOS.keys()
    if unknown:
        parser.error("Unknown scenarios: " + ", ".join(sorted(unknown)))
    output = ROOT / "docs" / "assets" / "screenshots"
    output.mkdir(parents=True, exist_ok=True)
    environment = dict(os.environ, PYTHONIOENCODING="utf-8")
    for name in dict.fromkeys(selected):
        print(f"Capturing {name}...", flush=True)
        subprocess.run(
            [sys.executable, "-B", "-m", f"tests.smoke.{SCENARIOS[name]}", "--capture"],
            cwd=ROOT, env=environment, check=True, timeout=180,
        )
    print("Screenshots saved to docs/assets/screenshots/", flush=True)

if __name__ == "__main__":
    main()
