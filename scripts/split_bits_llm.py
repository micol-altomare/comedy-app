#!/usr/bin/env python3
"""
Split a special into bits with an LLM, from timed lines (subtitles or a transcript).

Used by subtitle_bits.py. The timed text is sent to the model and then dropped.
Nothing returned or saved contains the comedian's words: only titles, descriptions
in our own words, keywords and start times.

Which model runs it (LLM_PROVIDER):
  ollama     (default) a free open model on this computer through Ollama. Nothing leaves the machine.
             Install Ollama, then `ollama pull qwen3:30b`. Set LLM_MODEL to use another model.
  openai     any OpenAI-compatible server: LM Studio, vLLM, or a hosted open model
             (OpenRouter, Groq …). Set LLM_BASE_URL, LLM_MODEL and, if it needs one, LLM_API_KEY.
"""
import json
import os
import re
import urllib.error
import urllib.request

PROVIDER = (os.environ.get("LLM_PROVIDER") or "ollama").lower()  # empty counts as unset
DEFAULT_MODEL = {"ollama": "qwen3:30b", "openai": ""}
MODEL = os.environ.get("LLM_MODEL") or DEFAULT_MODEL.get(PROVIDER, "")
OLLAMA_HOST = (os.environ.get("OLLAMA_HOST") or "http://localhost:11434").rstrip("/")
if not OLLAMA_HOST.startswith("http"):
    OLLAMA_HOST = f"http://{OLLAMA_HOST}"
# Ollama's context window. If the prompt is longer, Ollama silently drops the start of it,
# instructions included, so ask_llm refuses instead. 80 min of subtitles is about 20k tokens.
NUM_CTX = int(os.environ.get("LLM_NUM_CTX") or 32768)

PROMPT = """You are cataloging a stand-up special for Bitgraph.

Special: {comedian} — {title}

Below are the special's timed lines, as [m:ss] text. Split the special into bits.

Rules:
- One premise or topic = one bit. A long story with several jokes is still one bit.
- A callback belongs to the bit it calls back to, unless it is the closer.
- Aim for 8–20 bits in an hour. Skip the walk-on and applause.
- startSec: the time of the line where the bit starts, in seconds.
- title: 2–5 plain words, no punchline.{hint}
- description: 1–2 sentences in YOUR OWN WORDS describing the premise. Never the punchline. Never quote the comedian.
- keywords: 3–6 lowercase words a fan might search for: topics, names, objects, places. No quotes.
- If a boundary is unclear, add "needs_check": true.

Return ONLY a JSON array: [{{"title", "description", "keywords", "startSec", "needs_check"?}}]

Timed lines:
{lines}
"""

HINT = """
- The comedian's own track titles are below, in order. Use them as the bit titles and boundaries
  wherever they fit, and find where each one starts in the timed lines:
{titles}"""


def fmt(sec: float) -> str:
    sec = int(sec)
    return f"{sec // 60}:{sec % 60:02d}"


def split_into_bits(cues: list[tuple[float, str]], comedian: str, title: str,
                    hint_titles: list[str] | None = None) -> list[dict]:
    """cues: [(start_seconds, text), ...]. Returns bits without any source text."""
    lines = "\n".join(f"[{fmt(t)}] {txt}" for t, txt in cues)
    hint = HINT.format(titles="\n".join(f"  {i}. {t}" for i, t in enumerate(hint_titles, 1))) if hint_titles else ""
    text = ask_llm(PROMPT.format(comedian=comedian, title=title, hint=hint, lines=lines))
    return clean(parse_json_array(text), max_sec=cues[-1][0] if cues else None)


def llm_name() -> str:
    return f"{PROVIDER}:{MODEL}"


def llm_ready() -> tuple[bool, str]:
    """Can the LLM steps run? Returns (ready, what to do if not)."""
    if PROVIDER == "ollama":
        try:
            with urllib.request.urlopen(f"{OLLAMA_HOST}/api/tags", timeout=3) as r:
                names = {m["name"] for m in json.load(r).get("models", [])}
        except (urllib.error.URLError, OSError):
            return False, "start Ollama (ollama.com), or set LLM_PROVIDER"
        if MODEL not in names and f"{MODEL}:latest" not in names:
            return False, f"run `ollama pull {MODEL}`, or set LLM_MODEL to one of: {', '.join(sorted(names)) or 'none pulled yet'}"
        return True, ""
    if PROVIDER == "openai":
        return (True, "") if os.environ.get("LLM_BASE_URL") and MODEL else (False, "set LLM_BASE_URL and LLM_MODEL")
    return False, f"LLM_PROVIDER must be ollama or openai, not {PROVIDER!r}"


def _post(url: str, body: dict, headers: dict, timeout: int) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"content-type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"LLM request failed ({e.code}): {e.read().decode(errors='replace')[:300]}")


def ask_llm(prompt: str, max_tokens: int = 16000) -> str:
    ready, fix = llm_ready()
    if not ready:
        raise SystemExit(f"The LLM step can't run: {fix}.")

    if PROVIDER == "ollama":
        est = len(prompt) // 3  # rough: English subtitles run about 3–4 characters per token
        if est + 4000 > NUM_CTX:
            raise SystemExit(f"The prompt is about {est} tokens, too long for LLM_NUM_CTX={NUM_CTX}. "
                             f"Raise LLM_NUM_CTX if {MODEL} supports more.")
        out = _post(f"{OLLAMA_HOST}/api/chat", {
            "model": MODEL, "stream": False,
            "messages": [{"role": "user", "content": prompt}],
            "options": {"num_ctx": NUM_CTX, "num_predict": max_tokens, "temperature": 0},
        }, {}, timeout=1800)  # local models are slow on long input; give them time
        text = out["message"]["content"]
    else:
        key = os.environ.get("LLM_API_KEY")
        out = _post(f"{os.environ['LLM_BASE_URL'].rstrip('/')}/chat/completions", {
            "model": MODEL, "max_tokens": max_tokens, "temperature": 0,
            "messages": [{"role": "user", "content": prompt}],
        }, {"authorization": f"Bearer {key}"} if key else {}, timeout=900)
        text = out["choices"][0]["message"]["content"] or ""
    # Reasoning models (Qwen3, DeepSeek-R1 …) may put their thinking in the reply.
    return re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()


def parse_json_array(text: str) -> list[dict]:
    # Open models often wrap the JSON in prose or ``` fences: take the first array of objects that parses.
    decoder = json.JSONDecoder()
    for m in re.finditer(r"\[", text):
        try:
            value, _ = decoder.raw_decode(text, m.start())
        except json.JSONDecodeError:
            continue
        if isinstance(value, list) and value and all(isinstance(v, dict) for v in value):
            return value
    raise ValueError(f"Model did not return a JSON array of bits. It said: {text[:300]!r}")


def clean(raw: list[dict], max_sec: float | None = None) -> list[dict]:
    """Validate, sort and number the bits. Drops anything malformed."""
    bits = []
    for b in raw:
        try:
            start = int(b["startSec"])
            t, d = str(b["title"]).strip(), str(b["description"]).strip()
        except (KeyError, TypeError, ValueError):
            continue
        if not t or not d or start < 0 or (max_sec is not None and start > max_sec + 5):
            continue
        bits.append({
            "title": t,
            "description": d,
            "keywords": [str(k).lower().strip() for k in b.get("keywords", [])][:6],
            "startSec": start,
            "timePrecision": "exact",
            "source": "subtitles",
            **({"needs_check": True} if b.get("needs_check") else {}),
        })
    bits.sort(key=lambda x: x["startSec"])
    for i, b in enumerate(bits, 1):
        b["order"] = i
    return bits
