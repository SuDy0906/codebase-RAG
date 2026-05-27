from typing import Literal

from pydantic import BaseModel, Field


class IngestRequest(BaseModel):
    source: str = Field(..., description="GitHub URL or local path")


class ChatHistoryMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    repo_id: str
    question: str
    k: int | None = None
    mode: Literal["rag", "agentic"] = "rag"
    focus_files: list[str] = Field(default_factory=list)
    expand_context: bool = False
    history: list[ChatHistoryMessage] = Field(default_factory=list)
    max_steps: int | None = None
    tool_debug: bool = False
    flow_id: str | None = None
