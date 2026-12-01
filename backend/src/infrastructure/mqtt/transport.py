import json
import logging
from collections.abc import Callable
from typing import Any
from urllib.parse import urlparse
from uuid import UUID

import paho.mqtt.client as mqtt

logger = logging.getLogger(__name__)

ReadingMessageHandler = Callable[[UUID, dict[str, Any]], None]


class MqttTransport:
    reading_topic = "greenhouse/devices/+/reading"

    def __init__(
        self,
        broker_url: str,
        reading_handler: ReadingMessageHandler,
        client: Any | None = None,
    ) -> None:
        parsed = urlparse(broker_url)
        if parsed.scheme not in {"mqtt", "mqtts"} or not parsed.hostname:
            raise ValueError("MQTT_BROKER_URL must use mqtt:// or mqtts:// with a host.")
        self.host = parsed.hostname
        self.port = parsed.port or (8883 if parsed.scheme == "mqtts" else 1883)
        self.reading_handler = reading_handler
        self.client = client or mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id="smart-greenhouse-api",
        )
        if parsed.username:
            self.client.username_pw_set(parsed.username, parsed.password)
        if parsed.scheme == "mqtts":
            self.client.tls_set()
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.started = False

    def start(self) -> None:
        if self.started:
            return
        self.client.connect_async(self.host, self.port)
        self.client.loop_start()
        self.started = True
        logger.info("MQTT subscriber starting for %s:%s", self.host, self.port)

    def stop(self) -> None:
        if not self.started:
            return
        self.client.disconnect()
        self.client.loop_stop()
        self.started = False

    def publish_sampling_config(
        self,
        device_id: UUID,
        sampling_interval_seconds: int,
        tracking_enabled: bool,
    ) -> None:
        payload = json.dumps(
            {
                "sampling_interval_seconds": sampling_interval_seconds,
                "tracking_enabled": tracking_enabled,
            }
        )
        topic = f"greenhouse/devices/{device_id}/config"
        result = self.client.publish(topic, payload, retain=True)
        if result.rc != mqtt.MQTT_ERR_SUCCESS:
            logger.warning("MQTT config publish was not queued for %s", device_id)

    def handle_message(self, topic: str, payload_bytes: bytes) -> bool:
        parts = topic.split("/")
        if len(parts) != 4 or parts[:2] != ["greenhouse", "devices"] or parts[3] != "reading":
            logger.warning("Ignoring unexpected MQTT topic %s", topic)
            return False
        try:
            device_id = UUID(parts[2])
            payload = json.loads(payload_bytes.decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("payload must be an object")
            self.reading_handler(device_id, payload)
        except Exception:
            logger.exception("Dropping invalid MQTT reading on %s", topic)
            return False
        return True

    def _on_connect(
        self,
        client: Any,
        _userdata: object,
        _flags: object,
        reason_code: object,
        _properties: object,
    ) -> None:
        if reason_code == 0:
            client.subscribe(self.reading_topic)
            logger.info("MQTT subscribed to %s", self.reading_topic)
        else:
            logger.error("MQTT connection failed with reason %s", reason_code)

    def _on_message(self, _client: Any, _userdata: object, message: Any) -> None:
        self.handle_message(message.topic, message.payload)
