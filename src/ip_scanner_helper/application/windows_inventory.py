"""Optional Windows enrichment, separately budgeted from network discovery."""

from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
import time


def query_users(client, targets, cancelled, *, budget=60):
    targets = iter(targets)
    results, errors, submitted = {}, {}, 0
    deadline = time.monotonic() + budget
    with ThreadPoolExecutor(max_workers=2, thread_name_prefix="windows-users") as executor:
        pending = {}
        def fill():
            nonlocal submitted
            while len(pending) < 2 and not cancelled.is_set() and time.monotonic() < deadline:
                ip = next(targets, None)
                if ip is None:
                    break
                pending[executor.submit(client.request, {"action": "users", "ip": ip}, cancelled)] = ip
                submitted += 1
        fill()
        while pending:
            if time.monotonic() >= deadline:
                cancelled.set()
            done, _ = wait(pending, timeout=.05, return_when=FIRST_COMPLETED)
            for future in done:
                ip = pending.pop(future)
                try:
                    results[ip] = future.result()
                except (ValueError, OSError) as exc:
                    errors[ip] = str(exc)
            if not cancelled.is_set():
                fill()
    return {"results": results, "errors": errors, "submitted": submitted,
            "limited": cancelled.is_set() or time.monotonic() >= deadline}
