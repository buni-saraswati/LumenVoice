"""Provider-neutral contract. Nothing outside llm/ may import a vendor SDK."""
from dataclasses import dataclass
from typing import AsyncIterator, Protocol

@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    schema: dict

@dataclass(frozen=True)
class Audio:        # agent speech, PCM16 mono 24 kHz
    data: bytes

@dataclass(frozen=True)
class Transcript:
    role: str       # "user" or "agent"
    text: str

@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    args: dict

@dataclass(frozen=True)
class ToolCancelled:
    ids: tuple

@dataclass(frozen=True)
class Interrupted:
    pass

@dataclass(frozen=True)
class TurnComplete:
    pass

@dataclass(frozen=True)
class Usage:
    counts: dict

class RealtimeLLM(Protocol):
    async def __aenter__(self) -> "RealtimeLLM": ...
    async def __aexit__(self, *exc) -> None: ...
    async def send_audio(self, pcm16_16k: bytes) -> None: ...
    async def send_text(self, text: str) -> None: ...
    async def send_tool_result(self, call: ToolCall, result: dict) -> None: ...
    def events(self) -> AsyncIterator[object]: ...
