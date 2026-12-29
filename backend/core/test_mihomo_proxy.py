import base64
from unittest.mock import patch

import yaml
from django.test import SimpleTestCase

from services.amazon import mihomo_proxy


SAMPLE_SUBSCRIPTION = """
proxies:
  - name: 香港 01
    type: ss
    server: example.com
    port: 443
    cipher: aes-128-gcm
    password: secret
  - name: 日本 01
    type: vmess
    server: example.net
    port: 443
    uuid: 00000000-0000-0000-0000-000000000000
    alterId: 0
    cipher: auto
proxy-groups:
  - name: 节点选择
    type: select
    proxies:
      - 香港 01
      - 日本 01
rules:
  - DOMAIN-SUFFIX,example.com,DIRECT
"""


class MihomoSubscriptionTests(SimpleTestCase):
    def test_subscription_hint_never_exposes_token_or_path(self):
        url = "https://sub.example.com/api/v1/client?token=top-secret"
        self.assertEqual(mihomo_proxy.subscription_url_hint(url), "sub.example.com")
        self.assertNotIn("top-secret", mihomo_proxy.subscription_url_hint(url))

    def test_fetch_falls_back_to_curl_when_python_client_times_out(self):
        with patch.object(
            mihomo_proxy,
            "_fetch_subscription_urllib",
            side_effect=ValueError("urlopen timed out"),
        ), patch.object(
            mihomo_proxy,
            "_fetch_subscription_curl",
            return_value=SAMPLE_SUBSCRIPTION.encode("utf-8"),
        ) as curl_fetch:
            content = mihomo_proxy.fetch_subscription(
                "https://sub.example.com/clash"
            )

        self.assertIn("proxy-groups", content)
        curl_fetch.assert_called_once_with(
            "https://sub.example.com/clash",
            proxy_url="",
        )

    @patch.object(mihomo_proxy, "_controller_secret", return_value="controller-secret")
    def test_builds_loopback_only_config_with_groups_and_nodes(self, _secret):
        serialized, metadata = mihomo_proxy.build_mihomo_config(
            SAMPLE_SUBSCRIPTION
        )
        config = yaml.safe_load(serialized)

        self.assertEqual(config["mixed-port"], 7897)
        self.assertEqual(config["bind-address"], "127.0.0.1")
        self.assertEqual(config["external-controller"], "127.0.0.1:9090")
        self.assertEqual(config["secret"], "controller-secret")
        self.assertFalse(config["allow-lan"])
        self.assertEqual(config["rules"], ["MATCH,节点选择"])
        self.assertEqual(len(config["proxies"]), 2)
        self.assertEqual(len(config["proxy-groups"]), 1)
        self.assertEqual(metadata["groups"][0]["name"], "节点选择")
        self.assertEqual(
            [node["name"] for node in metadata["nodes"]],
            ["香港 01", "日本 01"],
        )

    def test_accepts_base64_encoded_clash_yaml(self):
        encoded = base64.b64encode(SAMPLE_SUBSCRIPTION.encode("utf-8")).decode()
        parsed = mihomo_proxy.parse_subscription(encoded)
        self.assertEqual(len(parsed["proxies"]), 2)

    def test_rejects_non_clash_subscription(self):
        with self.assertRaisesMessage(
            ValueError,
            "订阅内容不是 Clash/Mihomo YAML 配置",
        ):
            mihomo_proxy.parse_subscription(
                base64.b64encode(b"vmess://example").decode()
            )

    def test_live_state_separates_groups_and_nodes(self):
        responses = {
            "/version": {"version": "v1.19.36"},
            "/proxies": {
                "proxies": {
                    "节点选择": {
                        "type": "Selector",
                        "now": "香港 01",
                        "all": ["香港 01", "日本 01"],
                    },
                    "香港 01": {
                        "type": "Shadowsocks",
                        "alive": True,
                        "history": [{"delay": 88}],
                    },
                    "日本 01": {
                        "type": "Vmess",
                        "alive": False,
                        "history": [],
                    },
                    "DIRECT": {"type": "Direct"},
                }
            },
        }
        with patch.object(
            mihomo_proxy,
            "_controller_request",
            side_effect=lambda _method, path, _payload=None: responses[path],
        ):
            state = mihomo_proxy.get_mihomo_proxy_state()

        self.assertTrue(state["running"])
        self.assertEqual(state["groups"][0]["now"], "香港 01")
        self.assertEqual(
            {node["name"] for node in state["nodes"]},
            {"香港 01", "日本 01"},
        )
