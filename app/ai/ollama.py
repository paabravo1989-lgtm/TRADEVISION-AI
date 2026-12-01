import requests

def explain_with_ollama(signal: dict, base_url: str = "http://localhost:11434",
                        model: str = "qwen3:4b", timeout: int = 45) -> str:
    """Local explanation only; model output must never execute trades."""
    response = requests.post(
        f"{base_url.rstrip('/')}/api/generate",
        json={"model": model, "prompt": f"Explica esta señal de forma prudente, sin inventar datos: {signal}", "stream": False},
        timeout=timeout,
    )
    response.raise_for_status()
    return response.json().get("response", "")
