"""HTTP 服务：标准库 ThreadingHTTPServer，无第三方依赖。

运行：python3 -m app.server [--port 8765]
打开：http://127.0.0.1:8765
"""
import argparse
import json
import mimetypes
import os
import re
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import config, content, engine, placement, repo, service, tts
from .service import ApiError

WEB_DIR = os.path.join(repo.ROOT_DIR, "web")
MAX_BODY = 8 * 1024 * 1024

ROUTES = []


class RawResponse:
    """非 JSON 响应（音频等二进制），由 _api 直接写出。"""

    def __init__(self, data, ctype, headers=None):
        self.data = data
        self.ctype = ctype
        self.headers = headers or {}


def route(method, pattern):
    def deco(fn):
        ROUTES.append((method, re.compile("^" + pattern + "$"), fn))
        return fn
    return deco


# ------------------------------------------------------------------ API 路由
@route("GET", "/api/bootstrap")
def r_bootstrap(conn, m, body):
    return service.bootstrap(conn)


@route("POST", "/api/login")
def r_login(conn, m, body):
    return service.login(conn, body.get("nickname"))


@route("PUT", "/api/goals")
def r_goals(conn, m, body):
    return service.save_goals(conn, body)


@route("POST", "/api/placement/init")
def r_placement_init(conn, m, body):
    return service.placement_init(conn)


@route("GET", "/api/today")
def r_today(conn, m, body):
    return service.today_view(conn)


@route("POST", "/api/tasks/([\w-]+)/start")
def r_task_start(conn, m, body):
    return service.start_task(conn, m.group(1))


@route("POST", "/api/tasks/([\w-]+)/skip")
def r_task_skip(conn, m, body):
    return service.skip_task(conn, m.group(1))


@route("GET", "/api/tasks/([\w-]+)")
def r_task_get(conn, m, body):
    task, daily = service._task_and_daily(conn, m.group(1))
    meta = engine.TASK_META.get(task["task_type"], {"label": task["task_type"], "icon": "dot", "desc": ""})
    return {"id": task["id"], "task_type": task["task_type"], "title": task["title"], "reason": task["reason"],
            "est_minutes": task["est_minutes"], "status": task["status"], "label": meta["label"], "icon": meta["icon"],
            "desc": meta["desc"], "daily_status": daily["status"], "date": daily["date"],
            "payload": service.sanitize_payload(task["task_type"], repo.jl(task["payload"], {}))}


@route("POST", "/api/attempts/([\w-]+)/answer")
def r_attempt_answer(conn, m, body):
    return service.placement_word_answer(conn, m.group(1), body.get("item_id"), body.get("choice"))


@route("POST", "/api/attempts/([\w-]+)/complete")
def r_attempt_complete(conn, m, body):
    return service.complete_attempt(conn, m.group(1), body)


@route("GET", "/api/result/([\w-]+)")
def r_result(conn, m, body):
    return service.build_result(conn, m.group(1))


@route("GET", "/api/review")
def r_review(conn, m, body):
    return service.review_view(conn)


@route("POST", "/api/review/practice")
def r_review_practice(conn, m, body):
    return service.practice_due(conn)


@route("POST", "/api/review/retry")
def r_review_retry(conn, m, body):
    return service.retry_mistake(conn, body.get("mistake_id"))


@route("GET", "/api/weekly")
def r_weekly(conn, m, body):
    return service.weekly_view(conn)


@route("POST", "/api/weekly/next")
def r_weekly_next(conn, m, body):
    return service.start_next_week(conn)


@route("GET", "/api/me")
def r_me(conn, m, body):
    return service.me_view(conn)


@route("PUT", "/api/me")
def r_me_put(conn, m, body):
    return service.update_me(conn, body)


@route("POST", "/api/me/delete-audio")
def r_me_del_audio(conn, m, body):
    return service.delete_audio(conn)


@route("POST", "/api/me/reset")
def r_me_reset(conn, m, body):
    if body.get("confirm") != "RESET":
        raise ApiError(400, "need_confirm", "重置需要二次确认")
    return service.reset_all(conn)


@route("GET", "/api/health")
def r_health(conn, m, body):
    info = service.llm.model_info()
    return {"ok": True, "llm": info["enabled"], "llm_model": info["model"] if info["enabled"] else None,
            "llm_config": info["config_path"], "llm_config_error": info["config_error"],
            "db": repo.DB_PATH, "tts": tts.pick_voice("us") if tts.available() else None}


@route("GET", "/api/tts")
def r_tts(conn, m, body):
    """GET /api/tts?text=...&accent=us|uk&rate=0.95 → 音频 m4a（本地缓存）。"""
    try:
        path, _created = tts.synthesize(body.get("text", ""), body.get("accent", "us"), body.get("rate", 0.95))
    except ValueError:
        raise ApiError(400, "empty_text", "没有可朗读的文本")
    except RuntimeError as e:
        raise ApiError(503, "tts_unavailable", str(e))
    with open(path, "rb") as f:
        data = f.read()
    return RawResponse(data, "audio/mp4", {"Cache-Control": "public, max-age=604800"})


# ------------------------------------------------------------------ HTTP 层
class Handler(BaseHTTPRequestHandler):
    server_version = "PaceLocal/1.0"

    def log_message(self, fmt, *args):
        if os.environ.get("PACE_QUIET") != "1":
            super().log_message(fmt, *args)

    def _send(self, status, payload, ctype="application/json; charset=utf-8", extra=None):
        if isinstance(payload, (dict, list)):
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        elif isinstance(payload, str):
            data = payload.encode("utf-8")
        else:
            data = payload
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        extra = dict(extra or {})
        self.send_header("Cache-Control", extra.pop("Cache-Control", "no-store"))
        for k, v in extra.items():
            self.send_header(k, v)
        self.end_headers()
        if data:
            self.wfile.write(data)

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length <= 0:
            return {}
        if length > MAX_BODY:
            raise ApiError(413, "too_large", "请求体过大（录音请控制在 2MB 以内）")
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise ApiError(400, "bad_json", "请求不是合法的 JSON")
        if not isinstance(data, dict):
            raise ApiError(400, "bad_json", "请求体应为 JSON 对象")
        return data

    def _api(self, method):
        path = urlparse(self.path).path
        if not path.startswith("/api/"):
            return False
        matched = None
        for m, pat, fn in ROUTES:
            mm = pat.match(path)
            if mm:
                if m == method:
                    matched = (mm, fn)
                    break
                matched = matched or "method"
        if not matched:
            self._send(404, {"error": "not_found", "message": "接口不存在"})
            return True
        if matched == "method":
            self._send(405, {"error": "method_not_allowed", "message": "请求方法不支持"})
            return True
        mm, fn = matched
        conn = repo.connect()
        try:
            if method in ("POST", "PUT", "PATCH"):
                body = self._body()
            else:
                q = parse_qs(urlparse(self.path).query)
                body = {k: v[0] for k, v in q.items() if v}
            result = fn(conn, mm, body)
            if isinstance(result, RawResponse):
                self._send(200, result.data, result.ctype, result.headers)
            else:
                self._send(200, result)
        except ApiError as e:
            conn.rollback()
            self._send(e.status, e.as_dict())
        except Exception as e:  # noqa: BLE001
            conn.rollback()
            traceback.print_exc()
            self._send(500, {"error": "internal_error", "message": f"{type(e).__name__}: {e}"})
        finally:
            conn.close()
        return True

    def do_GET(self):
        if self._api("GET"):
            return
        self._static(urlparse(self.path).path)

    def do_POST(self):
        if self._api("POST"):
            return
        self._send(405, {"error": "method_not_allowed"})

    def do_PUT(self):
        if self._api("PUT"):
            return
        self._send(405, {"error": "method_not_allowed"})

    def _static(self, path):
        if path in ("/", "/index.html"):
            rel = "index.html"
        elif path.startswith("/static/"):
            rel = path[len("/static/"):]
        else:
            # SPA 前端使用 hash 路由，其余路径一律回落到首页
            rel = "index.html"
        full = os.path.normpath(os.path.join(WEB_DIR, rel))
        if not full.startswith(os.path.normpath(WEB_DIR)) or not os.path.isfile(full):
            self._send(404, "Not found", "text/plain; charset=utf-8")
            return
        ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            ctype += "; charset=utf-8"
        with open(full, "rb") as f:
            self._send(200, f.read(), ctype)


def prepare():
    """初始化数据库、写入种子内容、注入词库等级映射。"""
    repo.init_db()
    conn = repo.connect()
    try:
        content.seed(conn)
        rows = conn.execute("SELECT title, cefr FROM content_items WHERE type='word' AND is_active=1").fetchall()
        placement.set_level_hint({r["title"].lower(): r["cefr"] for r in rows})
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description="Pace 配速英语 · 本地版")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PACE_PORT", "8765")))
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    prepare()
    httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    httpd.daemon_threads = True
    print("")
    print("  Pace 配速英语 · 本地版已启动")
    print(f"  打开浏览器访问：http://{args.host}:{args.port}")
    print(f"  数据库文件：{repo.DB_PATH}")
    info = service.llm.model_info()
    cfg_note = f"配置文件：{info['config_path']}" + (f"（读取失败：{info['config_error']}）" if info["config_error"] else "")
    print(f"  大模型：{'已配置（' + info['model'] + ' @ ' + info['base_url'] + '）' if info['enabled'] else '未配置（config.json 的 llm.api_key 为空），使用规则模板与本地量规'}")
    print(f"  {cfg_note}")
    print("  按 Ctrl+C 停止")
    print("")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
