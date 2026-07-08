"""Common types for AI providers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class TextGenerateResult:
    text: str
    provider: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    cached: bool = False
    mock: bool = False


@dataclass
class ImageGenerateResult:
    image_bytes: bytes
    mime_type: str
    provider: str
    model: str
    prompt_used: str
    mock: bool = False
    meta: dict = field(default_factory=dict)


class TextProvider(ABC):
    name: str = "base"
    tier: str = "free"  # free | premium

    @abstractmethod
    def is_available(self) -> bool:
        ...

    @abstractmethod
    async def generate_text(
        self,
        prompt: str,
        *,
        system: str = "",
        max_tokens: int = 1200,
    ) -> TextGenerateResult:
        ...


class ImageProvider(ABC):
    name: str = "base"

    @abstractmethod
    def is_available(self) -> bool:
        ...

    @abstractmethod
    async def generate_image(
        self,
        prompt: str,
        *,
        width: int = 1024,
        height: int = 1024,
        **kwargs: object,
    ) -> ImageGenerateResult:
        ...
