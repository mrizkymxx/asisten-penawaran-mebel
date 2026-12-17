"""Klien Gemini REST minimal. Kunci dibaca dari .env Hermes, tidak pernah dicetak."""
import json, os, time, urllib.request
ENV = "C:/Users/M RIZKY/AppData/Local/hermes/.env"
MODEL = "gemini-3.5-flash-lite"

def _key():
    for line in open(ENV, encoding="utf-8"):
        if line.startswith(("GEMINI_API_KEY=", "GOOGLE_API_KEY=")):
            return line.split("=", 1)[1].strip().strip('"')
    raise RuntimeError("API key tidak ada")

_last = [0.0]
GAP = 4.5  # detik antar panggilan (batas kuota gratis)

def chat(system, user, temperature=0.2, model=MODEL, retries=8):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {"systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"temperature": temperature}}
    for a in range(retries):
        wait = GAP - (time.time() - _last[0])
        if wait > 0: time.sleep(wait)
        _last[0] = time.time()
        try:
            req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", "x-goog-api-key": _key()})
            t = time.time(); r = json.load(urllib.request.urlopen(req, timeout=40))
            txt = "".join(p.get("text", "") for p in r["candidates"][0]["content"]["parts"])
            u = r.get("usageMetadata", {})
            return txt.strip(), time.time() - t, u.get("promptTokenCount", 0), u.get("candidatesTokenCount", 0)
        except Exception as e:
            if a == retries - 1: raise
            time.sleep(min(60, 10 * (a + 1)))


# ---- DeepSeek lewat Sandbase (OpenAI-compatible) ----
DS_MODEL = "deepseek/deepseek-v4.1-flash:free"

def _env(name):
    for line in open(ENV, encoding="utf-8"):
        if line.startswith(name + "="):
            return line.split("=", 1)[1].strip().strip('"')

def chat_ds(system, user, temperature=0.2, model=DS_MODEL, retries=8):
    url = _env("SANDBASE_BASE_URL") + "/chat/completions"
    body = {"model": model, "temperature": temperature,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    for a in range(retries):
        try:
            req = urllib.request.Request(url, json.dumps(body).encode(),
                                         {"Content-Type": "application/json", "Authorization": "Bearer " + _env("SANDBASE_API_KEY")})
            t = time.time(); r = json.load(urllib.request.urlopen(req, timeout=120))
            u = r.get("usage", {})
            return r["choices"][0]["message"]["content"].strip(), time.time() - t, u.get("prompt_tokens", 0), u.get("completion_tokens", 0)
        except Exception:
            if a == retries - 1: raise
            time.sleep(min(60, 10 * (a + 1)))

PROVIDER = "deepseek"
_gemini_chat = chat
def chat(system, user, temperature=0.2, **kw):
    if PROVIDER == "deepseek":
        return chat_ds(system, user, temperature)
    return _gemini_chat(system, user, temperature, **kw)
MODEL_AKTIF = DS_MODEL
