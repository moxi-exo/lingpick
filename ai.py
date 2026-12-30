"""Optional OpenAI-compatible Chat Completions translation."""
import json
import re
import socket
import urllib.error
import urllib.parse
import urllib.request

from packs import Notice


NAMES = {"zh":"Simplified Chinese", "en":"English", "ja":"Japanese", "ko":"Korean",
         "fr":"French", "de":"German", "es":"Spanish", "it":"Italian", "pt":"Portuguese"}

SYSTEM = (
    "You are a precise translation engine. The user sends a JSON object with an array named "
    "\"items\". {direction} Return only a JSON object of the form {{\"translations\":[\"...\","
    "\"...\"]}} with exactly {count} strings in the same order. Do not add explanations, markdown "
    "fences, numbering or extra keys. Do not merge or split items. Keep numbers, punctuation, "
    "inline placeholders, URLs and line breaks. Items may be OCR text fragments; translate their "
    "meaning without adding content that is not present."
)


def _direction(source, target):
    language = NAMES.get(target, target)
    if source == "auto":
        return ("No source language is specified. Identify the language of each item independently "
                f"and translate it into {language}. Items in one batch may use different languages, "
                "so do not assume one source language for the whole batch or infer it from the "
                "script alone. Only leave an item unchanged when it is already written entirely in "
                f"{language} or has no words.")
    return (f"Translate every item from {NAMES.get(source, source)} to {language}. "
            f"If an item is already in {language} or has no words, return it unchanged.")


def endpoint(address):
    """Accept a base URL or a full /chat/completions URL and return the latter."""
    address = (address or "").strip()
    if not address:
        raise Notice("请先在「AI 翻译」填写 API 地址。")
    try:
        parsed = urllib.parse.urlparse(address)
    except ValueError:
        raise Notice("AI 接口地址格式不正确。") from None
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        raise Notice("AI 接口地址需要以 http:// 或 https:// 开头，并包含主机名。")
    path = parsed.path.rstrip("/")
    if not path:
        path = "/v1/chat/completions"
    elif not path.endswith("/chat/completions"):
        path += "/chat/completions"
    return urllib.parse.urlunparse((parsed.scheme, parsed.netloc, path, "", parsed.query, ""))


def settings_problem(cfg):
    if not (cfg.get("ai_url") or "").strip():
        return "请先在「AI 翻译」填写 API 地址。"
    if not (cfg.get("ai_model") or "").strip():
        return "请先在「AI 翻译」填写模型名称。"
    return None


def _error_detail(exc):
    try:
        raw = exc.read(65536)
    except (OSError, ValueError):
        return ""
    if not raw:
        return ""
    try:
        value = json.loads(raw.decode("utf-8", "replace"))
    except ValueError:
        return " ".join(raw.decode("utf-8", "replace").split())[:220]
    if isinstance(value, dict):
        error = value.get("error")
        if isinstance(error, dict):
            message = error.get("message") or error.get("code")
        else:
            message = error or value.get("message") or value.get("detail")
        if message:
            return " ".join(str(message).split())[:220]
    return " ".join(raw.decode("utf-8", "replace").split())[:220]


def _http_error(exc):
    hints = {400:"请求参数有误", 401:"API 密钥无效或未授权", 403:"API 密钥无权访问该模型",
             404:"接口地址或模型名称不正确", 429:"请求过于频繁或额度不足"}
    text = f"AI 接口返回错误（HTTP {exc.code}）"
    if exc.code in hints:
        text += "：" + hints[exc.code]
    detail = _error_detail(exc)
    if detail:
        text += " — " + detail
    return Notice(text)


def complete(cfg, messages, timeout=45):
    """Send one non-streaming chat completion request and return its text content."""
    problem = settings_problem(cfg)
    if problem:
        raise Notice(problem)
    address = endpoint(cfg.get("ai_url"))
    body = json.dumps({"model": (cfg.get("ai_model") or "").strip(), "messages": messages,
                       "stream": False}, ensure_ascii=False).encode("utf8")
    headers = {"Content-Type":"application/json", "Accept":"application/json",
               "User-Agent":"LingPick/1.21"}
    key = (cfg.get("ai_key") or "").strip()
    if key:
        headers["Authorization"] = "Bearer " + key
    request = urllib.request.Request(address, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read(4 * 1024 * 1024 + 1)
    except urllib.error.HTTPError as exc:
        raise _http_error(exc) from None
    except urllib.error.URLError as exc:
        if isinstance(exc.reason, socket.timeout):
            raise Notice("AI 接口响应超时，请稍后重试。") from None
        raise Notice("无法连接 AI 接口，请检查网络和 API 地址。") from None
    except (TimeoutError, socket.timeout):
        raise Notice("AI 接口响应超时，请稍后重试。") from None
    except ValueError:
        raise Notice("AI 接口地址格式不正确，请检查 API 地址。") from None
    except OSError:
        raise Notice("无法连接 AI 接口，请检查网络和 API 地址。") from None
    if len(raw) > 4 * 1024 * 1024:
        raise Notice("AI 接口返回内容过大。")
    try:
        reply = json.loads(raw.decode("utf-8", "replace"))
    except ValueError:
        raise Notice("AI 接口返回了无法解析的数据，请确认它兼容 OpenAI Chat Completions。") from None
    if isinstance(reply, dict) and reply.get("error"):
        error = reply["error"]
        detail = error.get("message") if isinstance(error, dict) else str(error)
        raise Notice("AI 接口返回错误" + ("：" + str(detail)[:220] if detail else "。"))
    choices = reply.get("choices") if isinstance(reply, dict) else None
    if not isinstance(choices, list) or not choices:
        raise Notice("AI 接口没有返回译文，请确认模型名称和接口类型。")
    message = choices[0].get("message") if isinstance(choices[0], dict) else None
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, list):
        content = "".join(str(part.get("text","")) for part in content
                          if isinstance(part, dict) and part.get("type") in ("text","output_text"))
    if content is None and isinstance(choices[0], dict):
        content = choices[0].get("text")
    if not isinstance(content, str) or not content.strip():
        raise Notice("AI 接口没有返回译文，请确认模型名称和接口类型。")
    return content.strip()


def _list_value(value, count):
    if isinstance(value, list) and len(value) == count and all(isinstance(item, str) for item in value):
        return value
    if isinstance(value, dict):
        for key in ("translations", "translation", "items", "results", "result", "data"):
            if key in value:
                found = _list_value(value[key], count)
                if found is not None:
                    return found
        for item in value.values():
            found = _list_value(item, count)
            if found is not None:
                return found
    return None


def parse_translations(text, count):
    """Extract exactly count strings from the model output, or raise a readable Notice."""
    value = (text or "").strip()
    candidates = [value]
    candidates.extend(match.group(1).strip()
                      for match in re.finditer(r"```(?:json|JSON)?\s*(.*?)```", value, re.S))
    for left, right in (("{", "}"), ("[", "]")):
        start, end = value.find(left), value.rfind(right)
        if start != -1 and end > start:
            candidates.append(value[start:end+1])
    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
        except (ValueError, TypeError):
            continue
        found = _list_value(parsed, count)
        if found is not None:
            return [item.strip() for item in found]
    plain = [line.strip() for line in value.splitlines() if line.strip()]
    if len(plain) == count and count > 1:
        return plain
    raise Notice("AI 返回的译文格式不正确，请重试或更换模型。")


def _batches(items, max_chars=4000, max_items=40):
    batch, size = [], 0
    for item in items:
        if batch and (len(batch) >= max_items or size + len(item) > max_chars):
            yield batch
            batch, size = [], 0
        batch.append(item)
        size += len(item)
    if batch:
        yield batch


def _chat(batch, source, target, cfg):
    prompt = SYSTEM.format(direction=_direction(source, target), count=len(batch))
    text = complete(cfg, [
        {"role":"system", "content":prompt},
        {"role":"user", "content":json.dumps({"items":batch}, ensure_ascii=False)}])
    return parse_translations(text, len(batch))


def translate_ai(lines, source, target, cfg, active=lambda: True):
    """Translate Line objects with the configured API, preserving order and batch results."""
    result = [line.text for line in lines]
    groups = {}
    for index, line in enumerate(lines):
        # Local detect() only knows CJK scripts; in auto mode the model must see every
        # language, including Latin-script text that is also the target (e.g. English).
        if any(ch.isalpha() for ch in line.text) and (source == "auto" or source != target):
            groups.setdefault(source, []).append(index)
    for src, indices in groups.items():
        unique = list(dict.fromkeys(result[index] for index in indices))
        mapping = {}
        for batch in _batches(unique):
            if not active():
                return []
            translated = _chat(batch, src, target, cfg)
            if len(translated) != len(batch):
                raise Notice("AI 返回的译文数量不正确，请重试或更换模型。")
            if not all(translated):
                raise Notice("AI 返回了空译文，请重试或更换模型。")
            if not active():
                return []
            mapping.update(zip(batch, translated))
        for index in indices:
            result[index] = mapping[result[index]]
    return result


def ping(cfg):
    """Small round-trip used by the settings page's connection test."""
    reply = complete(cfg, [{"role":"user", "content":"Reply with exactly: OK"}], timeout=30)
    return " ".join(reply.split())[:80]
