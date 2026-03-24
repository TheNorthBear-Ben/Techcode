"""
Beemint.ai — Unified LLM Client (OpenAI-compatible)
"""
import json
import re
from typing import List, Dict, Optional, Any

from app.config import Config
from app.utils.logger import get_logger

logger = get_logger('llm')


class LLMClient:
    def __init__(self, api_key: str = None, base_url: str = None, model: str = None):
        from openai import OpenAI
        self.api_key = api_key or Config.LLM_API_KEY
        self.base_url = base_url or Config.LLM_BASE_URL
        self.model = model or Config.LLM_MODEL_NAME

        if not self.api_key:
            raise ValueError('LLM_API_KEY is not configured. Please set it in your .env file.')

        self.client = OpenAI(api_key=self.api_key, base_url=self.base_url)

    def chat(self, messages: List[Dict], temperature: float = 0.7, max_tokens: int = 4096,
             response_format=None) -> str:
        kwargs = dict(model=self.model, messages=messages, temperature=temperature, max_tokens=max_tokens)
        if response_format:
            kwargs['response_format'] = response_format

        response = self.client.chat.completions.create(**kwargs)
        content = response.choices[0].message.content or ''

        # Strip <think>...</think> tags from models that include them
        content = re.sub(r'<think>.*?</think>', '', content, flags=re.DOTALL).strip()
        return content

    def chat_json(self, messages: List[Dict], temperature: float = 0.3, max_tokens: int = 4096) -> Any:
        content = self.chat(messages, temperature=temperature, max_tokens=max_tokens)
        # Strip markdown code fences
        content = re.sub(r'^```(?:json)?\s*', '', content.strip())
        content = re.sub(r'\s*```$', '', content)
        try:
            return json.loads(content)
        except json.JSONDecodeError as e:
            raise ValueError(f'Invalid JSON from LLM: {e}\nContent: {content[:500]}')


def get_llm_client(boost: bool = False) -> LLMClient:
    """Get LLM client — optionally use boost model for fast tasks."""
    if boost and Config.LLM_BOOST_API_KEY and Config.LLM_BOOST_MODEL_NAME:
        return LLMClient(
            api_key=Config.LLM_BOOST_API_KEY,
            base_url=Config.LLM_BOOST_BASE_URL or Config.LLM_BASE_URL,
            model=Config.LLM_BOOST_MODEL_NAME
        )
    return LLMClient()
