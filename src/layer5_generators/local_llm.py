from __future__ import annotations

import requests
from dataclasses import dataclass
from typing import Optional

from config.settings import (
    LOCAL_LLM_BASE_URL,
    LOCAL_LLM_MODEL,
    LOCAL_LLM_TIMEOUT,
    LOCAL_LLM_TEMPERATURE,
)


@dataclass
class LocalLLMConfig:
    base_url: str = LOCAL_LLM_BASE_URL
    model: str = LOCAL_LLM_MODEL
    timeout: int = LOCAL_LLM_TIMEOUT
    temperature: float = LOCAL_LLM_TEMPERATURE

class LocalLLMClient:
    def __init__(self, config: Optional[LocalLLMConfig] = None):
        self.config = config or LocalLLMConfig()

    def generate(self, prompt: str, system: Optional[str] = None) -> str:
        full_prompt = prompt if not system else f"System: {system}\n\n{prompt}"

        response = requests.post(
            f"{self.config.base_url}/api/generate",
            json={
                "model": self.config.model,
                "prompt": full_prompt,
                "stream": False,
                "options": {
                    "temperature": self.config.temperature
                }
            },
            timeout = self.config.timeout,
        )
        response.raise_for_status()
        data = response.json()
        return data.get("response", "").strip()