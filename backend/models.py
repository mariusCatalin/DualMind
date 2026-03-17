from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from prompt_templates import DEFAULT_PROMPT_MODE, PromptMode


class AgentConfig(BaseModel):
    provider: Literal["gemini", "openai", "alibaba", "bailian"] = "gemini"
    model: str = Field(..., min_length=1)
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    system_prompt: str = ""


class ConversationMessage(BaseModel):
    id: str
    agent: Literal["A", "B"]
    provider: str
    model: str
    content: str
    created_at: datetime


class ConversationRecord(BaseModel):
    id: str
    topic: str
    config: dict[str, Any]
    messages: list[ConversationMessage] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ConversationSummary(BaseModel):
    id: str
    topic: str
    config: dict[str, Any]
    message_count: int
    last_message: str
    created_at: datetime
    updated_at: datetime


class StartConversationPayload(BaseModel):
    topic: str = Field(..., min_length=1)
    max_turns: int = Field(default=8, ge=1, le=50)
    prompt_mode: PromptMode = DEFAULT_PROMPT_MODE
    agent_a: AgentConfig
    agent_b: AgentConfig
    conversation_id: str | None = None


class ResumeConversationPayload(BaseModel):
    conversation_id: str


class WebSocketCommand(BaseModel):
    action: Literal["start", "pause", "resume", "stop", "ping"]
    payload: dict[str, Any] = Field(default_factory=dict)
