from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

import ollama


class LLMError(RuntimeError):
    """Base error for planner model failures."""


@dataclass(frozen=True, slots=True)
class LLMResponse:
    content: str
    model: str


class LLMClient(ABC):
    """Minimal model interface used by DOOM subsystems."""

    @abstractmethod
    def generate(
        self,
        *,
        system: str,
        prompt: str,
    ) -> LLMResponse:
        raise NotImplementedError


class OllamaLLMClient(LLMClient):
    """Local Ollama implementation of the DOOM LLM interface."""

    def __init__(
        self,
        model: str = "qwen3:latest",
    ) -> None:
        model = model.strip()

        if not model:
            raise ValueError(
                "Model name cannot be empty."
            )

        self.model = model

    def generate(
        self,
        *,
        system: str,
        prompt: str,
    ) -> LLMResponse:

        try:
            response = ollama.chat(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": system,
                    },
                    {
                        "role": "user",
                        "content": prompt,
                    },
                ],
                format="json",
                options={
                    "temperature": 0.1,
                },
            )

        except Exception as exc:
            raise LLMError(
                f"Ollama generation failed: {exc}"
            ) from exc

        content = response.message.content

        if not content or not content.strip():
            raise LLMError(
                "Model returned an empty response."
            )

        return LLMResponse(
            content=content.strip(),
            model=self.model,
        )