from __future__ import annotations

import asyncio
import contextlib
import logging
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from database import create_conversation, get_conversation, init_db, list_conversations, save_conversation_state
from llm_clients import LLMClientFactory, build_provider_catalog, load_provider_configs
from models import ResumeConversationPayload, StartConversationPayload, WebSocketCommand
from prompt_templates import (
    SYNTHESIS_SYSTEM_PROMPT,
    build_conversation_prompt,
    build_synthesis_prompt,
    build_system_prompt,
    normalize_prompt_mode,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("dualmind")

BACKEND_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BACKEND_DIR / "config.yaml"
PROVIDER_CONFIGS: dict[str, Any] = {}
CLIENT_FACTORY: LLMClientFactory | None = None


@dataclass
class ConversationSession:
    websocket: WebSocket
    conversation_id: str | None = None
    topic: str = ""
    config: dict[str, Any] = field(default_factory=dict)
    messages: list[dict[str, Any]] = field(default_factory=list)
    max_turns: int = 8
    status: str = "idle"
    run_task: asyncio.Task | None = None
    pause_event: asyncio.Event = field(default_factory=asyncio.Event)
    stop_requested: bool = False
    send_lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    def __post_init__(self) -> None:
        self.pause_event.set()


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _iso_timestamp() -> str:
    return _utc_now().isoformat()


def _agent_key(agent_label: str) -> str:
    return "agent_a" if agent_label == "A" else "agent_b"


def _other_agent(agent_label: str) -> str:
    return "B" if agent_label == "A" else "A"


def _get_client_factory() -> LLMClientFactory:
    if CLIENT_FACTORY is None:
        raise RuntimeError("LLM client factory is not initialized.")
    return CLIENT_FACTORY


def _build_snapshot(session: ConversationSession) -> dict[str, Any]:
    return {
        "id": session.conversation_id,
        "topic": session.topic,
        "config": session.config,
        "messages": session.messages,
        "status": session.status,
        "message_count": len(session.messages),
    }


def _get_prompt_mode(session: ConversationSession) -> str:
    return normalize_prompt_mode(session.config.get("prompt_mode"))


def _build_prompt(session: ConversationSession, agent_label: str) -> str:
    return build_conversation_prompt(
        topic=session.topic,
        messages=session.messages,
        agent_label=agent_label,
        mode=_get_prompt_mode(session),
    )


def _build_system_prompt(session: ConversationSession, agent_label: str) -> str:
    agent_config = session.config[_agent_key(agent_label)]
    return build_system_prompt(
        agent_label=agent_label,
        mode=_get_prompt_mode(session),
        custom_system_prompt=agent_config.get("system_prompt", ""),
    )


def _clear_final_synthesis(session: ConversationSession) -> None:
    session.config.pop("final_synthesis", None)


def _select_synthesis_agent_config(session: ConversationSession) -> tuple[str, dict[str, Any]]:
    agent_a = session.config.get("agent_a", {})
    agent_b = session.config.get("agent_b", {})

    preferred_order = [
        ("A", agent_a),
        ("B", agent_b),
    ]
    for label, config in preferred_order:
        if config.get("provider") and config.get("model"):
            return label, config
    raise ValueError("No valid agent configuration available for synthesis.")


async def _generate_final_synthesis(session: ConversationSession) -> dict[str, Any] | None:
    if not session.messages:
        return None

    agent_label, agent_config = _select_synthesis_agent_config(session)
    prompt = build_synthesis_prompt(
        topic=session.topic,
        messages=session.messages,
        mode=_get_prompt_mode(session),
    )
    client = _get_client_factory().create(
        provider=agent_config["provider"],
        model=agent_config["model"],
    )
    response = await client.chat(
        messages=[{"role": "user", "content": prompt}],
        system_prompt=SYNTHESIS_SYSTEM_PROMPT,
        temperature=0.2,
    )
    synthesis = {
        "provider": response.provider,
        "model": response.model,
        "agent": agent_label,
        "content": response.content.strip(),
        "created_at": _iso_timestamp(),
        "usage": {
            "input_tokens": response.input_tokens,
            "output_tokens": response.output_tokens,
        },
    }
    session.config["final_synthesis"] = synthesis
    await _persist_session(session)
    return synthesis


async def _send_event(session: ConversationSession, payload: dict[str, Any]) -> None:
    async with session.send_lock:
        await session.websocket.send_json(payload)


async def _load_session_conversation(session: ConversationSession, conversation_id: str) -> None:
    record = await get_conversation(conversation_id)
    if record is None:
        raise ValueError("Conversation not found.")

    session.conversation_id = record["id"]
    session.topic = record["topic"]
    session.config = record["config"]
    session.messages = record["messages"]
    session.max_turns = int(record["config"].get("max_turns", len(record["messages"]) or 8))


async def _persist_session(session: ConversationSession) -> None:
    if not session.conversation_id:
        return

    await save_conversation_state(
        conversation_id=session.conversation_id,
        topic=session.topic,
        config=session.config,
        messages=session.messages,
    )


async def _run_conversation(session: ConversationSession) -> None:
    try:
        client_factory = _get_client_factory()
        while len(session.messages) < session.max_turns:
            await session.pause_event.wait()
            if session.stop_requested:
                break

            agent_label = "A" if len(session.messages) % 2 == 0 else "B"
            agent_config = session.config[_agent_key(agent_label)]
            prompt = _build_prompt(session, agent_label)
            client = client_factory.create(
                provider=agent_config["provider"],
                model=agent_config["model"],
            )
            response = await client.chat(
                messages=[{"role": "user", "content": prompt}],
                system_prompt=_build_system_prompt(session, agent_label),
                temperature=float(agent_config.get("temperature", 0.7)),
            )

            message = {
                "id": str(uuid.uuid4()),
                "agent": agent_label,
                "provider": response.provider,
                "model": response.model,
                "content": response.content,
                "created_at": _iso_timestamp(),
                "usage": {
                    "input_tokens": response.input_tokens,
                    "output_tokens": response.output_tokens,
                },
            }
            session.messages.append(message)
            await _persist_session(session)
            await _send_event(
                session,
                {
                    "type": "conversation.message",
                    "conversation_id": session.conversation_id,
                    "message": message,
                },
            )

        if session.stop_requested:
            session.status = "stopped"
            await _send_event(
                session,
                {
                    "type": "conversation.status",
                    "conversation_id": session.conversation_id,
                    "status": session.status,
                },
            )
            return

        synthesis: dict[str, Any] | None = None
        try:
            synthesis = await _generate_final_synthesis(session)
        except Exception:  # noqa: BLE001
            logger.exception("Final synthesis generation failed")

        if synthesis is not None:
            await _send_event(
                session,
                {
                    "type": "conversation.synthesis",
                    "conversation_id": session.conversation_id,
                    "synthesis": synthesis,
                },
            )

        session.status = "completed"
        await _send_event(
            session,
            {
                "type": "conversation.completed",
                "conversation": _build_snapshot(session),
            },
        )
    except Exception as exc:  # noqa: BLE001
        session.status = "error"
        logger.exception("Conversation loop failed")
        await _send_event(
            session,
            {
                "type": "conversation.error",
                "conversation_id": session.conversation_id,
                "error": str(exc),
            },
        )
    finally:
        session.run_task = None


async def _handle_start(session: ConversationSession, payload: dict[str, Any]) -> None:
    data = StartConversationPayload.model_validate(payload)

    if data.conversation_id:
        await _load_session_conversation(session, data.conversation_id)
        session.config = {
            "max_turns": data.max_turns,
            "prompt_mode": data.prompt_mode,
            "agent_a": data.agent_a.model_dump(),
            "agent_b": data.agent_b.model_dump(),
        }
        session.max_turns = data.max_turns
    else:
        session.topic = data.topic
        session.config = {
            "max_turns": data.max_turns,
            "prompt_mode": data.prompt_mode,
            "agent_a": data.agent_a.model_dump(),
            "agent_b": data.agent_b.model_dump(),
        }
        session.max_turns = data.max_turns
        session.messages = []
        created = await create_conversation(topic=data.topic, config=session.config)
        session.conversation_id = created["id"]

    session.topic = data.topic
    if len(session.messages) < session.max_turns:
        _clear_final_synthesis(session)
    session.stop_requested = False
    session.pause_event.set()
    session.status = "running"
    await _persist_session(session)
    await _send_event(
        session,
        {
            "type": "conversation.started",
            "conversation": _build_snapshot(session),
        },
    )

    if len(session.messages) >= session.max_turns:
        session.status = "completed"
        await _send_event(
            session,
            {
                "type": "conversation.completed",
                "conversation": _build_snapshot(session),
            },
        )
        return

    if session.run_task is None or session.run_task.done():
        session.run_task = asyncio.create_task(_run_conversation(session))


async def _handle_pause(session: ConversationSession) -> None:
    session.status = "paused"
    session.pause_event.clear()
    await _send_event(
        session,
        {
            "type": "conversation.status",
            "conversation_id": session.conversation_id,
            "status": session.status,
        },
    )


async def _handle_resume(session: ConversationSession, payload: dict[str, Any]) -> None:
    if payload.get("conversation_id"):
        data = ResumeConversationPayload.model_validate(payload)
        await _load_session_conversation(session, data.conversation_id)
        session.status = "paused"
        await _send_event(
            session,
            {
                "type": "conversation.loaded",
                "conversation": _build_snapshot(session),
            },
        )

    if not session.conversation_id:
        raise ValueError("No conversation selected.")

    if len(session.messages) >= session.max_turns:
        session.status = "completed"
        await _send_event(
            session,
            {
                "type": "conversation.completed",
                "conversation": _build_snapshot(session),
            },
        )
        return

    _clear_final_synthesis(session)
    session.stop_requested = False
    session.pause_event.set()
    session.status = "running"
    await _send_event(
        session,
        {
            "type": "conversation.status",
            "conversation_id": session.conversation_id,
            "status": session.status,
        },
    )

    if session.run_task is None or session.run_task.done():
        session.run_task = asyncio.create_task(_run_conversation(session))


async def _handle_stop(session: ConversationSession) -> None:
    session.stop_requested = True
    session.pause_event.set()
    session.status = "stopped"
    await _send_event(
        session,
        {
            "type": "conversation.status",
            "conversation_id": session.conversation_id,
            "status": session.status,
        },
    )


@asynccontextmanager
async def lifespan(_: FastAPI):
    global PROVIDER_CONFIGS, CLIENT_FACTORY

    load_dotenv(BACKEND_DIR / ".env")
    PROVIDER_CONFIGS = load_provider_configs(CONFIG_PATH)
    CLIENT_FACTORY = LLMClientFactory(PROVIDER_CONFIGS)
    await init_db()
    yield


app = FastAPI(title="DualMind", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/providers")
async def get_provider_settings() -> dict[str, Any]:
    return build_provider_catalog(PROVIDER_CONFIGS)


@app.get("/api/conversations")
async def get_conversations() -> dict[str, Any]:
    return {"conversations": await list_conversations()}


@app.get("/api/conversations/{conversation_id}")
async def get_conversation_details(conversation_id: str) -> dict[str, Any]:
    conversation = await get_conversation(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"conversation": conversation}


@app.websocket("/ws/conversation")
async def conversation_socket(websocket: WebSocket) -> None:
    await websocket.accept()
    session = ConversationSession(websocket=websocket)
    await _send_event(session, {"type": "connected", "status": session.status})

    try:
        while True:
            try:
                command = WebSocketCommand.model_validate(await websocket.receive_json())

                if command.action == "ping":
                    await _send_event(session, {"type": "pong"})
                elif command.action == "start":
                    await _handle_start(session, command.payload)
                elif command.action == "pause":
                    await _handle_pause(session)
                elif command.action == "resume":
                    await _handle_resume(session, command.payload)
                elif command.action == "stop":
                    await _handle_stop(session)
            except Exception as exc:  # noqa: BLE001
                await _send_event(
                    session,
                    {
                        "type": "conversation.error",
                        "conversation_id": session.conversation_id,
                        "error": str(exc),
                    },
                )
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected")
    finally:
        session.stop_requested = True
        session.pause_event.set()
        if session.run_task is not None:
            session.run_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await session.run_task


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
