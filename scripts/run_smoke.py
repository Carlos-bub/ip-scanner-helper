"""Run the existing functional checks with isolated processes and saved logs.

No distribution is built. Desktop checks use synthetic network/Windows services
and temporary stores; the offline topology check uses a local browser.
"""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
CHECKS = ("unit", "startup", "ui", "menus", "recognition", "operations", "preferences", "navigation",
          "vault", "schedule", "topology", "l2", "history", "database", "environments", "bulk_categories")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checks", nargs="*", help="Checks to run; default: all")
    args = parser.parse_args()
    selected = args.checks or CHECKS
    if any(name not in CHECKS for name in selected):
        parser.error("Available checks: " + ", ".join(CHECKS))
    output = ROOT / "build" / "functionality"
    output.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
    results = []
    for name in selected:
        command = [sys.executable, "-B"]
        if name == "unit":
            command += ["-m", "unittest", "discover", "-s", "tests", "-q"]
        elif name == "startup":
            command += ["-m", "ip_scanner_helper", "--self-check", "--screenshot", str(output / "startup.png")]
        else:
            command += ["-m", f"tests.smoke.smoke_{name}"]
        started = time.monotonic()
        log = output / f"{name}.log"
        try:
            with log.open("w", encoding="utf-8") as stream:
                process = subprocess.run(command, cwd=ROOT, env=env, stdout=stream,
                                         stderr=subprocess.STDOUT, timeout=180)
            passed = process.returncode == 0
        except subprocess.TimeoutExpired:
            passed = False
            with log.open("a", encoding="utf-8") as stream:
                stream.write("\nFunctional check exceeded 180 seconds.\n")
        seconds = round(time.monotonic() - started, 2)
        results.append(dict(check=name, passed=passed, seconds=seconds, log=str(log)))
        print(f"{'PASS' if passed else 'FAIL'} {name}: {seconds}s ({log.relative_to(ROOT)})", flush=True)
        if not passed:
            print(log.read_text(encoding="utf-8")[-6000:], flush=True)
    (output / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    return 0 if all(result["passed"] for result in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
