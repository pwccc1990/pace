"""生成一份演示数据（已完成摸底、今日计划待做），用于本地演示与截图。

用法：PACE_DATA_DIR=/tmp/pace_demo python3 tests/seed_demo.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import content, engine, placement, repo, service  # noqa: E402


def main():
    if not os.environ.get("PACE_DATA_DIR") and not os.environ.get("PACE_DB"):
        print("请通过 PACE_DATA_DIR 指定一个临时目录，避免覆盖真实数据。")
        sys.exit(1)
    repo.init_db()
    conn = repo.connect()
    content.seed(conn)
    rows = conn.execute("SELECT title, cefr FROM content_items WHERE type='word'").fetchall()
    placement.set_level_hint({r["title"].lower(): r["cefr"] for r in rows})
    service.reset_all(conn)
    service.login(conn, "小林")
    service.save_goals(conn, {"target_type": "speaking", "daily_minutes": 20, "accent": "us"})
    init = service.placement_init(conn)
    tasks = {t["task_type"]: t["id"] for t in init["tasks"]}

    st = service.start_task(conn, tasks["placement_word"])
    aid, q = st["attempt_id"], st["question"]
    for i in range(15):
        state = repo.jl(conn.execute("SELECT state FROM task_attempts WHERE id=?", (aid,)).fetchone()["state"], {})
        ans = state["current"]["answer_idx"]
        res = service.placement_word_answer(conn, aid, q["item_id"], ans if i < 11 else (ans + 1) % 4)
        if res["done"]:
            break
        q = res["next"]

    st = service.start_task(conn, tasks["placement_grammar"])
    payload = repo.jl(conn.execute("SELECT payload FROM tasks WHERE id=?", (tasks["placement_grammar"],)).fetchone()["payload"], {})
    service.complete_attempt(conn, st["attempt_id"], {"duration_sec": 80, "answers": [
        {"index": i, "choice": (it["answer"] if i < 3 else (it["answer"] + 1) % 4)} for i, it in enumerate(payload["items"])]})

    st = service.start_task(conn, tasks["placement_speech"])
    text = st["payload"]["sentences"][0]["text"]
    service.complete_attempt(conn, st["attempt_id"], {"duration_sec": 8, "answers": [
        {"index": 0, "transcript": text, "duration_ms": 6200}]})

    st = service.start_task(conn, tasks["placement_open"])
    essay = ("Last year I visited Hangzhou because my friend invited me. Although the city was crowded, "
             "the lake was beautiful and the food was cheap. For example, we tried local dishes near the lake. "
             "I would like to go back next year and stay longer.")
    service.complete_attempt(conn, st["attempt_id"], {"duration_sec": 70, "answers": [{"index": 0, "text": essay}]})

    tv = service.today_view(conn)
    print("画像：", engine.get_profile(conn, "local")["cefr"], engine.get_profile(conn, "local")["skills"])
    for t in tv["tasks"]:
        print("今日任务：", t["task_type"], t["id"], t["title"], t["est_minutes"], "分钟")
    conn.close()


if __name__ == "__main__":
    main()
