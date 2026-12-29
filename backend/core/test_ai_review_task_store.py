from django.test import SimpleTestCase

from services.amazon import amazon_ai_task_store


class AiReviewTaskStoreTests(SimpleTestCase):
    class FakeCursor:
        def __init__(self):
            self.calls = []
            self.rowcount = 1

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def execute(self, sql, params=None):
            self.calls.append((sql, params))

        def fetchone(self):
            return {"product_id": 17}

    class FakeConnection:
        def __init__(self):
            self.cursor_instance = AiReviewTaskStoreTests.FakeCursor()

        def cursor(self):
            return self.cursor_instance

        def commit(self):
            return None

        def rollback(self):
            return None

        def close(self):
            return None

    def test_generation_completion_enqueues_review_once(self):
        connection = self.FakeConnection()

        amazon_ai_task_store.finish_ai_listing_task(
            lambda: connection,
            41,
            {"ok": True},
            [{"index": 1, "title": "Generated title"}],
        )

        statements = [sql for sql, _params in connection.cursor_instance.calls]
        generation_update = next(
            sql
            for sql in statements
            if "UPDATE erp_amazon_listing_generation" in sql
        )
        product_update = next(
            sql
            for sql in statements
            if "UPDATE erp_amazon_product" in sql
        )
        self.assertIn("review_status='pending'", generation_update)
        self.assertIn("review_attempts=0", generation_update)
        self.assertIn("ai_listing_review_status='pending'", product_update)
        self.assertIn("ai_listing_review_json=NULL", product_update)
