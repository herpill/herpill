"""Client for an OpenAI-compatible chat API. The key stays on the server.

By default it talks to the Lovable AI Gateway. Any other provider with the same
format works too: set AI_BASE_URL, AI_API_KEY and AI_MODEL.
"""
import json
import os
import re

import requests

DEFAULT_URL = "https://ai.gateway.lovable.dev/v1"
DEFAULT_MODEL = "google/gemini-3.7-flash"


class AIError(Exception):
    """AI is not connected, is busy, or gave an unusable answer."""


def api_key() -> str:
    return os.environ.get("AI_API_KEY") or os.environ.get("LOVABLE_API_KEY") or ""


def configured() -> bool:
    return bool(api_key())


def ask_json(system: str, user, timeout: int = 30) -> dict:
    """Send one request and return the JSON object from the answer."""
    if not configured():
        raise AIError("AI is not connected")
    url = os.environ.get("AI_BASE_URL", DEFAULT_URL).rstrip("/") + "/chat/completions"
    body = {
        "model": os.environ.get("AI_MODEL", DEFAULT_MODEL),
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }
    try:
        response = requests.post(url, json=body, timeout=timeout,
                                 headers={"Authorization": f"Bearer {api_key()}"})
    except requests.RequestException as error:
        raise AIError("AI did not answer") from error
    if response.status_code == 429:
        raise AIError("AI is busy")
    elif response.status_code == 402:
        raise AIError("AI credits have run out")
    elif response.status_code != 200:
        raise AIError(f"AI returned status {response.status_code}")
    try:
        content = response.json()["choices"][0]["message"]["content"]
        data = json.loads(re.search(r"\{.*\}", content, re.S).group())
    except (ValueError, KeyError, IndexError, TypeError, AttributeError) as error:
        raise AIError("AI answer is not valid JSON") from error
    if not isinstance(data, dict):
        raise AIError("AI answer is not an object")
    return data
