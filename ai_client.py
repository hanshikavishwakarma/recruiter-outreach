"""Calls to Gemini, Groq and OpenRouter with fallback."""

import requests

from settings import env

TIMEOUT = 60
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


def ask_gemini(prompt):
    url = GEMINI_URL.format(env("GEMINI_MODEL", "gemini-3.6-flash"))
    response = requests.post(
        url,
        headers={"x-goog-api-key": env("GEMINI_API_KEY")},
        json={"contents": [{"parts": [{"text": prompt}]}]},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    return response.json()["candidates"][0]["content"]["parts"][0]["text"]


def ask_chat_api(url, key, model, prompt):
    response = requests.post(
        url,
        headers={"Authorization": f"Bearer {key}"},
        json={"model": model, "messages": [{"role": "user", "content": prompt}]},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]


def ask_groq(prompt):
    return ask_chat_api(GROQ_URL, env("GROQ_API_KEY"),
                        env("GROQ_MODEL", "openai/gpt-oss-120b"), prompt)


def ask_openrouter(prompt):
    return ask_chat_api(OPENROUTER_URL, env("OPENROUTER_API_KEY"),
                        env("OPENROUTER_MODEL", "openrouter/free"), prompt)


PROVIDERS = [
    ("GEMINI_API_KEY", ask_gemini),
    ("GROQ_API_KEY", ask_groq),
    ("OPENROUTER_API_KEY", ask_openrouter),
]


def generate(prompt, parse=str.strip, providers=PROVIDERS):
    """Try each configured provider until one gives a usable answer."""
    for key_name, ask in providers:
        if not env(key_name):
            continue
        try:
            return parse(ask(prompt))
        except Exception as error:
            print(f"  {ask.__name__} failed: {error}")
    return None
