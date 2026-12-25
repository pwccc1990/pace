"""本机语音合成：优先调用 macOS 的 say（Samantha / Daniel 等系统语音）生成 m4a 并缓存。

浏览器内置的 SpeechSynthesis 在 macOS 上会按字母顺序挑到 Albert、Bad News、Bahh、Bells
这类旧版/彩蛋语音（或语音列表尚未加载完时空转），听起来就很怪。这里把朗读交给服务端，
用固定挑选的高质量语音生成音频文件，前端直接用 <audio> 播放；跨平台或生成失败时，
前端再回退到经过筛选的浏览器语音。
"""
import hashlib
import os
import re
import shutil
import subprocess
import threading

from . import repo

TTS_DIR = os.path.join(repo.DATA_DIR, "tts")
MAX_TEXT = 600

# 按优先级挑选的语音名（macOS say -v '?' 中的名字前缀匹配）
PREFERRED = {
    "us": ["Samantha", "Ava", "Allison", "Susan", "Zoe", "Evan", "Nathan", "Joelle",
           "Google US English", "Microsoft Aria", "Microsoft Zira", "Alex",
           "Eddy (英语（美国）)", "Flo (英语（美国）)", "Reed (英语（美国）)"],
    "uk": ["Daniel", "Serena", "Kate", "Oliver", "Arthur", "Martha",
           "Google UK English Female", "Google UK English Male",
           "Microsoft Sonia", "Microsoft Libby",
           "Eddy (英语（英国）)", "Flo (英语（英国）)", "Reed (英语（英国）)"],
}
# 明确排除的旧版/彩蛋语音，避免再被“按字母排序取第一个”坑到
BLOCKED = {"Albert", "Bad News", "Bahh", "Bells", "Boing", "Bubbles", "Cellos", "Wobble",
           "Good News", "Jester", "Organ", "Superstar", "Junior", "Kathy", "Ralph", "Fred",
           "Grandma", "Grandpa", "Rocko", "Shelley", "Sandy", "Trinoids", "Whisper", "Zarvox",
           "Bells", "Deranged", "Hysterical", "Pipe Organ"}

_lock = threading.Lock()
_voices_cache = None


def available():
    return bool(shutil.which("say"))


def _list_voices():
    """解析 `say -v '?'` → [{name, lang}]，结果缓存。"""
    global _voices_cache
    if _voices_cache is not None:
        return _voices_cache
    out = []
    try:
        raw = subprocess.run(["say", "-v", "?"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        raw = ""
    for line in raw.splitlines():
        m = re.match(r"^(.+?)\s+(en_[A-Z]{2})\s+#", line)
        if m:
            out.append({"name": m.group(1).strip(), "lang": m.group(2)})
    _voices_cache = out
    return out


def pick_voice(accent):
    """优先表命中就用；否则在同口音里挑第一个非彩蛋语音。"""
    accent = "uk" if accent == "uk" else "us"
    want = "en_GB" if accent == "uk" else "en_US"
    voices = [v for v in _list_voices() if v["lang"] == want and v["name"] not in BLOCKED]
    for pref in PREFERRED[accent]:
        for v in voices:
            if v["name"] == pref:
                return v["name"]
        for v in voices:
            if v["name"].startswith(pref):
                return v["name"]
    for v in voices:
        if not any(bad in v["name"] for bad in BLOCKED):
            return v["name"]
    return None


def _cache_path(text, accent, wpm):
    key = f"{accent}|{wpm}|{text}".encode("utf-8")
    return os.path.join(TTS_DIR, hashlib.sha1(key).hexdigest()[:24] + ".m4a")


def wpm_of(rate):
    """把前端 0.7–1.2 的倍率映射为每分钟词数，默认约 175。"""
    try:
        r = float(rate)
    except (TypeError, ValueError):
        r = 0.95
    r = max(0.6, min(1.25, r))
    return int(round(178 * r))


def synthesize(text, accent="us", rate=0.95):
    """返回 (文件路径, 是否为新生成)；失败抛 RuntimeError。"""
    text = re.sub(r"\s+", " ", (text or "").strip())
    if not text:
        raise ValueError("空文本")
    if len(text) > MAX_TEXT:
        text = text[:MAX_TEXT]
    accent = "uk" if accent == "uk" else "us"
    wpm = wpm_of(rate)
    path = _cache_path(text, accent, wpm)
    if os.path.isfile(path) and os.path.getsize(path) > 0:
        return path, False
    if not available():
        raise RuntimeError("本机没有 say 命令")
    voice = pick_voice(accent)
    if not voice:
        raise RuntimeError(f"本机没有可用的 {accent} 英文语音")
    os.makedirs(TTS_DIR, exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    with _lock:
        if os.path.isfile(path) and os.path.getsize(path) > 0:
            return path, False
        cmd = ["say", "-v", voice, "-r", str(wpm), "--file-format=m4af", "--data-format=aac",
               "-o", tmp, text]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if proc.returncode != 0 or not os.path.isfile(tmp) or os.path.getsize(tmp) == 0:
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise RuntimeError("say 合成失败：" + (proc.stderr or "").strip()[:200])
        os.replace(tmp, path)
    return path, True


def clear_cache():
    removed = 0
    if os.path.isdir(TTS_DIR):
        for name in os.listdir(TTS_DIR):
            try:
                os.remove(os.path.join(TTS_DIR, name))
                removed += 1
            except OSError:
                pass
    return removed
