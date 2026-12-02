import os
import unittest
from unittest.mock import Mock, patch

import requests

from ha_client import endpoint, states


class HomeAssistantTransportTest(unittest.TestCase):
    def test_api_paths_preserve_configured_prefix(self):
        with patch.dict(os.environ, {"HA_URL": "https://ha.example/ha/", "HA_TOKEN": "test-token"}):
            self.assertEqual(
                endpoint("/api/states"), ("https://ha.example/ha/api/states", "test-token")
            )
            self.assertEqual(
                endpoint("/api/websocket", websocket=True),
                ("wss://ha.example/ha/api/websocket", "test-token"),
            )

    def test_only_http_endpoints_without_credentials_or_query_are_accepted(self):
        for url in (
            "file:///private",
            "http://user:pass@ha.example",
            "https://ha.example/?q=1",
            "https://ha.example/#fragment",
            "https:///missing-host",
        ):
            with (
                self.subTest(url=url),
                patch.dict(os.environ, {"HA_URL": url, "HA_TOKEN": "test-token"}),
            ):
                with self.assertRaisesRegex(ValueError, "HA_URL prüfen"):
                    endpoint("/api/states")

    def test_rest_does_not_follow_redirects(self):
        response = Mock(status_code=302)
        with patch.dict(os.environ, {"HA_URL": "http://ha.example", "HA_TOKEN": "test-token"}):
            with patch("ha_client.requests.get", return_value=response) as get:
                with self.assertRaisesRegex(ValueError, "302"):
                    states()
                self.assertFalse(get.call_args.kwargs["allow_redirects"])
                response.json.assert_not_called()

    def test_remote_errors_are_sanitized(self):
        with patch.dict(os.environ, {"HA_URL": "http://ha.example", "HA_TOKEN": "test-token"}):
            with patch("ha_client.requests.get", side_effect=requests.Timeout("test-token")):
                with self.assertRaisesRegex(ValueError, "^HA-Verbindung fehlgeschlagen") as raised:
                    states()
                self.assertNotIn("test-token", str(raised.exception))

    def test_malformed_states_are_skipped(self):
        good = {"entity_id": "sensor.good", "state": "1.2", "attributes": {}}
        response = Mock(status_code=200)
        response.json.return_value = [None, {}, {"entity_id": "sensor.bad"}, good]
        with patch.dict(os.environ, {"HA_URL": "http://ha.example", "HA_TOKEN": "test-token"}):
            with patch("ha_client.requests.get", return_value=response):
                self.assertEqual(states(), [good])
