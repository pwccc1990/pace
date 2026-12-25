"""HTTP 冒烟测试：启动真实服务，用接口跑通完整流程（使用临时数据目录，不污染 data/）。

运行：python3 tests/e2e_http.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get("PACE_E2E_PORT", "8791"))
BASE = f"http://127.0.0.1:{PORT}"


def call(method, path, body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = r.read().decode("utf-8")
            ctype = r.headers.get("Content-Type", "")
            return r.status, (json.loads(raw) if "json" in ctype else raw)
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8")
        try:
            return e.code, json.loads(raw)
        except ValueError:
            return e.code, raw


def must(cond, msg):
    if not cond:
        raise AssertionError(msg)


def main():
    tmp = tempfile.mkdtemp(prefix="pace_e2e_")
    env = dict(os.environ)
    env.update({"PACE_DATA_DIR": tmp, "PACE_QUIET": "1"})
    env["PACE_CONFIG"] = os.path.join(tmp, "no-such-config.json")
    proc = subprocess.Popen([sys.executable, "-m", "app.server", "--port", str(PORT)], cwd=ROOT, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    try:
        for _ in range(60):
            try:
                code, h = call("GET", "/api/health")
                if code == 200 and isinstance(h, dict) and h.get("ok"):
                    break
            except (urllib.error.URLError, ConnectionError):
                time.sleep(0.15)
        else:
            raise RuntimeError("服务未启动：" + proc.stderr.read().decode("utf-8", "ignore")[:500])
        print("[1] 健康检查通过，LLM =", h.get("llm"))

        code, html = call("GET", "/")
        must(code == 200 and "Pace" in html and "app.js" in html, "首页未正确返回")
        code, js = call("GET", "/static/app.js")
        must(code == 200 and "finishAttempt" in js, "静态资源 app.js 未正确返回")
        code, nf = call("GET", "/api/not-exist")
        must(code == 404 and nf.get("error") == "not_found", "不存在的接口应返回 404 JSON")
        print("[2] 静态资源与 404 处理正常")

        code, b = call("GET", "/api/bootstrap")
        must(b["need"] == "login", b)
        code, b = call("POST", "/api/login", {"nickname": "阿测"})
        must(code == 200 and b["need"] == "onboarding", b)
        code, b = call("PUT", "/api/goals", {"target_type": "speaking", "daily_minutes": 20, "accent": "us"})
        must(b["need"] == "placement", b)
        code, err = call("PUT", "/api/goals", {"target_type": "general", "daily_minutes": 5})
        must(code == 400 and err["error"] == "bad_minutes", (code, err))
        print("[3] 登录与引导通过")

        code, init = call("POST", "/api/placement/init")
        must(code == 200 and len(init["tasks"]) == 4, init)
        tasks = {t["task_type"]: t["id"] for t in init["tasks"]}

        # 词汇自适应：前 8 题选 0，后 7 题随机（单选 1）
        code, st = call("POST", f"/api/tasks/{tasks['placement_word']}/start")
        must(code == 200 and "question" in st, st)
        q, answered = st["question"], 0
        while True:
            choice = 0 if answered < 8 else (1 - (q["options"].index(q["options"][1])))
            code, res = call("POST", f"/api/attempts/{st['attempt_id']}/answer", {"item_id": q["item_id"], "choice": choice})
            must(code == 200, res)
            answered += 1
            if res.get("done"):
                must(res["result"]["total"] == 15, res["result"])
                break
            q = res["next"]
        print("[4] 自适应词汇 15 题完成，得分", res["result"]["score"])

        code, st = call("POST", f"/api/tasks/{tasks['placement_grammar']}/start")
        n = len(st["payload"]["items"])
        must(n == 5 and "answer" not in st["payload"]["items"][0], st["payload"])
        code, r = call("POST", f"/api/attempts/{st['attempt_id']}/complete",
                       {"duration_sec": 100, "answers": [{"index": i, "choice": 0} for i in range(n)]})
        must(code == 200 and r["total"] == 5, r)

        code, st = call("POST", f"/api/tasks/{tasks['placement_speech']}/start")
        text = st["payload"]["sentences"][0]["text"]
        code, r = call("POST", f"/api/attempts/{st['attempt_id']}/complete",
                       {"duration_sec": 8, "answers": [{"index": 0, "transcript": text, "duration_ms": 6000}]})
        must(code == 200 and r["score"] >= 80, r)

        code, st = call("POST", f"/api/tasks/{tasks['placement_open']}/start")
        essay = ("Last summer I visited Kyoto with my family. Because I wanted to see the old temples, we walked a lot. "
                 "Although the city was crowded, the gardens were peaceful. I would like to visit again next year.")
        code, r = call("POST", f"/api/attempts/{st['attempt_id']}/complete",
                       {"duration_sec": 60, "answers": [{"index": 0, "text": essay}]})
        must(code == 200 and r["next"]["kind"] == "placement" and r["next"]["remaining"] == 0, r)
        code, b = call("GET", "/api/bootstrap")
        must(b["need"] == "today", b)
        print("[5] 语法/朗读/开放问答完成，画像 CEFR =", b["profile"]["cefr"])

        code, tv = call("GET", "/api/today")
        must(tv["state"] == "ok" and sum(t["est_minutes"] for t in tv["tasks"] if not t["adhoc"]) == 20, tv)
        print("[6] 今日计划生成：", [t["task_type"] for t in tv["tasks"]])
        by_type = {t["task_type"]: t["id"] for t in tv["tasks"]}

        code, st = call("POST", f"/api/tasks/{by_type['listening']}/start")
        must("answer" not in st["payload"]["quiz"][0], st["payload"])
        answers = [{"index": i, "choice": 0} for i in range(len(st["payload"]["quiz"]))]
        code, res = call("POST", f"/api/attempts/{st['attempt_id']}/complete", {"duration_sec": 200, "answers": answers})
        must(code == 200 and res["total"] == len(answers), res)
        code, res2 = call("POST", f"/api/attempts/{st['attempt_id']}/complete", {"duration_sec": 1, "answers": []})
        must(code == 200 and res2["score"] == res["score"], "重复提交应幂等回放")
        code, rr = call("GET", "/api/result/" + st["attempt_id"])
        must(code == 200 and rr["task_type"] == "listening", rr)

        if "shadowing" in by_type:
            code, st = call("POST", f"/api/tasks/{by_type['shadowing']}/start")
            sents = st["payload"]["sentences"]
            ans = [{"index": i, "transcript": s["text"], "duration_ms": 5200} for i, s in enumerate(sents)]
            code, res = call("POST", f"/api/attempts/{st['attempt_id']}/complete", {"duration_sec": 90, "answers": ans})
            must(code == 200 and res["passed"], res)
            print("[7] 跟读通过，均分", res["score"])
        else:
            print("[7] 今日无跟读任务，跳过")

        if "quiz" in by_type:
            code, st = call("POST", f"/api/tasks/{by_type['quiz']}/start")
            k = len(st["payload"]["items"])
            code, res = call("POST", f"/api/attempts/{st['attempt_id']}/complete",
                             {"duration_sec": 120, "answers": [{"index": i, "choice": 1} for i in range(k)]})
            must(code == 200, res)
            print("[8] 小测完成，得分", res["score"])

        code, rv = call("GET", "/api/review")
        must(code == 200 and "due_words" in rv and "mistakes" in rv, rv)
        code, wk = call("GET", "/api/weekly")
        must(code == 200 and "completion_rate" in wk and "advice" in wk, wk)
        code, me = call("GET", "/api/me")
        must(code == 200 and me["user"]["nickname"] == "阿测", me)
        code, me2 = call("PUT", "/api/me", {"daily_minutes": 25})
        must(code == 200 and me2["goal"]["daily_minutes"] == 25, me2)
        print("[9] 复习本 / 周复盘 / 我的 均正常")

        code, r = call("POST", "/api/me/reset", {"confirm": "wrong"})
        must(code == 400, r)
        code, r = call("POST", "/api/me/reset", {"confirm": "RESET"})
        must(code == 200 and r.get("ok"), r)
        code, b = call("GET", "/api/bootstrap")
        must(b["need"] == "login", b)
        print("[10] 重置全部数据后回到登录页")
        print("\nHTTP 冒烟测试全部通过 ✅")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
