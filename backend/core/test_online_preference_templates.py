"""Characterization of account-scoped online preference template storage."""

from django.test import override_settings
from rest_framework.test import APITestCase

from .models import Account, OnlinePreferenceTemplate


@override_settings(
    SECRET_KEY="online-template-test-key",
    PASSWORD_ENCRYPTION_KEY="online-template-encryption-key",
)
class OnlinePreferenceTemplateApiTests(APITestCase):
    URL = "/api/column-templates/"

    def setUp(self):
        self.account = self._account("template-owner")
        self.other = self._account("other-owner")
        self.client.force_authenticate(self.account)

    @staticmethod
    def _account(username):
        account = Account(username=username)
        account.set_password("StrongPass123!")
        account.save()
        return account

    def _payload(self, **overrides):
        return {
            "template_type": "columns",
            "table_key": "temp-sheet",
            "name": "日常运营视图",
            "config": {
                "hiddenKeys": ["owner_name"],
                "pinnedKeys": ["msku"],
                "rightPinnedKeys": ["actions"],
                "columnOrder": ["msku", "actions", "owner_name"],
            },
            **overrides,
        }

    def test_create_list_update_delete_round_trip(self):
        created = self.client.post(self.URL, self._payload(), format="json")
        self.assertEqual(created.status_code, 201, created.data)
        template_id = created.data["id"]
        self.assertEqual(created.data["name"], "日常运营视图")
        self.assertEqual(created.data["config"]["pinnedKeys"], ["msku"])

        listed = self.client.get(
            self.URL,
            {"template_type": "columns", "table_key": "temp-sheet"},
        )
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(len(listed.data), 1)
        self.assertEqual(listed.data[0]["id"], template_id)

        updated = self.client.patch(
            f"{self.URL}{template_id}/",
            {
                "name": "更新后的视图",
                "config": {
                    **created.data["config"],
                    "hiddenKeys": ["brand"],
                },
            },
            format="json",
        )
        self.assertEqual(updated.status_code, 200, updated.data)
        self.assertEqual(updated.data["name"], "更新后的视图")
        self.assertEqual(updated.data["config"]["hiddenKeys"], ["brand"])

        deleted = self.client.delete(f"{self.URL}{template_id}/")
        self.assertEqual(deleted.status_code, 204)
        self.assertFalse(
            OnlinePreferenceTemplate.objects.filter(pk=template_id).exists()
        )

        exported = self.client.post(
            self.URL,
            self._payload(
                template_type="exports",
                name="个人导出模板",
                config={
                    "hiddenKeys": ["brand"],
                    "pinnedKeys": [],
                    "rightPinnedKeys": [],
                    "columnOrder": [],
                },
            ),
            format="json",
        )
        self.assertEqual(exported.status_code, 201, exported.data)
        self.assertEqual(exported.data["template_type"], "exports")

    def test_accounts_are_isolated_for_list_read_update_and_delete(self):
        own = OnlinePreferenceTemplate.objects.create(
            account=self.other,
            template_type="columns",
            table_key="temp-sheet",
            name="其他账号模板",
            config={"hiddenKeys": [], "pinnedKeys": [], "rightPinnedKeys": [], "columnOrder": []},
        )
        listed = self.client.get(
            self.URL,
            {"template_type": "columns", "table_key": "temp-sheet"},
        )
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.data, [])
        self.assertEqual(
            self.client.get(f"{self.URL}{own.pk}/").status_code,
            404,
        )
        self.assertEqual(
            self.client.patch(
                f"{self.URL}{own.pk}/",
                {"name": "越权"},
                format="json",
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.delete(f"{self.URL}{own.pk}/").status_code,
            404,
        )
        own.refresh_from_db()
        self.assertEqual(own.name, "其他账号模板")

    def test_rejects_duplicates_bad_scope_and_invalid_config(self):
        first = self.client.post(self.URL, self._payload(), format="json")
        self.assertEqual(first.status_code, 201, first.data)
        duplicate = self.client.post(
            self.URL,
            self._payload(name="日常运营视图"),
            format="json",
        )
        self.assertEqual(duplicate.status_code, 400)
        self.assertIn("name", duplicate.data)
        moved = self.client.patch(
            f"{self.URL}{first.data['id']}/",
            {"table_key": "ad-open"},
            format="json",
        )
        self.assertEqual(moved.status_code, 400)
        self.assertIn("table_key", moved.data)

        for payload in [
            self._payload(table_key="unknown-table", name="bad-table"),
            self._payload(template_type="unknown", name="bad-type"),
            self._payload(
                template_type="widths",
                name="bad-width",
                config={"columnWidths": {"msku": 10}},
            ),
            self._payload(
                template_type="controls",
                name="bad-control",
                config={"columnControls": {"msku": "unknown"}},
            ),
        ]:
            with self.subTest(payload=payload):
                response = self.client.post(self.URL, payload, format="json")
                self.assertEqual(response.status_code, 400, response.data)

        for params in [
            {},
            {"template_type": "bad", "table_key": "temp-sheet"},
            {"template_type": "columns", "table_key": "bad"},
        ]:
            with self.subTest(params=params):
                response = self.client.get(self.URL, params)
                self.assertEqual(response.status_code, 400)

    def test_limit_is_thirty_per_account_type_and_table(self):
        OnlinePreferenceTemplate.objects.bulk_create(
            [
                OnlinePreferenceTemplate(
                    account=self.account,
                    template_type="widths",
                    table_key="upload-store",
                    name=f"模板-{index}",
                    config={"columnWidths": {"msku": 200}},
                )
                for index in range(30)
            ]
        )
        response = self.client.post(
            self.URL,
            {
                "template_type": "widths",
                "table_key": "upload-store",
                "name": "第31个模板",
                "config": {"columnWidths": {"msku": 220}},
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("最多保存 30 个", str(response.data))

        other_scope = self.client.post(
            self.URL,
            {
                "template_type": "widths",
                "table_key": "ad-open",
                "name": "另一个表格",
                "config": {"columnWidths": {"msku": 200}},
            },
            format="json",
        )
        self.assertEqual(other_scope.status_code, 201, other_scope.data)
