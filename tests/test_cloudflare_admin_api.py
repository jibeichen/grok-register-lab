import unittest
from unittest.mock import patch

from grok_register import app
from grok_register import cf_mail_debug


class DummyResponse:
    def __init__(self, payload):
        self._payload = payload
        self.text = ""

    def raise_for_status(self):
        return None

    def json(self):
        return self._payload


class CloudflareAdminCreateTests(unittest.TestCase):
    def setUp(self):
        self.original_config = app.config.copy()
        self.original_cf_domain_index = app._cf_domain_index
        app.config = app.DEFAULT_CONFIG.copy()
        app._cf_domain_index = 0

    def tearDown(self):
        app.config = self.original_config
        app._cf_domain_index = self.original_cf_domain_index

    def test_default_config_keeps_cloudflare_temp_email_new_address(self):
        app.config = app.DEFAULT_CONFIG.copy()
        captured = {}

        def fake_post(url, **kwargs):
            captured["url"] = url
            captured.update(kwargs)
            return DummyResponse({"address": "anon@example.com", "jwt": "default-jwt"})

        with patch.object(app, "http_post", side_effect=fake_post):
            address, jwt = app.cloudflare_create_temp_address("https://temp-mail.example.com")

        self.assertEqual(address, "anon@example.com")
        self.assertEqual(jwt, "default-jwt")
        self.assertEqual(captured["url"], "https://temp-mail.example.com/api/new_address")
        self.assertEqual(captured["json"], {})
        self.assertEqual(captured["headers"], {"Content-Type": "application/json"})

    def test_app_uses_admin_new_address_with_x_admin_auth(self):
        app.config.update({
            "cloudflare_api_key": "admin-secret",
            "cloudflare_auth_mode": "x-admin-auth",
            "cloudflare_path_accounts": "/admin/new_address",
            "defaultDomains": "vitassk.com",
            "enable_random_subdomain": False,
        })
        captured = {}

        def fake_post(url, **kwargs):
            captured["url"] = url
            captured.update(kwargs)
            return DummyResponse({"address": "adminuser@vitassk.com", "jwt": "address-jwt"})

        with patch.object(app, "generate_username", return_value="adminuser"), \
                patch.object(app, "http_post", side_effect=fake_post):
            address, jwt = app.cloudflare_create_temp_address("https://temp-mail.ikun.day")

        self.assertEqual(address, "adminuser@vitassk.com")
        self.assertEqual(jwt, "address-jwt")
        self.assertEqual(captured["url"], "https://temp-mail.ikun.day/admin/new_address")
        self.assertEqual(captured["json"], {
            "name": "adminuser",
            "domain": "vitassk.com",
            "enablePrefix": True,
        })
        self.assertEqual(captured["headers"]["Content-Type"], "application/json")
        self.assertEqual(captured["headers"]["x-admin-auth"], "admin-secret")

    def test_app_passes_enable_random_subdomain_on_admin_create(self):
        app.config.update({
            "cloudflare_api_key": "admin-secret",
            "cloudflare_auth_mode": "x-admin-auth",
            "cloudflare_path_accounts": "/admin/new_address",
            "defaultDomains": "vitassk.com",
            "enable_random_subdomain": True,
        })
        captured = {}

        def fake_post(url, **kwargs):
            captured["url"] = url
            captured.update(kwargs)
            return DummyResponse({
                "address": "adminuser@x7k2p9q1.vitassk.com",
                "jwt": "sub-jwt",
            })

        with patch.object(app, "generate_username", return_value="adminuser"), \
                patch.object(app, "http_post", side_effect=fake_post):
            address, jwt = app.cloudflare_create_temp_address("https://temp-mail.ikun.day")

        self.assertEqual(address, "adminuser@x7k2p9q1.vitassk.com")
        self.assertEqual(jwt, "sub-jwt")
        self.assertEqual(captured["json"], {
            "name": "adminuser",
            "domain": "vitassk.com",
            "enablePrefix": True,
            "enableRandomSubdomain": True,
        })

    def test_app_passes_enable_random_subdomain_on_anonymous_create(self):
        app.config.update({
            "cloudflare_api_key": "",
            "cloudflare_auth_mode": "none",
            "cloudflare_path_accounts": "/api/new_address",
            "defaultDomains": "vitassk.com",
            "enable_random_subdomain": True,
        })
        captured = {}

        def fake_post(url, **kwargs):
            captured["url"] = url
            captured.update(kwargs)
            return DummyResponse({
                "address": "anon@abcd1234.vitassk.com",
                "jwt": "anon-sub-jwt",
            })

        with patch.object(app, "http_post", side_effect=fake_post):
            address, jwt = app.cloudflare_create_temp_address("https://temp-mail.ikun.day")

        self.assertEqual(address, "anon@abcd1234.vitassk.com")
        self.assertEqual(jwt, "anon-sub-jwt")
        self.assertEqual(captured["json"], {
            "domain": "vitassk.com",
            "enableRandomSubdomain": True,
        })

    def test_app_keeps_anonymous_new_address_with_none_auth(self):
        app.config.update({
            "cloudflare_api_key": "",
            "cloudflare_auth_mode": "none",
            "cloudflare_path_accounts": "/api/new_address",
            "defaultDomains": "vitassk.com",
            "enable_random_subdomain": False,
        })
        captured = {}

        def fake_post(url, **kwargs):
            captured["url"] = url
            captured.update(kwargs)
            return DummyResponse({"address": "anon@vitassk.com", "jwt": "anon-jwt"})

        with patch.object(app, "http_post", side_effect=fake_post):
            address, jwt = app.cloudflare_create_temp_address("https://temp-mail.ikun.day")

        self.assertEqual(address, "anon@vitassk.com")
        self.assertEqual(jwt, "anon-jwt")
        self.assertEqual(captured["url"], "https://temp-mail.ikun.day/api/new_address")
        self.assertEqual(captured["json"], {"domain": "vitassk.com"})
        self.assertEqual(captured["headers"], {"Content-Type": "application/json"})

    def test_debug_tool_can_create_address_through_admin_api(self):
        captured = {}

        def fake_post(url, **kwargs):
            captured["url"] = url
            captured.update(kwargs)
            return DummyResponse({"address": "debuguser@vitassk.com", "jwt": "debug-jwt"})

        with patch.object(cf_mail_debug.requests, "post", side_effect=fake_post):
            address, jwt = cf_mail_debug.create_address(
                "https://temp-mail.ikun.day",
                auth_mode="x-admin-auth",
                api_key="admin-secret",
                create_path="/admin/new_address",
                domain="vitassk.com",
                name="debuguser",
            )

        self.assertEqual(address, "debuguser@vitassk.com")
        self.assertEqual(jwt, "debug-jwt")
        self.assertEqual(captured["url"], "https://temp-mail.ikun.day/admin/new_address")
        self.assertEqual(captured["json"], {
            "name": "debuguser",
            "domain": "vitassk.com",
            "enablePrefix": True,
        })
        self.assertEqual(captured["headers"]["Content-Type"], "application/json")
        self.assertEqual(captured["headers"]["x-admin-auth"], "admin-secret")

    def test_debug_tool_passes_enable_random_subdomain(self):
        captured = {}

        def fake_post(url, **kwargs):
            captured["url"] = url
            captured.update(kwargs)
            return DummyResponse({
                "address": "debuguser@zz99aa11.vitassk.com",
                "jwt": "debug-sub-jwt",
            })

        with patch.object(cf_mail_debug.requests, "post", side_effect=fake_post):
            address, jwt = cf_mail_debug.create_address(
                "https://temp-mail.ikun.day",
                auth_mode="x-admin-auth",
                api_key="admin-secret",
                create_path="/admin/new_address",
                domain="vitassk.com",
                name="debuguser",
                enable_random_subdomain=True,
            )

        self.assertEqual(address, "debuguser@zz99aa11.vitassk.com")
        self.assertEqual(jwt, "debug-sub-jwt")
        self.assertEqual(captured["json"], {
            "name": "debuguser",
            "domain": "vitassk.com",
            "enablePrefix": True,
            "enableRandomSubdomain": True,
        })


class CloudMailModeTests(unittest.TestCase):
    def setUp(self):
        self.original_config = app.config.copy()
        self.original_cf_domain_index = app._cf_domain_index
        self.original_cloudmail_token = app._cloudmail_admin_token
        app._cf_domain_index = 0
        app._cloudmail_admin_token = ""

    def tearDown(self):
        app.config = self.original_config
        app._cf_domain_index = self.original_cf_domain_index
        app._cloudmail_admin_token = self.original_cloudmail_token

    def test_cloud_mail_create_uses_catch_all_without_account_add(self):
        app.config.update({
            "cloudflare_mail_mode": "cloud-mail",
            "cloudflare_api_base": "https://cloud-mail.example.workers.dev",
            "cloudflare_admin_email": "admin@example.com",
            "cloudflare_api_key": "admin-password",
            "cloudflare_path_accounts": "/api/new_address",
            "defaultDomains": "example-domain-a.test",
        })
        calls = []

        def fake_post(url, **kwargs):
            calls.append((url, kwargs))
            return DummyResponse({"code": 200, "data": {"token": "admin-jwt"}})

        with patch.object(app, "generate_username", return_value="probeuser"), \
                patch.object(app, "http_post", side_effect=fake_post):
            address, token = app.cloudflare_create_temp_address("https://cloud-mail.example.workers.dev")

        self.assertEqual(address, "probeuser@example-domain-a.test")
        self.assertIn('"mode": "cloud-mail"', token)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][0], "https://cloud-mail.example.workers.dev/api/login")

    def test_cloud_mail_messages_filter_target_address(self):
        app.config.update({
            "cloudflare_mail_mode": "cloud-mail",
            "cloudflare_api_base": "https://cloud-mail.example.workers.dev",
        })
        payload = {
            "code": 200,
            "data": {
                "list": [
                    {
                        "emailId": 11,
                        "toEmail": "target@example-domain-a.test",
                        "subject": "Your code is 123456",
                        "text": "123456",
                    },
                    {
                        "emailId": 12,
                        "toEmail": "other@example-domain-a.test",
                        "subject": "ignore",
                        "text": "ignore",
                    },
                ]
            },
        }

        with patch.object(app, "http_get", return_value=DummyResponse(payload)):
            messages = app.cloudmail_get_messages(
                "https://cloud-mail.example.workers.dev",
                '{"mode":"cloud-mail","token":"admin-jwt","address":"target@example-domain-a.test"}',
            )

        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0]["id"], 11)
        self.assertEqual(messages[0]["address"], "target@example-domain-a.test")


if __name__ == "__main__":
    unittest.main()
