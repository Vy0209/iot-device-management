import unittest
from unittest import mock

import ui
from ui import AppUI
from utilities import DEFAULT_COMMANDS


class DummyLogger:
    def __init__(self) -> None:
        self.messages = []

    def log(self, message: str) -> None:
        self.messages.append(message)


class DummyVar:
    def __init__(self, value: str) -> None:
        self._value = value

    def get(self) -> str:
        return self._value


class DummyWebSocketManager:
    def __init__(self) -> None:
        self.sent = []

    def send_json(self, payload: dict) -> None:
        self.sent.append(payload)


class DummyRoot:
    def __init__(self) -> None:
        self.calls = []

    def after(self, _delay_ms: int, callback) -> None:
        self.calls.append(callback)
        callback()


def build_app() -> AppUI:
    app = AppUI.__new__(AppUI)
    app.logger = DummyLogger()
    app.device_id_var = DummyVar("")
    app.device_token_var = DummyVar("")
    app.ws_manager = DummyWebSocketManager()
    app.ws_connected = False
    app.root = DummyRoot()
    return app


class HandshakeTests(unittest.TestCase):
    def test_default_commands_include_handshake(self) -> None:
        handshake = next(
            (command for command in DEFAULT_COMMANDS if command.get("name") == "Handshake"),
            None,
        )
        self.assertIsNotNone(handshake)
        self.assertEqual(handshake["payload"].get("action"), "handshake")

    def test_get_handshake_payload_includes_optional_fields(self) -> None:
        app = build_app()
        app.device_id_var = DummyVar("device-123")
        app.device_token_var = DummyVar("token-456")

        payload = app._get_handshake_payload()
        handshake_defaults = next(
            command for command in DEFAULT_COMMANDS if command.get("name") == "Handshake"
        )["payload"]

        self.assertIsNotNone(payload)
        self.assertEqual(payload["action"], "handshake")
        self.assertEqual(payload["device_id"], "device-123")
        self.assertEqual(payload["token"], "token-456")
        self.assertNotEqual(payload, handshake_defaults)

    def test_get_handshake_payload_rejects_non_object(self) -> None:
        app = build_app()
        custom_defaults = [
            {
                "name": "Handshake",
                "payload": ["not", "an", "object"],
            }
        ]

        with mock.patch.object(ui, "DEFAULT_COMMANDS", custom_defaults):
            payload = app._get_handshake_payload()

        self.assertIsNone(payload)
        self.assertIn("Handshake payload must be a JSON object.", app.logger.messages[-1])

    def test_auto_send_handshake_when_connected(self) -> None:
        app = build_app()
        app.ws_connected = True

        app._auto_send_handshake()

        self.assertEqual(len(app.ws_manager.sent), 1)
        self.assertEqual(app.ws_manager.sent[0]["action"], "handshake")
        self.assertIn("Auto-sending handshake command.", app.logger.messages[-1])

    def test_auto_send_handshake_skips_when_disconnected(self) -> None:
        app = build_app()
        app.ws_connected = False

        app._auto_send_handshake()

        self.assertEqual(app.ws_manager.sent, [])
        self.assertIn("Skipping handshake auto-send", app.logger.messages[-1])

    def test_handle_ws_status_change_schedules_auto_send(self) -> None:
        app = build_app()

        app._handle_ws_status_change(True)

        self.assertTrue(app.ws_connected)
        self.assertEqual(len(app.ws_manager.sent), 1)
        self.assertEqual(app.ws_manager.sent[0]["action"], "handshake")

    def test_send_websocket_rejects_non_object(self) -> None:
        app = build_app()
        app._parse_request_json = lambda: ["bad"]

        app.send_websocket()

        self.assertEqual(app.ws_manager.sent, [])
        self.assertIn("WebSocket payload must be a JSON object.", app.logger.messages[-1])


if __name__ == "__main__":
    unittest.main()
