"""Local LLM client (Ollama HTTP API)."""
import json
import requests


class LLMError(Exception):
    pass


def _body(messages, cfg, stream):
    return {"model": cfg["LLM_MODEL"], "messages": messages, "stream": stream, "keep_alive": "30m",
            "options": {"temperature": 0.2, "num_ctx": 4096, "num_predict": 700}}


def _post(messages, cfg, stream):
    url = cfg["OLLAMA_URL"].rstrip("/") + "/api/chat"
    try:
        r = requests.post(url, json=_body(messages, cfg, stream), timeout=cfg["LLM_TIMEOUT"], stream=stream)
    except requests.ConnectionError:
        raise LLMError("Cannot reach the local LLM server (Ollama). Start it with 'sudo systemctl start ollama'.")
    except requests.Timeout:
        raise LLMError("The local LLM took too long to answer.")
    if r.status_code == 404:
        raise LLMError(f"Model '{cfg['LLM_MODEL']}' is not installed. Run: ollama pull {cfg['LLM_MODEL']}")
    if not r.ok:
        raise LLMError(f"LLM server error {r.status_code}: {r.text[:200]}")
    return r


def chat(messages, cfg):
    text = (_post(messages, cfg, False).json().get("message") or {}).get("content", "").strip()
    if not text:
        raise LLMError("The LLM returned an empty answer.")
    return text


def chat_stream(messages, cfg):
    """Yield text pieces as the model writes them."""
    r = _post(messages, cfg, True)
    try:
        for line in r.iter_lines():
            if not line:
                continue
            d = json.loads(line)
            if d.get("error"):
                raise LLMError(d["error"])
            piece = (d.get("message") or {}).get("content", "")
            if piece:
                yield piece
            if d.get("done"):
                break
    except requests.RequestException:
        raise LLMError("Connection to the local LLM was interrupted.")
