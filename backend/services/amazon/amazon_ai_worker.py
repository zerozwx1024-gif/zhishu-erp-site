from __future__ import annotations

import hashlib
import os
import signal
import socket
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path
from threading import Event, Thread

from amazon_import_service import (
    AI_LISTING_POLL_SECONDS,
    claim_ai_listing_task,
    claim_ai_listing_review_task,
    create_pending_ai_listing_tasks,
    fail_ai_listing_task,
    fail_ai_listing_review_task,
    get_ai_runtime_config,
    process_ai_listing_task,
    process_ai_listing_review_task,
    publish_pending_ai_listing_tasks,
    verify_online_schema,
)
from amazon_ai_coordinator import (
    RedisCoordinatorUnavailable,
    get_ai_task_coordinator,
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


def key_tag(api_key: str) -> str:
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()[:12]


class KeyWorker:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.tag = key_tag(api_key)
        self.consumer_name = (
            f"{socket.gethostname()}-{self.tag}"
        )
        self.stop_event = Event()
        self.thread = Thread(
            target=self.run,
            name=f"ai-key-worker-{self.tag}",
            daemon=True,
        )

    def start(self) -> None:
        self.thread.start()

    def request_stop(self) -> None:
        self.stop_event.set()

    def join(self, timeout: float | None = None) -> None:
        self.thread.join(timeout)

    def run(self) -> None:
        log(f"key worker {self.tag} started")
        coordinator = get_ai_task_coordinator()
        fallback_logged = False
        while RUNNING and not self.stop_event.is_set():
            task = None
            lease = None
            use_stream = False
            try:
                if coordinator.enabled:
                    try:
                        lease = coordinator.acquire_key_lease(self.tag)
                    except RedisCoordinatorUnavailable as exc:
                        if coordinator.required:
                            log(
                                f"key worker {self.tag} waiting for Redis "
                                f"lease: {exc}"
                            )
                            self.stop_event.wait(AI_LISTING_POLL_SECONDS)
                            continue
                        if not fallback_logged:
                            log(
                                f"key worker {self.tag} Redis unavailable; "
                                "using MySQL dispatch fallback"
                            )
                            fallback_logged = True
                    else:
                        if lease is None:
                            self.stop_event.wait(AI_LISTING_POLL_SECONDS)
                            continue
                        use_stream = True

                if use_stream:
                    try:
                        stream_task = coordinator.read_task(
                            self.consumer_name
                        )
                    except RedisCoordinatorUnavailable as exc:
                        if coordinator.required:
                            log(
                                f"key worker {self.tag} Redis stream read "
                                f"failed: {exc}"
                            )
                            self.stop_event.wait(AI_LISTING_POLL_SECONDS)
                            continue
                        log(
                            f"key worker {self.tag} Redis stream unavailable; "
                            "using MySQL dispatch with the held key lease"
                        )
                        use_stream = False
                    else:
                        if not stream_task:
                            self.stop_event.wait(AI_LISTING_POLL_SECONDS)
                            continue
                        task_id, message_id = stream_task
                        coordinator.discard_message(message_id)
                        task = claim_ai_listing_task(task_id=task_id)
                        if not task:
                            log(
                                f"key worker {self.tag} skipped task "
                                f"{task_id}; it is no longer pending"
                            )
                            self.stop_event.wait(0.2)
                            continue

                if not use_stream and not task:
                    task = claim_ai_listing_task()
                    if not task:
                        self.stop_event.wait(AI_LISTING_POLL_SECONDS)
                        continue
                log(
                    f"key worker {self.tag} processing task {task['id']} "
                    f"for product {task['product_id']}"
                )
                process_ai_listing_task(
                    task,
                    api_key_override=self.api_key,
                )
                log(
                    f"key worker {self.tag} finished task {task['id']} "
                    f"for product {task['product_id']}"
                )
            except Exception as exc:
                traceback.print_exc()
                if task:
                    fail_ai_listing_task(
                        task["id"],
                        f"{type(exc).__name__}: {exc}",
                    )
                else:
                    self.stop_event.wait(AI_LISTING_POLL_SECONDS)
            finally:
                if lease is not None:
                    lease.release()
        log(f"key worker {self.tag} stopped")


class ListingReviewWorker:
    def __init__(self):
        self.stop_event = Event()
        self.thread = Thread(
            target=self.run,
            name="ai-listing-review-worker",
            daemon=True,
        )

    def start(self) -> None:
        self.thread.start()

    def request_stop(self) -> None:
        self.stop_event.set()

    def join(self, timeout: float | None = None) -> None:
        self.thread.join(timeout)

    def run(self) -> None:
        log("Listing review worker started")
        while RUNNING and not self.stop_event.is_set():
            task = None
            try:
                config = get_ai_runtime_config("review")
                api_keys = [
                    str(item or "").strip()
                    for item in config.get("api_keys") or []
                    if str(item or "").strip()
                ]
                if not api_keys:
                    self.stop_event.wait(AI_LISTING_POLL_SECONDS)
                    continue
                task = claim_ai_listing_review_task()
                if not task:
                    self.stop_event.wait(AI_LISTING_POLL_SECONDS)
                    continue
                log(
                    f"Listing review worker processing task {task['id']} "
                    f"for product {task['product_id']}"
                )
                process_ai_listing_review_task(task)
                log(
                    f"Listing review worker finished task {task['id']} "
                    f"for product {task['product_id']}"
                )
            except Exception as exc:
                traceback.print_exc()
                if task:
                    fail_ai_listing_review_task(
                        task["id"],
                        f"{type(exc).__name__}: {exc}",
                    )
                else:
                    self.stop_event.wait(AI_LISTING_POLL_SECONDS)
        log("Listing review worker stopped")


def main() -> int:
    if not acquire_worker_lock():
        log("another AI listing worker is already running")
        return 0
    verify_online_schema()
    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)
    log("AI listing worker started")
    review_worker = ListingReviewWorker()
    review_worker.start()
    coordinator = get_ai_task_coordinator()
    log(f"AI listing dispatch mode={coordinator.describe_mode()}")
    workers: dict[str, KeyWorker] = {}
    last_key_set: tuple[str, ...] | None = None
    next_reconcile_at = 0.0
    try:
        while RUNNING:
            try:
                created = create_pending_ai_listing_tasks()
                if created:
                    log(f"queued {created} AI listing task(s)")
                if (
                    coordinator.enabled
                    and time.monotonic() >= next_reconcile_at
                ):
                    publish_pending_ai_listing_tasks()
                    next_reconcile_at = (
                        time.monotonic()
                        + coordinator.reconcile_interval_seconds
                    )
                config = get_ai_runtime_config()
                api_keys = [
                    str(item or "").strip()
                    for item in config.get("api_keys") or []
                    if str(item or "").strip()
                ]
                desired = {
                    key_tag(api_key): api_key
                    for api_key in api_keys
                }

                for tag, worker in list(workers.items()):
                    if not worker.thread.is_alive():
                        workers.pop(tag, None)
                    elif tag not in desired:
                        worker.request_stop()

                for tag, api_key in desired.items():
                    if tag not in workers:
                        worker = KeyWorker(api_key)
                        workers[tag] = worker
                        worker.start()

                current_key_set = tuple(desired)
                if current_key_set != last_key_set:
                    log(
                        "active key workers="
                        f"{len(workers)} key_tags={','.join(current_key_set) or 'none'}"
                    )
                    last_key_set = current_key_set
            except Exception:
                traceback.print_exc()
            time.sleep(AI_LISTING_POLL_SECONDS)
    finally:
        review_worker.request_stop()
        review_worker.join(timeout=AI_LISTING_POLL_SECONDS + 2)
        for worker in workers.values():
            worker.request_stop()
        for worker in workers.values():
            worker.join(timeout=AI_LISTING_POLL_SECONDS + 2)
    log("AI listing worker stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
