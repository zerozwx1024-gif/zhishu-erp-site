import signal
import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections

from core.audit import cleanup_processed_audit_outbox, flush_audit_outbox
from core.login_security import cleanup_login_rate_limits


class Command(BaseCommand):
    help = "Continuously deliver transactional audit outbox events"

    def add_arguments(self, parser):
        parser.add_argument("--poll-seconds", type=float, default=2.0)
        parser.add_argument(
            "--once",
            action="store_true",
            help="Deliver one batch and exit",
        )

    def handle(self, *args, **options):
        if options["once"]:
            delivered = flush_audit_outbox()
            cleanup_processed_audit_outbox()
            cleanup_login_rate_limits()
            self.stdout.write(self.style.SUCCESS(f"Delivered {delivered} events"))
            return

        running = True

        def stop(_signum, _frame):
            nonlocal running
            running = False

        signal.signal(signal.SIGINT, stop)
        signal.signal(signal.SIGTERM, stop)

        self.stdout.write("Audit outbox relay started")
        last_cleanup = 0.0
        while running:
            close_old_connections()
            try:
                delivered = flush_audit_outbox()
                if delivered:
                    self.stdout.write(f"Delivered {delivered} audit events")
                now = time.monotonic()
                if now - last_cleanup >= 3600:
                    cleanup_processed_audit_outbox()
                    cleanup_login_rate_limits()
                    last_cleanup = now
            except Exception as exc:
                self.stderr.write(
                    self.style.ERROR(
                        f"Audit relay error: {type(exc).__name__}: {exc}"
                    )
                )
            time.sleep(max(0.2, options["poll_seconds"]))
        self.stdout.write("Audit outbox relay stopped")
