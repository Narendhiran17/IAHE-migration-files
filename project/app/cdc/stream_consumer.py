"""
Sprint 7: PostgreSQL CDC Stream Consumer (Module F).
Consumes Debezium Server (`pgoutput`) outbox events from Redis Streams using
Consumer Groups (`XGROUP` / `XREADGROUP` / `XACK`) for at-least-once delivery.
"""
import json
from typing import Any, Callable

import redis


def parse_debezium_outbox_message(raw_fields: dict[Any, Any]) -> dict[str, Any] | None:
    """
    Parse a Redis Stream entry emitted by Debezium Server for cdc.outbox_events.
    Supports both Debezium envelope (`payload.after`) and direct JSON payloads.
    """
    decoded: dict[str, Any] = {}
    for k, v in raw_fields.items():
        ks = k.decode("utf-8") if isinstance(k, bytes) else str(k)
        vs = v.decode("utf-8") if isinstance(v, bytes) else v
        decoded[ks] = vs

    value_str = decoded.get("value") or decoded.get("payload")
    if isinstance(value_str, str):
        try:
            body = json.loads(value_str)
        except json.JSONDecodeError:
            return None
    elif isinstance(value_str, dict):
        body = value_str
    else:
        return None

    payload = body.get("payload", body)
    op = payload.get("op")
    # Ignore Debezium delete tombstones on outbox table itself (e.g., pruning)
    if op == "d":
        return None
    row = payload.get("after", payload)
    if not isinstance(row, dict) or "event_id" not in row:
        return None

    inner_payload = row.get("payload")
    if isinstance(inner_payload, str):
        inner_payload = json.loads(inner_payload)
        row["payload"] = inner_payload
    return row


class RedisCDCStreamConsumer:
    def __init__(
        self,
        redis_client: redis.Redis,
        stream_key: str = "pg-cdc.cdc.outbox_events",
        group_name: str = "crm-sync-group",
        consumer_name: str = "worker-1",
    ):
        self.redis = redis_client
        self.stream_key = stream_key
        self.group_name = group_name
        self.consumer_name = consumer_name

    def ensure_group(self) -> None:
        try:
            self.redis.xgroup_create(self.stream_key, self.group_name, id="0", mkstream=True)
        except redis.ResponseError as exc:
            if "BUSYGROUP" not in str(exc):
                raise

    def poll_and_process(
        self,
        handler: Callable[[list[dict[str, Any]]], None],
        batch_size: int = 100,
        block_ms: int = 1000,
    ) -> int:
        """
        Read up to `batch_size` unacknowledged messages from Redis Streams,
        invoke `handler(events)`, and XACK only after handler succeeds.
        """
        self.ensure_group()
        entries = self.redis.xreadgroup(
            groupname=self.group_name,
            consumername=self.consumer_name,
            streams={self.stream_key: ">"},
            count=batch_size,
            block=block_ms,
        )
        if not entries:
            return 0

        msg_ids: list[Any] = []
        events: list[dict[str, Any]] = []
        for _stream, messages in entries:
            for msg_id, fields in messages:
                msg_ids.append(msg_id)
                parsed = parse_debezium_outbox_message(fields)
                if parsed is not None:
                    events.append(parsed)

        if events:
            handler(events)

        if msg_ids:
            self.redis.xack(self.stream_key, self.group_name, *msg_ids)

        return len(events)
