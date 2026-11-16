from __future__ import annotations

import os
import signal
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

from amazon_import_service import (
    AI_LISTING_POLL_SECONDS,
    claim_ai_listing_task,
    create_pending_ai_listing_tasks,
    fail_ai_listing_task,
    process_ai_listing_task,
    verify_online_schema,
)

LOCK_FILE = Path(__file__).with_name(".amazon_ai_worker.lock")
RUNNING = True
WORKER_LOCK = None


def log(message: str) -> None:
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{stamp}] {message}", flush=True)


def handle_signal(_signum, _frame):
    global RUNNING
    RUNNING = False


def acquire_worker_lock() -> bool:
    global WORKER_LOCK
    lock_file = LOCK_FILE.open("a+", encoding="utf-8")
    try:
        lock_file.seek(0, os.SEEK_END)
        if lock_file.tell() == 0:
            lock_file.write(" ")
            lock_file.flush()
        lock_file.seek(0)
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(lock_file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        lock_file.close()
        return False
    lock_file.seek(0)
    lock_file.truncate()
    lock_file.write(str(os.getpid()))
    lock_file.flush()
    WORKER_LOCK = lock_file
    return True


def main() -> int:
    if not acquire_worker_lock():
        log("another AI listing worker is already running")
        return 0
    verify_online_schema()
    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)
    log("AI listing worker started")
    while RUNNING:
        task = None
        try:
            created = create_pending_ai_listing_tasks()
            if created:
                log(f"queued {created} AI listing task(s)")
            task = claim_ai_listing_task()
            if task:
                log(f"processing task {task['id']} for product {task['product_id']}")
                process_ai_listing_task(task)
                log(f"finished task {task['id']}")
            else:
                time.sleep(AI_LISTING_POLL_SECONDS)
        except Exception as exc:
            traceback.print_exc()
            if task:
                fail_ai_listing_task(task["id"], f"{type(exc).__name__}: {exc}")
            else:
                time.sleep(AI_LISTING_POLL_SECONDS)
    log("AI listing worker stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
