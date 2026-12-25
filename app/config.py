"""项目配置：从 config.json 读取（路径可用 PACE_CONFIG 覆盖，默认项目根目录下的 config.json）。

- 文件不存在时使用内置默认值（大模型未配置，走模板/本地量规）。
- 文件改动后按 mtime 自动重载，改完配置无需重启服务。
- 密钥只放在本机 config.json 里，不要提交到代码仓库或分享出去。
"""
import json
import os

from . import repo

DEFAULT = {
    "llm": {
        "enabled": True,
        "base_url": "https://api.deepseek.com/v1",
        "api_key": "",
        "model": "deepseek-chat",
        "temperature": 0.2,
        "timeout": 8,
        "max_tokens": 600,
    }
}

# 视为“还没填”的占位密钥
_PLACEHOLDER_KEYS = {"", "sk-...", "sk-xxx", "your-api-key", "你的密钥", "api-key"}

_cache = {"path": None, "mtime": None, "data": None, "error": None}


def config_path():
    return os.environ.get("PACE_CONFIG") or os.path.join(repo.ROOT_DIR, "config.json")


def _merge(base, patch):
    if not isinstance(patch, dict):
        return base
    out = dict(base)
    for k, v in patch.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load(force=False):
    """返回合并了默认值的配置 dict；解析失败时返回上次有效值或默认值。"""
    path = config_path()
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        mtime = None
    if not force and _cache["path"] == path and _cache["mtime"] == mtime and _cache["data"] is not None:
        return _cache["data"]
    data = DEFAULT
    error = None
    if mtime is not None:
        try:
            with open(path, encoding="utf-8") as f:
                raw = json.load(f)
            if not isinstance(raw, dict):
                raise ValueError("顶层应为 JSON 对象")
            data = _merge(DEFAULT, raw)
        except (OSError, ValueError) as e:
            error = f"{type(e).__name__}: {e}"
            if _cache["data"] is not None and _cache["path"] == path:
                data = _cache["data"]
    _cache.update({"path": path, "mtime": mtime, "data": data, "error": error})
    return data


def last_error():
    return _cache.get("error")


def llm_settings():
    """大模型配置（只读副本），api_key 已去空白。"""
    cfg = dict(load().get("llm") or {})
    cfg["api_key"] = str(cfg.get("api_key") or "").strip()
    return cfg


def llm_key_ready(cfg=None):
    cfg = cfg if cfg is not None else llm_settings()
    key = cfg.get("api_key", "")
    return bool(key) and key.lower() not in _PLACEHOLDER_KEYS and cfg.get("enabled", True) is not False
