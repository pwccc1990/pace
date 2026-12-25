"""可选的大模型网关：OpenAI 兼容接口。

配置来源：项目根目录的 config.json 的 "llm" 段（可用 PACE_CONFIG 指向别的配置文件）。
  enabled     是否启用（默认 true；但 api_key 为空时仍视为未配置）
  base_url    默认 https://api.deepseek.com/v1（或任何 OpenAI 兼容地址）
  api_key     密钥（留空则全部走模板/启发式兜底，程序照常可运行）
  model       默认 deepseek-chat
  temperature 默认 0.2
  timeout     单次请求超时秒数，默认 8
  max_tokens  单次输出上限默认值，默认 600
改完 config.json 自动生效（按 mtime 重载），无需重启服务。
网关职责：超时、重试 1 次、JSON 解析、连续 5 次失败熔断 5 分钟。
内容校验与降级由调用方（engine.py / placement.py）负责。
"""
import json
import time
import urllib.error
import urllib.request

from . import config

_BREAKER = {"fails": 0, "open_until": 0.0}
BREAKER_THRESHOLD = 5
BREAKER_SECONDS = 300


def enabled():
    return config.llm_key_ready()


def _base_url():
    return str(config.llm_settings().get("base_url") or "https://api.deepseek.com/v1").rstrip("/")


def model_name():
    return str(config.llm_settings().get("model") or "deepseek-chat")


def model_info():
    """给健康检查 / 启动日志 / 我的页面用，不含密钥。"""
    cfg = config.llm_settings()
    return {
        "enabled": config.llm_key_ready(cfg),
        "model": cfg.get("model") or "deepseek-chat",
        "base_url": cfg.get("base_url") or "https://api.deepseek.com/v1",
        "config_path": config.config_path(),
        "config_error": config.last_error(),
    }


def _timeout():
    try:
        return max(1.0, float(config.llm_settings().get("timeout") or 8))
    except (TypeError, ValueError):
        return 8.0


def _post(messages, max_tokens=None):
    cfg = config.llm_settings()
    limit = max_tokens or cfg.get("max_tokens") or 600
    body = json.dumps({
        "model": model_name(),
        "messages": messages,
        "temperature": float(cfg.get("temperature", 0.2)),
        "response_format": {"type": "json_object"},
        "max_tokens": int(limit),
    }).encode("utf-8")
    req = urllib.request.Request(
        _base_url() + "/chat/completions", data=body,
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + cfg["api_key"]},
    )
    with urllib.request.urlopen(req, timeout=_timeout()) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"]


def chat_json(system, user, max_tokens=600):
    """返回解析后的 dict；熔断、超时、非 JSON 一律返回 None，由调用方降级。"""
    if not enabled():
        return None
    if time.time() < _BREAKER["open_until"]:
        return None
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    for attempt in range(2):
        try:
            raw = _post(messages, max_tokens=max_tokens)
            parsed = json.loads(raw)
            if not isinstance(parsed, dict):
                raise ValueError("not an object")
            _BREAKER["fails"] = 0
            return parsed
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError, TypeError, json.JSONDecodeError) as e:
            _BREAKER["fails"] += 1
            if _BREAKER["fails"] >= BREAKER_THRESHOLD:
                _BREAKER["open_until"] = time.time() + BREAKER_SECONDS
                _BREAKER["fails"] = 0
                return None
            if attempt == 0:
                messages.append({"role": "assistant", "content": "{}"})
                messages.append({"role": "user", "content": f"上一次输出无效（{type(e).__name__}），请只返回合法 JSON。"})
    return None


def breaker_open():
    return time.time() < _BREAKER["open_until"]
