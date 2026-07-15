from __future__ import annotations

import requests
from dataclasses import dataclass
from typing import Optional


@dataclass
class LocalLLMConfig:
    base_url: str = "http://localhost:11434"
    model: str = "llama3.2:3b"
    timeout: int = 120
    temperature: float = 0.1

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