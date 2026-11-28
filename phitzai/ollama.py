from __future__ import annotations
import json, time
import requests
from . import config


class OllamaError(Exception):
    pass


def _nomic(model=None) -> bool:
    return "nomic" in (model or config.EMBED_MODEL).lower()


def installed() -> list:
    try:
        r = requests.get(config.OLLAMA_URL + "/api/tags", timeout=3); r.raise_for_status()
        return [m.get("name", "") for m in r.json().get("models", [])]
    except Exception:
        return []


def _has(names, model) -> bool:
    return any(n == model or n == model + ":latest" or (":" not in model and n.split(":")[0] == model) for n in names)


def status() -> dict:
    """{'server': bool, 'chat': bool, 'embed': bool}"""
    try:
        requests.get(config.OLLAMA_URL + "/api/tags", timeout=3).raise_for_status()
    except Exception:
        return {"server": False, "chat": False, "embed": False}
    names = installed()
    return {"server": True, "chat": _has(names, config.CHAT_MODEL), "embed": _has(names, config.EMBED_MODEL)}


def _embed(texts: list) -> list:
    try:
        r = requests.post(config.OLLAMA_URL + "/api/embed", timeout=600,
                          json={"model": config.EMBED_MODEL, "input": texts, "keep_alive": config.KEEP_ALIVE})
        if r.status_code == 404:
            raise OllamaError("Embedding model is still downloading")
        r.raise_for_status()
        return r.json()["embeddings"]
    except OllamaError:
        raise
    except Exception as e:
        raise OllamaError(f"AI engine not ready ({type(e).__name__})")


def embed_docs(texts: list) -> list:
    return _embed([("search_document: " + t) if _nomic() else t for t in texts])


def embed_query(text: str) -> list:
    return _embed([("search_query: " + text) if _nomic() else text])[0]


def chat_stream(messages: list, model: str | None = None, temperature: float | None = None):
    temperature = config.CHAT_TEMPERATURE if temperature is None else temperature
    payload = {"model": model or config.CHAT_MODEL, "messages": messages, "stream": True,
               "keep_alive": config.KEEP_ALIVE, "options": {"num_ctx": config.NUM_CTX, "temperature": temperature}}
    try:
        with requests.post(config.OLLAMA_URL + "/api/chat", json=payload, stream=True, timeout=(5, 900)) as r:
            if r.status_code == 404:
                raise OllamaError("The AI model is still downloading (first start only). Try again in a few minutes.")
            r.raise_for_status()
            for line in r.iter_lines():
                if not line:
                    continue
                d = json.loads(line)
                if d.get("error"):
                    raise OllamaError(d["error"])
                c = d.get("message", {}).get("content")
                if c:
                    yield c
                if d.get("done"):
                    break
    except OllamaError:
        raise
    except requests.RequestException as e:
        raise OllamaError(f"AI engine not reachable ({type(e).__name__}). It may still be starting.")


def warm_forever():
    """Wait for the models, then load them into memory with the same settings real requests use."""
    while True:
        s = status()
        if s["server"] and s["chat"] and s["embed"]:
            break
        time.sleep(5)
    try:
        requests.post(config.OLLAMA_URL + "/api/generate", timeout=900,
                      json={"model": config.CHAT_MODEL, "prompt": "", "stream": False, "keep_alive": config.KEEP_ALIVE,
                            "options": {"num_ctx": config.NUM_CTX}})
        _embed(["warm up"])
    except Exception:
        pass


def unload_chat() -> None:
    try:
        requests.post(config.OLLAMA_URL + "/api/generate", timeout=15,
                      json={"model": config.CHAT_MODEL, "prompt": "", "stream": False, "keep_alive": 0})
    except Exception:
        pass


def warm_chat() -> None:
    try:
        requests.post(config.OLLAMA_URL + "/api/generate", timeout=900,
                      json={"model": config.CHAT_MODEL, "prompt": "", "stream": False, "keep_alive": config.KEEP_ALIVE,
                            "options": {"num_ctx": config.NUM_CTX}})
    except Exception:
        pass
