import os, logging, json, re, requests
from typing import Dict, Any
from ..config import  settings
logger = logging.getLogger(__name__)

class LlmClient:
    def __init__(self):
        self.router_url = settings.OPENAI_ROUTER_URL
        self.router_key = settings.OPENAI_ROUTER_KEY
        self.model = settings.LLM_MODEL
        self.responses: Dict[str, str] = {}

    def call_llm(self, prompt: str, temperature: float = 0.0, max_tokens: int = 1500) -> str:
        """
        Calls LLM synchronously using a blocking HTTP client (requests).
        """
        cached_response = self.responses.get(prompt)
        if cached_response:
            return cached_response

        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temperature,
            "max_tokens": max_tokens
        }

        headers = {
            "Authorization": f"Bearer {self.router_key}",
            "Content-Type": "application/json"
        }

        try:
            response = requests.post(self.router_url, json=payload, headers=headers, timeout=30)
            if response.status_code == 200:
                data = response.json()
                result=data["choices"][0]["message"]["content"].strip()
                self.responses[prompt] = result
                return result
            else:
                raise Exception(f"LLM API Error: {response.status_code} - {response.text}")

        except requests.RequestException as e:
            raise Exception(f"HTTP Request failed: {str(e)}")