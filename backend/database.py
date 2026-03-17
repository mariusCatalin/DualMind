from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

import aiosqlite

DATABASE_PATH = Path(__file__).resolve().parent / "data" / "dualmind.db"


def _json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=True)


def _decode_row(row: aiosqlite.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "topic": row["topic"],
        "config": json.loads(row["config"]),
        "messages": json.loads(row["messages"]),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


async def get_db() -> aiosqlite.Connection:
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = await aiosqlite.connect(str(DATABASE_PATH))
    db.row_factory = aiosqlite.Row
    await db.execute("PRAGMA journal_mode=WAL")
    return db


async def init_db() -> None:
    db = await get_db()
    try:
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                topic TEXT NOT NULL,
                config TEXT NOT NULL,
                messages TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        await db.commit()
    finally:
        await db.close()


async def create_conversation(topic: str, config: dict[str, Any]) -> dict[str, Any]:
    conversation_id = str(uuid.uuid4())
    db = await get_db()
    try:
        await db.execute(
            """
            INSERT INTO conversations (id, topic, config, messages)
            VALUES (?, ?, ?, ?)
            """,
            (conversation_id, topic, _json_dumps(config), "[]"),
        )
        await db.commit()
    finally:
        await db.close()

    conversation = await get_conversation(conversation_id)
    if conversation is None:
        raise RuntimeError("Conversation was not created.")
    return conversation


async def get_conversation(conversation_id: str) -> dict[str, Any] | None:
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT * FROM conversations WHERE id = ?",
            (conversation_id,),
        )
        row = await cursor.fetchone()
        return _decode_row(row) if row else None
    finally:
        await db.close()


async def list_conversations(limit: int = 50) -> list[dict[str, Any]]:
    db = await get_db()
    try:
        cursor = await db.execute(
            """
            SELECT * FROM conversations
            ORDER BY datetime(updated_at) DESC
            LIMIT ?
            """,
            (limit,),
        )
        rows = await cursor.fetchall()
    finally:
        await db.close()

    summaries: list[dict[str, Any]] = []
    for row in rows:
        decoded = _decode_row(row)
        messages = decoded["messages"]
        last_message = messages[-1]["content"] if messages else ""
        summaries.append(
            {
                "id": decoded["id"],
                "topic": decoded["topic"],
                "config": decoded["config"],
                "message_count": len(messages),
                "last_message": last_message[:160],
                "created_at": decoded["created_at"],
                "updated_at": decoded["updated_at"],
            }
        )
    return summaries


async def save_conversation_state(
    conversation_id: str,
    topic: str,
    config: dict[str, Any],
    messages: list[dict[str, Any]],
) -> dict[str, Any]:
    db = await get_db()
    try:
        await db.execute(
            """
            UPDATE conversations
            SET topic = ?, config = ?, messages = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (topic, _json_dumps(config), _json_dumps(messages), conversation_id),
        )
        await db.commit()
    finally:
        await db.close()

    conversation = await get_conversation(conversation_id)
    if conversation is None:
        raise RuntimeError("Conversation not found after save.")
    return conversation
