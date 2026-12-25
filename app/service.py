"""业务核心：登录/目标、摸底、任务开始与提交事务、复习本、我的。"""
import base64
import datetime as dt
import math
import os
import random

from . import config, engine, fsrs, llm, placement, repo
from .content import OPEN_PROMPT

U = repo.LOCAL_USER
MAX_AUDIO_BYTES = 1_500_000


class ApiError(Exception):
    def __init__(self, status, code, message=""):
        super().__init__(message or code)
        self.status = status
        self.code = code
        self.message = message or code

    def as_dict(self):
        return {"error": self.code, "message": self.message}


def _now():
    return repo.now_iso()


def _today():
    return repo.today().isoformat()


def _q(conn, sql, args=()):
    return [dict(r) for r in conn.execute(sql, args).fetchall()]


def _user(conn):
    r = conn.execute("SELECT * FROM profiles WHERE user_id=?", (U,)).fetchone()
    return dict(r) if r else None


def _goal(conn):
    return engine.get_goal(conn, U)


def _task_and_daily(conn, task_id):
    t = conn.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
    if not t:
        raise ApiError(404, "task_not_found", "任务不存在")
    d = conn.execute("SELECT * FROM daily_plans WHERE id=?", (t["daily_plan_id"],)).fetchone()
    return dict(t), dict(d)


# ================================================================ 会话与引导
def bootstrap(conn):
    user = _user(conn)
    if not user or not user["nickname"]:
        return {"need": "login"}
    out = {"need": "", "user": {"nickname": user["nickname"], "created_at": user["created_at"]}}
    goal = _goal(conn)
    if not goal:
        out["need"] = "onboarding"
        return out
    out["goal"] = goal
    learner = engine.get_profile(conn, U)
    if not learner:
        out["need"] = "placement"
        return out
    out["profile"] = learner
    out["need"] = "today"
    return out


def login(conn, nickname):
    nickname = (nickname or "").strip()[:20]
    if not nickname:
        raise ApiError(400, "bad_nickname", "请输入一个昵称")
    exists = _user(conn)
    if exists:
        conn.execute("UPDATE profiles SET nickname=? WHERE user_id=?", (nickname, U))
    else:
        conn.execute("INSERT INTO profiles (user_id, nickname, created_at) VALUES (?,?,?)", (U, nickname, _now()))
    conn.commit()
    return bootstrap(conn)


def save_goals(conn, data):
    if not _user(conn):
        raise ApiError(400, "need_login", "请先登录")
    tt = data.get("target_type", "general")
    if tt not in ("general", "speaking", "exam", "work", "travel"):
        raise ApiError(400, "bad_target", "目标类型不合法")
    try:
        minutes = int(data.get("daily_minutes", 20))
    except (TypeError, ValueError):
        raise ApiError(400, "bad_minutes", "每日时长必须是数字")
    if minutes < 10 or minutes > 120:
        raise ApiError(400, "bad_minutes", "每日时长需在 10–120 分钟之间")
    accent = data.get("accent", "us")
    if accent not in ("us", "uk"):
        raise ApiError(400, "bad_accent", "口音只支持美音或英音")
    deadline = (data.get("deadline") or "").strip() or None
    if deadline:
        try:
            dt.date.fromisoformat(deadline)
        except ValueError:
            raise ApiError(400, "bad_deadline", "截止日期格式应为 YYYY-MM-DD")
    exam = (data.get("exam_name") or "").strip()[:20] or None
    conn.execute("UPDATE user_goals SET status='archived' WHERE user_id=? AND status='active'", (U,))
    conn.execute(
        """INSERT INTO user_goals (id, user_id, target_type, exam_name, deadline, daily_minutes, accent, status, created_at)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        (repo.new_id("g_"), U, tt, exam if tt == "exam" else None, deadline, minutes, accent, "active", _now()))
    conn.execute("UPDATE profiles SET onboarded_at=? WHERE user_id=?", (_now(), U))
    repo.log_event(conn, U, "onboarding_done", {"target": tt, "minutes": minutes})
    conn.commit()
    return bootstrap(conn)


# ================================================================ 摸底测评
PLACEMENT_TASKS = [
    ("placement_word", "词汇定位 · 15 题", "自适应难度，找到你的词汇等级", 5),
    ("placement_grammar", "语法小测 · 5 题", "覆盖 5 个高频语法点", 4),
    ("placement_speech", "朗读一段", "听示范后朗读，测发音与流利度", 2),
    ("placement_open", "开放问答", "写 4–6 句英文，看表达水平", 4),
]
_PLACEMENT_SKILLS = ["grammar.past_tense", "grammar.articles", "grammar.prepositions_time",
                     "grammar.present_perfect", "grammar.conditionals"]
_PLACEMENT_SPEECH_ID = "s_more_time"


def _diag_plan(conn):
    r = conn.execute("SELECT * FROM plans WHERE user_id=? AND kind='diagnostic' AND status IN ('active','done') "
                     "ORDER BY created_at DESC LIMIT 1", (U,)).fetchone()
    if r and r["status"] == "done":
        return None
    return dict(r) if r else None


def placement_init(conn):
    if engine.get_profile(conn, U):
        raise ApiError(409, "already_diagnosed", "你已经完成摸底，可以直接开始今日计划")
    diag = _diag_plan(conn)
    if diag:
        dp = conn.execute("SELECT * FROM daily_plans WHERE plan_id=? ORDER BY date DESC LIMIT 1", (diag["id"],)).fetchone()
        tasks = _q(conn, "SELECT id, seq, task_type, title, reason, est_minutes, status FROM tasks WHERE daily_plan_id=? ORDER BY seq",
                   (dp["id"],))
        return {"date": dp["date"], "status": dp["status"], "total_minutes": dp["total_minutes"],
                "tasks": tasks, "meta": engine.TASK_META}

    goal = _goal(conn)
    if not goal:
        raise ApiError(400, "need_onboarding", "请先设置学习目标")
    ts = _now()
    plan_id = repo.new_id("p_")
    conn.execute(
        """INSERT INTO plans (id, user_id, goal_id, kind, week_index, start_date, end_date, status, focus_tags, baseline, created_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (plan_id, U, goal["id"], "diagnostic", None, _today(), _today(), "active", "[]", "{}", ts))
    dp_id = repo.new_id("dp_")
    conn.execute(
        """INSERT INTO daily_plans (id, user_id, plan_id, date, focus_tags, total_minutes, summary, status, created_at)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        (dp_id, U, plan_id, _today(), "[]", 15, "摸底测评：4 段共约 15 分钟，可中断，下次接着做", "active", ts))

    # 语法 5 题：每个技能点取较简单的一题，覆盖 5 个高频点
    grammar_items = []
    for skill in _PLACEMENT_SKILLS:
        r = conn.execute("SELECT * FROM content_items WHERE type='quiz' AND tags LIKE ? AND is_active=1 ORDER BY cefr LIMIT 1",
                         (f'%"{skill}"%',)).fetchone()
        if r:
            body, ans = repo.jl(r["body"], {}), repo.jl(r["answer"], {})
            grammar_items.append({"content_item_id": r["id"], "q": body["q"], "options": body["options"],
                                  "skill_key": skill, "answer": ans["index"], "explain": ans["explain"]})

    sr = conn.execute("SELECT * FROM content_items WHERE id=?", (_PLACEMENT_SPEECH_ID,)).fetchone()
    sbody = repo.jl(sr["body"], {})
    payloads = {
        "placement_word": {},
        "placement_grammar": {"items": grammar_items},
        "placement_speech": {"accent": goal["accent"], "sentences": [{"content_item_id": sr["id"], "text": sbody["text"]}]},
        "placement_open": dict(open_prompt),
    }
    for i, (tt, title, reason, mins) in enumerate(PLACEMENT_TASKS, start=1):
        conn.execute(
            """INSERT INTO tasks (id, daily_plan_id, seq, task_type, title, reason, est_minutes, payload, status)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (repo.new_id("t_"), dp_id, i, tt, title, reason, mins, repo.jd(payloads[tt]), "pending"))
    conn.commit()
    tasks = _q(conn, "SELECT id, seq, task_type, title, reason, est_minutes, status FROM tasks WHERE daily_plan_id=? ORDER BY seq", (dp_id,))
    return {"date": _today(), "status": "active", "total_minutes": 15, "tasks": tasks, "meta": engine.TASK_META}


open_prompt = dict(OPEN_PROMPT)


def _words_bank(conn):
    rows = _q(conn, "SELECT * FROM content_items WHERE type='word' AND is_active=1 ORDER BY id")
    out = []
    for r in rows:
        body = repo.jl(r["body"], {})
        out.append({"id": r["id"], "word": r["title"], "cefr": r["cefr"], "zh": body.get("zh", ""),
                    "phonetic": body.get("phonetic", "")})
    return out


def _word_question(conn, attempt_id, state, word_id):
    w = conn.execute("SELECT * FROM content_items WHERE id=?", (word_id,)).fetchone()
    body = repo.jl(w["body"], {})
    rng = random.Random(attempt_id + word_id)
    others = _q(conn, "SELECT body, cefr FROM content_items WHERE type='word' AND id<>? AND is_active=1 AND cefr=?",
                (word_id, w["cefr"]))
    pool = sorted({repo.jl(o["body"], {}).get("zh", "") for o in others} - {body.get("zh", "")})
    if len(pool) < 3:
        others = _q(conn, "SELECT body FROM content_items WHERE type='word' AND id<>? AND is_active=1", (word_id,))
        pool = sorted({repo.jl(o["body"], {}).get("zh", "") for o in others} - {body.get("zh", "")})
    distractors = rng.sample(pool, min(3, len(pool)))
    options = [body.get("zh", "")] + distractors
    rng.shuffle(options)
    state["current"] = {"item_id": w["id"], "cefr": w["cefr"], "options": options,
                        "answer_idx": options.index(body.get("zh", "")), "word": w["title"]}
    return {"item": {"item_id": w["id"], "word": w["title"], "phonetic": body.get("phonetic", ""),
                     "pos": body.get("pos", ""), "cefr": w["cefr"], "options": options},
            "progress": {"asked": len(state["asked"]), "total": 15, "correct": state["correct"]}}


def _pick_adaptive_word(conn, asked, theta):
    bank = _words_bank(conn)
    return placement.pick_next_word(asked, bank, theta)


def _save_attempt_state(conn, attempt_id, state):
    conn.execute("UPDATE task_attempts SET state=? WHERE id=?", (repo.jd(state), attempt_id))


# ================================================================ 任务开始
def start_task(conn, task_id, today=None):
    today = today or _today()
    task, daily = _task_and_daily(conn, task_id)
    if task["status"] == "done":
        last = conn.execute("SELECT id FROM task_attempts WHERE task_id=? AND status='completed' ORDER BY finished_at DESC LIMIT 1",
                            (task_id,)).fetchone()
        return {"done": True, "task_id": task_id, "result": build_result(conn, last["id"]) if last else None}
    if daily["date"] != today or daily["status"] == "expired":
        raise ApiError(409, "task_expired", "这个任务已经过期了，回到今日计划看看新的安排")
    if daily["status"] == "done":
        raise ApiError(409, "plan_done", "今天的计划已经完成")

    payload = repo.jl(task["payload"], {})
    # 寻找可续做的 attempt（24 小时内）
    fresh_after = (repo.now_dt() - dt.timedelta(hours=24)).strftime("%Y-%m-%d %H:%M:%S")
    row = conn.execute("SELECT * FROM task_attempts WHERE task_id=? AND status='in_progress' ORDER BY started_at DESC LIMIT 1",
                       (task_id,)).fetchone()
    attempt = None
    if row and row["started_at"] >= fresh_after:
        attempt = dict(row)
    else:
        if row:
            conn.execute("UPDATE task_attempts SET status='abandoned' WHERE id=?", (row["id"],))
        state = {"theta": 0.0, "asked": [], "correct": 0, "current": None} if task["task_type"] == "placement_word" else {}
        aid = repo.new_id("a_")
        conn.execute("INSERT INTO task_attempts (id, task_id, user_id, status, state, started_at) VALUES (?,?,?,?,?,?)",
                     (aid, task_id, U, "in_progress", repo.jd(state), _now()))
        attempt = {"id": aid, "state": repo.jd(state)}
        conn.execute("UPDATE tasks SET status='in_progress' WHERE id=?", (task_id,))
        conn.commit()

    state = repo.jl(attempt["state"], {})
    clean = sanitize_payload(task["task_type"], payload)
    out = {"attempt_id": attempt["id"], "task_id": task_id, "task_type": task["task_type"],
           "title": task["title"], "payload": clean}
    if task["task_type"] == "placement_word":
        if not state.get("current") or state["current"].get("item_id") in state["asked"]:
            asked = state["asked"]
            theta = state.get("theta", 0.0)
            nxt = _pick_adaptive_word(conn, asked, theta)
            if not nxt:
                raise ApiError(500, "bank_empty", "词库不足")
            q = _word_question(conn, attempt["id"], state, nxt["id"])
            _save_attempt_state(conn, attempt["id"], state)
            conn.commit()
            out["question"] = q["item"]
            out["progress"] = q["progress"]
        else:
            cur = state["current"]
            wrow = conn.execute("SELECT body FROM content_items WHERE id=?", (cur["item_id"],)).fetchone()
            wb = repo.jl(wrow["body"], {}) if wrow else {}
            out["question"] = {"item_id": cur["item_id"], "word": cur["word"], "cefr": cur["cefr"],
                               "options": cur["options"], "phonetic": wb.get("phonetic", ""), "pos": wb.get("pos", "")}
            out["progress"] = {"asked": len(state["asked"]), "total": 15, "correct": state["correct"]}
    elif task["task_type"] == "listening":
        out["payload"] = clean
        if not clean.get("new_words"):
            out["payload"]["new_words"] = []
    return out


def sanitize_payload(task_type, payload):
    """按任务类型裁剪下发给客户端的内容：去掉标准答案与解析。"""
    p = repo.jl(repo.jd(payload))  # deep copy
    if task_type in ("listening",):
        for q in p.get("quiz", []):
            q.pop("answer", None)
            q.pop("explain", None)
    elif task_type == "quiz" or task_type == "placement_grammar":
        for it in p.get("items", []):
            it.pop("answer", None)
            it.pop("explain", None)
    elif task_type == "word_review":
        p.pop("threshold", None)
    return p


# ================================================================ 词汇自适应作答
def placement_word_answer(conn, attempt_id, item_id, choice):
    row = conn.execute("SELECT * FROM task_attempts WHERE id=?", (attempt_id,)).fetchone()
    if not row:
        raise ApiError(404, "attempt_not_found", "作答会话不存在")
    if row["status"] == "completed":
        return {"done": True, "result": build_result(conn, attempt_id)}
    state = repo.jl(row["state"], {})
    cur = state.get("current")
    if not cur or cur["item_id"] != item_id:
        raise ApiError(409, "out_of_sync", "题目已更新，请重新加载")
    try:
        choice = int(choice)
    except (TypeError, ValueError):
        choice = -1
    correct = (choice == cur["answer_idx"])
    theta = placement.update_theta(float(state.get("theta", 0.0)), placement.BAND_LOGIT[cur["cefr"]], correct)
    state["theta"] = round(theta, 4)
    state["asked"].append(item_id)
    state["correct"] = int(state.get("correct", 0)) + (1 if correct else 0)
    state["current"] = None
    seq = len(state["asked"])
    chosen_text = cur["options"][choice] if 0 <= choice < len(cur["options"]) else "（未作答）"
    _store_item(conn, attempt_id, seq, item_id, f"vocab.{cur['cefr']}",
                {"prompt": cur["word"], "cefr": cur["cefr"], "options": cur["options"],
                 "correct_answer": cur["options"][cur["answer_idx"]], "explain": f"{cur['word']}：{cur['options'][cur['answer_idx']]}",
                 "kind": "placement_word", "word": cur["word"]},
                {"display": chosen_text, "choice": choice}, correct, 100.0 if correct else 0.0,
                {"theta_after": state["theta"]})

    if seq >= 15:
        score = round(state["correct"] / 15 * 100)
        conn.execute("UPDATE task_attempts SET status='completed', score=?, state=?, finished_at=? WHERE id=?",
                     (score, repo.jd(state), _now(), attempt_id))
        _finish_task_side_effects(conn, attempt_id, score, passed=state["correct"] >= 12, extras={})
        conn.commit()
        return {"done": True, "correct": correct, "result": build_result(conn, attempt_id)}

    nxt = _pick_adaptive_word(conn, state["asked"], theta)
    if not nxt:
        raise ApiError(500, "bank_empty", "词库不足")
    q = _word_question(conn, attempt_id, state, nxt["id"])
    _save_attempt_state(conn, attempt_id, state)
    conn.commit()
    return {"done": False, "correct": correct, "correct_answer": cur["options"][cur["answer_idx"]],
            "next": q["item"], "progress": q["progress"]}


# ================================================================ 写入小工具
def _store_item(conn, attempt_id, seq, content_item_id, skill_key, snapshot, user_answer, is_correct,
                score, subscores=None, audio_path=None, duration_ms=None):
    iid = repo.new_id("ai_")
    conn.execute(
        """INSERT INTO attempt_items (id, attempt_id, user_id, seq, content_item_id, skill_key, item_snapshot,
             user_answer, is_correct, score, subscores, audio_path, duration_ms, created_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (iid, attempt_id, U, seq, content_item_id, skill_key, repo.jd(snapshot), repo.jd(user_answer),
         1 if is_correct else 0, round(float(score), 2), repo.jd(subscores or {}), audio_path, duration_ms, _now()))
    return iid


def _bump_skill(conn, skill_key, correct, score01=None, alpha=0.25):
    row = conn.execute("SELECT * FROM skill_states WHERE user_id=? AND skill_key=?", (U, skill_key)).fetchone()
    m0 = row["mastery"] if row else 0.35
    target = score01 if score01 is not None else (1.0 if correct else 0.0)
    mastery = max(0.02, min(0.98, m0 + alpha * (target - m0)))
    streak = (row["streak_correct"] if row else 0) + 1 if correct else 0
    evidence = (row["evidence_count"] if row else 0) + 1
    ts = _now()
    conn.execute(
        """INSERT INTO skill_states (user_id, skill_key, mastery, evidence_count, streak_correct, last_practiced_at, updated_at)
           VALUES (?,?,?,?,?,?,?)
           ON CONFLICT(user_id, skill_key) DO UPDATE SET mastery=excluded.mastery, evidence_count=excluded.evidence_count,
             streak_correct=excluded.streak_correct, last_practiced_at=excluded.last_practiced_at, updated_at=excluded.updated_at""",
        (U, skill_key, round(mastery, 3), evidence, streak, ts, ts))
    if streak >= 2 or mastery >= 0.8:
        conn.execute("UPDATE mistakes SET resolved_at=? WHERE user_id=? AND skill_key=? AND resolved_at IS NULL", (ts, U, skill_key))
    return mastery


def _add_mistake(conn, attempt_item_id, content_item_id, skill_key, wrong_text, correction):
    conn.execute(
        """INSERT INTO mistakes (id, user_id, attempt_item_id, content_item_id, skill_key, wrong_text, correction, created_at)
           VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(attempt_item_id) DO NOTHING""",
        (repo.new_id("m_"), U, attempt_item_id, content_item_id, skill_key, (wrong_text or "")[:300],
         (correction or "")[:400], _now()))


def _review(conn, content_item_id, rating, elapsed_ms=0):
    row = conn.execute("SELECT * FROM review_items WHERE user_id=? AND content_item_id=?", (U, content_item_id)).fetchone()
    item = dict(row) if row else {"reps": 0, "lapses": 0, "stability": 0, "difficulty": 0, "last_reviewed_at": None}
    res = fsrs.schedule(item, rating)
    conn.execute(
        """INSERT INTO review_items (user_id, content_item_id, state, due_at, stability, difficulty, reps, lapses, last_rating, last_reviewed_at)
           VALUES (?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(user_id, content_item_id) DO UPDATE SET state=excluded.state, due_at=excluded.due_at,
             stability=excluded.stability, difficulty=excluded.difficulty, reps=excluded.reps, lapses=excluded.lapses,
             last_rating=excluded.last_rating, last_reviewed_at=excluded.last_reviewed_at""",
        (U, content_item_id, res["state"], res["due_at"], res["stability"], res["difficulty"], res["reps"],
         res["lapses"], res["last_rating"], res["last_reviewed_at"]))
    conn.execute(
        """INSERT INTO review_logs (id, user_id, content_item_id, rating, elapsed_ms, stability_after, difficulty_after, reviewed_at)
           VALUES (?,?,?,?,?,?,?,?)""",
        (repo.new_id("rl_"), U, content_item_id, rating, int(elapsed_ms or 0), res["stability"], res["difficulty"], _now()))
    return res


def _add_new_word(conn, word_id, tomorrow_due):
    conn.execute(
        """INSERT INTO review_items (user_id, content_item_id, state, due_at) VALUES (?,?,?,?)
           ON CONFLICT(user_id, content_item_id) DO NOTHING""", (U, word_id, "new", tomorrow_due))


def _save_audio(item_id, audio_b64):
    if not audio_b64 or not isinstance(audio_b64, str):
        return None
    try:
        if audio_b64.startswith("data:"):
            audio_b64 = audio_b64.split(",", 1)[1]
        raw = base64.b64decode(audio_b64)
    except Exception:
        return None
    if not raw or len(raw) > MAX_AUDIO_BYTES:
        return None
    os.makedirs(repo.AUDIO_DIR, exist_ok=True)
    path = os.path.join(repo.AUDIO_DIR, item_id + ".webm")
    with open(path, "wb") as f:
        f.write(raw)
    return "audio/" + item_id + ".webm"


# ================================================================ 提交事务
def complete_attempt(conn, attempt_id, data, today=None):
    today = today or _today()
    row = conn.execute("SELECT * FROM task_attempts WHERE id=?", (attempt_id,)).fetchone()
    if not row:
        raise ApiError(404, "attempt_not_found", "作答会话不存在")
    if row["status"] == "completed":
        return build_result(conn, attempt_id)          # 幂等：重复提交直接回放结果
    if row["status"] != "in_progress":
        raise ApiError(409, "attempt_closed", "这次作答已结束，请重新开始任务")
    attempt = dict(row)
    task, daily = _task_and_daily(conn, attempt["task_id"])
    if daily["date"] != today or daily["status"] == "expired":
        raise ApiError(409, "task_expired", "这个任务已过期，回到今日计划")
    payload = repo.jl(task["payload"], {})
    answers = data.get("answers") or []
    duration_sec = int(data.get("duration_sec") or 0)
    now = repo.now_dt()
    ctx = {"conn": conn, "attempt": attempt, "task": task, "payload": payload, "answers": answers,
           "now": now, "date": today}

    handler = {
        "word_review": _h_word_review, "listening": _h_listening, "shadowing": _h_shadowing,
        "quiz": _h_quiz, "placement_grammar": _h_quiz, "placement_speech": _h_placement_speech,
        "placement_open": _h_placement_open,
    }.get(task["task_type"])
    if handler is None:
        raise ApiError(400, "unsupported_task", f"不支持的任务类型：{task['task_type']}")
    try:
        score, passed, extras = handler(ctx)
        conn.execute("UPDATE task_attempts SET status='completed', score=?, duration_sec=?, state=?, finished_at=? WHERE id=?",
                     (round(score, 2), duration_sec, repo.jd({**repo.jl(attempt["state"], {}), "passed": passed,
                                                              "extras": extras}), _now(), attempt_id))
        _finish_task_side_effects(conn, attempt_id, score, passed, extras)
        conn.commit()
    except ApiError:
        conn.rollback()
        raise
    except Exception:
        conn.rollback()
        raise
    return build_result(conn, attempt_id)


def _ans_by_index(answers):
    out = {}
    for a in answers or []:
        try:
            out[int(a.get("index"))] = a
        except (TypeError, ValueError, AttributeError):
            continue
    return out


def _finish_task_side_effects(conn, attempt_id, score, passed, extras):
    """结束 attempt 后：更新任务状态、每日计划状态；诊断全部完成时汇总画像并生成首周计划。"""
    a = conn.execute("SELECT * FROM task_attempts WHERE id=?", (attempt_id,)).fetchone()
    task, daily = _task_and_daily(conn, a["task_id"])
    conn.execute("UPDATE tasks SET status='done', completed_at=? WHERE id=?", (_now(), task["id"]))
    rows = _q(conn, "SELECT status, adhoc FROM tasks WHERE daily_plan_id=?", (daily["id"],))
    main = [r for r in rows if not r["adhoc"]]
    done = sum(1 for r in main if r["status"] == "done")
    skipped = sum(1 for r in main if r["status"] == "skipped")
    if done == len(main) or (done + skipped) == len(main):
        conn.execute("UPDATE daily_plans SET status='done' WHERE id=?", (daily["id"],))
    elif done + skipped > 0:
        conn.execute("UPDATE daily_plans SET status='partial' WHERE id=? AND status='active'", (daily["id"],))

    if daily["plan_id"] is not None:
        plan = conn.execute("SELECT * FROM plans WHERE id=?", (daily["plan_id"],)).fetchone()
        if plan and plan["kind"] == "diagnostic":
            left = conn.execute(
                "SELECT COUNT(*) c FROM tasks WHERE daily_plan_id=? AND status<>'done'", (daily["id"],)).fetchone()["c"]
            if left == 0:
                agg = placement.aggregate_profile(conn, U)
                conn.execute("UPDATE daily_plans SET status='done' WHERE id=?", (daily["id"],))
                conn.execute("UPDATE plans SET status='done' WHERE id=?", (plan["id"],))
                engine.create_weekly_plan(conn, U, 1, _today(), engine.initial_focus_tags(agg),
                                          goal_id=engine.get_goal(conn, U)["id"])
                repo.log_event(conn, U, "placement_completed", {"cefr": agg["cefr"], "theta": agg["theta"]})


# ---------------- 各题型处理器：返回 (score, passed, extras) ----------------
def _h_word_review(ctx):
    conn, attempt, payload = ctx["conn"], ctx["attempt"], ctx["payload"]
    cards = payload.get("cards", [])
    ans = _ans_by_index(ctx["answers"])
    total = 0.0
    for i, card in enumerate(cards):
        a = ans.get(i, {})
        try:
            rating = max(1, min(4, int(a.get("rating", 1))))
        except (TypeError, ValueError):
            rating = 1
        correct = rating >= 3
        score = {1: 0, 2: 40, 3: 85, 4: 100}[rating]
        total += score
        snap = {"prompt": card["word"], "options": [card["zh"], card["example"]],
                "correct_answer": card["zh"], "explain": f"例：{card['example']}",
                "word": card["word"], "cefr": card["cefr"], "kind": "word"}
        display = {1: "忘记了", 2: "模糊", 3: "记得", 4: "秒答"}[rating]
        item_id = _store_item(conn, attempt["id"], i + 1, card["content_item_id"], f"vocab.{card['cefr']}", snap,
                              {"display": display, "rating": rating}, correct, score,
                              {}, duration_ms=int(a.get("elapsed_ms") or 0))
        _review(conn, card["content_item_id"], rating, a.get("elapsed_ms") or 0)
        _bump_skill(conn, f"vocab.{card['cefr']}", correct, rating / 4.0)
        if not correct:
            _add_mistake(conn, item_id, card["content_item_id"], f"vocab.{card['cefr']}", card["word"],
                         f"{card['zh']}。例：{card['example']}")
    score = round(total / max(1, len(cards)), 1)
    passed = bare_pass(cards, ans)
    return score, passed, {"cards": len(cards)}


def bare_pass(cards, ans):
    if not cards:
        return False
    good = 0
    for i in range(len(cards)):
        try:
            if int(ans.get(i, {}).get("rating", 1)) >= 3:
                good += 1
        except (TypeError, ValueError):
            pass
    return good / len(cards) >= 0.6


def _h_listening(ctx):
    conn, attempt, payload = ctx["conn"], ctx["attempt"], ctx["payload"]
    quiz = payload.get("quiz", [])
    ans = _ans_by_index(ctx["answers"])
    correct_count = 0
    for i, q in enumerate(quiz):
        a = ans.get(i, {})
        try:
            choice = int(a.get("choice", -1))
        except (TypeError, ValueError):
            choice = -1
        correct = (choice == q["answer"])
        correct_count += 1 if correct else 0
        chosen = q["options"][choice] if 0 <= choice < len(q["options"]) else "（未作答）"
        snap = {"prompt": q["q"], "options": q["options"], "correct_answer": q["options"][q["answer"]],
                "explain": q.get("explain", ""), "kind": "listening"}
        item_id = _store_item(conn, attempt["id"], i + 1, payload.get("dialogue_id"), q["skill_key"], snap,
                              {"display": chosen, "choice": choice}, correct, 100.0 if correct else 0.0, {})
        _bump_skill(conn, q["skill_key"], correct)
        if not correct:
            _add_mistake(conn, item_id, payload.get("dialogue_id"), q["skill_key"], chosen,
                         f"{q['options'][q['answer']]}。{q.get('explain', '')}")
    # 新词入库：听读完成后加入复习队列，明天开始复习
    new_words = payload.get("new_words", [])
    tomorrow = (repo.today() + dt.timedelta(days=1)).isoformat() + " 04:00:00"
    for w in new_words:
        _add_new_word(conn, w["content_item_id"], tomorrow)
    score = round(100 * correct_count / max(1, len(quiz)))
    return score, correct_count == len(quiz), {"new_words": len(new_words)}


def _h_shadowing(ctx):
    conn, attempt, payload = ctx["conn"], ctx["attempt"], ctx["payload"]
    sents = payload.get("sentences", [])
    threshold = payload.get("threshold", 60)
    ans = _ans_by_index(ctx["answers"])
    total = 0.0
    ok_all = True
    for i, s in enumerate(sents):
        a = ans.get(i, {})
        sc = placement.score_speech(s["text"], a.get("transcript"), a.get("duration_ms"), a.get("self_assess"))
        total += sc["total"]
        passed = sc["total"] >= threshold
        ok_all = ok_all and passed
        rating = 4 if sc["total"] >= 85 else (3 if sc["total"] >= 70 else (2 if sc["total"] >= 60 else 1))
        primary = s["tags"][0] if s.get("tags") else "pron.rhythm"
        snap = {"prompt": s["text"], "options": [s.get("zh", "")], "correct_answer": s["text"],
                "explain": f"注意：{'、'.join(placement.skill_label(t) for t in s.get('tags', []))}",
                "tags": s.get("tags", []), "kind": "shadowing"}
        item_id = repo.new_id("ai_")
        audio_path = _save_audio(item_id, a.get("audio_b64"))
        shown = (a.get("transcript") or "").strip()
        display = f"识别：{shown}" if shown else {"bad": "自评：待提高", "ok": "自评：一般", "good": "自评：不错"}.get(
            a.get("self_assess") or "ok", "自评：一般")
        conn.execute(
            """INSERT INTO attempt_items (id, attempt_id, user_id, seq, content_item_id, skill_key, item_snapshot,
                 user_answer, is_correct, score, subscores, audio_path, duration_ms, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (item_id, attempt["id"], U, i + 1, s["content_item_id"], primary, repo.jd(snap),
             repo.jd({"display": display, "transcript": shown, "self_assess": a.get("self_assess")}),
             1 if passed else 0, sc["total"], repo.jd(sc), audio_path, int(a.get("duration_ms") or 0), _now()))
        _review(conn, s["content_item_id"], rating, a.get("duration_ms") or 0)
        for t in s.get("tags", []):
            _bump_skill(conn, t, passed, sc["total"] / 100.0)
        if not passed:
            _add_mistake(conn, item_id, s["content_item_id"], primary, shown or "（朗读未达标）", s["text"])
    score = round(total / max(1, len(sents)), 1)
    return score, ok_all, {"sentences": len(sents), "threshold": threshold}


def _h_quiz(ctx):
    conn, attempt, payload, task = ctx["conn"], ctx["attempt"], ctx["payload"], ctx["task"]
    is_placement = task["task_type"] == "placement_grammar"
    items = payload.get("items", [])
    ans = _ans_by_index(ctx["answers"])
    correct_count = 0
    for i, it in enumerate(items):
        a = ans.get(i, {})
        try:
            choice = int(a.get("choice", -1))
        except (TypeError, ValueError):
            choice = -1
        correct = (choice == it["answer"])
        correct_count += 1 if correct else 0
        chosen = it["options"][choice] if 0 <= choice < len(it["options"]) else "（未作答）"
        snapshot = {"prompt": it.get("q") or it.get("prompt", ""), "options": it["options"],
                    "correct_answer": it["options"][it["answer"]], "explain": it.get("explain", ""),
                    "kind": it.get("kind", "grammar")}
        iid = _store_item(conn, attempt["id"], i + 1, it.get("content_item_id"), it["skill_key"], snapshot,
                          {"display": chosen, "choice": choice}, correct, 100.0 if correct else 0.0, {})
        _bump_skill(conn, it["skill_key"], correct)
        if not is_placement:
            if it.get("kind") == "word":
                _review(conn, it["content_item_id"], 3 if correct else 1)
            if not correct:
                _add_mistake(conn, iid, it.get("content_item_id"), it["skill_key"], chosen,
                             f"{it['options'][it['answer']]}。{it.get('explain', '')}")
    score = round(100 * correct_count / max(1, len(items)))
    if is_placement:
        passed = correct_count >= 3
    else:
        passed = correct_count / max(1, len(items)) >= 0.8
    return score, passed, {"correct": correct_count, "total": len(items)}


def _h_placement_speech(ctx):
    conn, attempt, payload = ctx["conn"], ctx["attempt"], ctx["payload"]
    s = payload["sentences"][0]
    a = (ctx["answers"] or [{}])[0]
    sc = placement.score_speech(s["text"], a.get("transcript"), a.get("duration_ms"), a.get("self_assess"))
    sr = conn.execute("SELECT tags FROM content_items WHERE id=?", (s["content_item_id"],)).fetchone()
    tags = repo.jl(sr["tags"], []) if sr else []
    snap = {"prompt": s["text"], "options": [], "correct_answer": s["text"],
            "explain": "朗读评分只用于定位发音薄弱点，不代表任何标准化考试结论", "tags": tags, "kind": "placement_speech"}
    iid = repo.new_id("ai_")
    audio_path = _save_audio(iid, a.get("audio_b64"))
    shown = (a.get("transcript") or "").strip() or "（未获得语音识别结果，按自评计）"
    conn.execute(
        """INSERT INTO attempt_items (id, attempt_id, user_id, seq, content_item_id, skill_key, item_snapshot,
             user_answer, is_correct, score, subscores, audio_path, duration_ms, created_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (iid, attempt["id"], U, 1, s["content_item_id"], tags[0] if tags else "pron.rhythm", repo.jd(snap),
         repo.jd({"display": shown, "transcript": a.get("transcript") or "", "self_assess": a.get("self_assess")}),
         1 if sc["total"] >= 60 else 0, sc["total"], repo.jd(sc), audio_path, int(a.get("duration_ms") or 0), _now()))
    return sc["total"], sc["total"] >= 60, {"source": sc["source"]}


def _h_placement_open(ctx):
    conn, attempt, payload = ctx["conn"], ctx["attempt"], ctx["payload"]
    a = (ctx["answers"] or [{}])[0]
    text = (a.get("text") or "").strip()[:4000]
    if len(text.split()) < 5:
        raise ApiError(400, "too_short", "至少写 5 个英文单词再提交")
    prompt = payload.get("prompt") or _OPEN_PROMPT["prompt"]
    rubric = placement.llm_rubric(text, prompt) if llm.enabled() else None
    if rubric is None:
        rubric = placement.heuristic_rubric(text, prompt)
        if llm.enabled():
            repo.log_event(conn, U, "llm_validation_failed", {"stage": "open_rubric"})
    score = round(20 * sum(rubric[k] for k in ("grammar", "vocabulary", "coherence", "relevance")))
    snap = {"prompt": prompt, "options": [], "correct_answer": "四维量规各 0–5 分",
            "explain": rubric.get("comment", ""), "kind": "placement_open"}
    _store_item(conn, attempt["id"], 1, None, "writing.coherence", snap,
                {"display": text[:600]}, score >= 60, score, rubric)
    return score, True, {"source": rubric.get("source")}


# ================================================================ 结果与摘要
def _headline(task_type, score, passed):
    if task_type == "word_review":
        if score >= 85:
            return "这组词记得很牢，复习间隔会自动拉长"
        if score >= 60:
            return "大部分记住了，模糊的词明天还会再出现"
        return "这组词比较生，明天会优先安排复习"
    if task_type == "listening":
        return "听读全对，说明抓主旨和细节都到位" if passed else "理解题有错，错的那题已记进错题本"
    if task_type == "shadowing":
        if passed:
            return "跟读整体达标，发音分项已记入技能档案"
        return "有句子低于及格线，已放进错题本，明天加练"
    if task_type == "quiz":
        return "小测通过，本周内容掌握得不错" if passed else "小测有错项，已标出错题，回复习本再看一遍"
    if task_type.startswith("placement_"):
        return "这一段完成了，继续下一段"
    return "本次练习完成"


def build_result(conn, attempt_id):
    a = conn.execute("SELECT * FROM task_attempts WHERE id=?", (attempt_id,)).fetchone()
    if not a:
        raise ApiError(404, "attempt_not_found", "作答会话不存在")
    task, _daily = _task_and_daily(conn, a["task_id"])
    state = repo.jl(a["state"], {})
    rows = _q(conn, "SELECT * FROM attempt_items WHERE attempt_id=? ORDER BY seq", (attempt_id,))
    items = []
    for r in rows:
        snap = repo.jl(r["item_snapshot"], {})
        ua = repo.jl(r["user_answer"], {})
        items.append({"index": r["seq"] - 1, "prompt": snap.get("prompt", ""), "options": snap.get("options", []),
                      "your_answer": ua.get("display", ""), "correct_answer": snap.get("correct_answer", ""),
                      "explain": snap.get("explain", ""), "is_correct": bool(r["is_correct"]),
                      "score": r["score"], "subscores": repo.jl(r["subscores"], {}),
                      "tags": snap.get("tags", []), "words": snap.get("word")})
    score = a["score"] if a["score"] is not None else 0
    passed = bool(state.get("passed", False))
    extras = state.get("extras", {})
    total = len(items)
    correct = sum(1 for it in items if it["is_correct"])
    hint = ""
    if task["task_type"] == "listening" and extras.get("new_words"):
        hint = f"今天的 {extras['new_words']} 个新词已加入复习队列，明天会安排复习。"
    elif task["task_type"] == "word_review":
        hint = "自评 1–2 的词已记为错题，会按遗忘曲线提前再出现。"
    elif task["task_type"] == "shadowing":
        hint = "录音只保留在本机 data/audio，可在「我的」里一键删除。"
    elif task["task_type"].startswith("placement_"):
        hint = "四段都完成后会生成你的画像和首周计划。"
    return {
        "attempt_id": attempt_id, "task_id": task["id"], "task_type": task["task_type"], "title": task["title"],
        "score": round(score, 1), "passed": passed, "correct": correct, "total": total,
        "headline": _headline(task["task_type"], score, passed), "hint": hint, "items": items,
        "extras": extras, "duration_sec": a["duration_sec"] or 0,
        "next": _next_hint(conn, task),
    }


def _next_hint(conn, task):
    if task["task_type"].startswith("placement_"):
        left = conn.execute(
            """SELECT COUNT(*) c FROM tasks WHERE daily_plan_id=? AND status<>'done' AND task_type LIKE 'placement_%'""",
            (task["daily_plan_id"],)).fetchone()["c"]
        return {"kind": "placement", "remaining": left}
    left = conn.execute(
        "SELECT COUNT(*) c FROM tasks WHERE daily_plan_id=? AND status IN ('pending','in_progress') AND adhoc=0",
        (task["daily_plan_id"],)).fetchone()["c"]
    return {"kind": "today", "remaining": left}


# ================================================================ 今日计划
def today_view(conn):
    daily, state = engine.ensure_daily(conn, U)
    if state == "need_weekly":
        return {"state": "need_weekly", "weekly": engine.weekly_stats(conn)}
    plan = engine.get_active_weekly(conn, U)
    profile = engine.get_profile(conn, U)
    goal = _goal(conn)
    tasks = []
    for t in daily["tasks"]:
        meta = engine.TASK_META.get(t["task_type"], {"label": t["task_type"], "icon": "dot", "desc": ""})
        tasks.append({**t, "label": meta["label"], "icon": meta["icon"], "desc": meta["desc"]})
    # 周进度条
    start = dt.date.fromisoformat(plan["start_date"])
    end = dt.date.fromisoformat(plan["end_date"])
    week = []
    today_d = repo.today()
    for i in range((end - start).days + 1):
        d = start + dt.timedelta(days=i)
        drow = conn.execute("SELECT status FROM daily_plans WHERE plan_id=? AND date=?", (plan["id"], d.isoformat())).fetchone()
        st = drow["status"] if drow else ("future" if d > today_d else "none")
        week.append({"date": d.isoformat(), "label": "一二三四五六日"[d.weekday()], "status": st,
                     "is_today": d == today_d})
    # 连续打卡：从今天（若今天完成）或昨天往回数 done 的天数
    streak = 0
    cursor = today_d if daily["status"] == "done" else today_d - dt.timedelta(days=1)
    while True:
        r = conn.execute("SELECT status FROM daily_plans WHERE user_id=? AND date=? AND status='done'",
                         (U, cursor.isoformat())).fetchone()
        if not r:
            break
        streak += 1
        cursor -= dt.timedelta(days=1)

    done_count = sum(1 for t in tasks if t["status"] == "done")
    main_count = sum(1 for t in tasks if not t["adhoc"])
    return {
        "state": "ok", "date": daily["date"], "summary": daily["summary"], "plan_status": daily["status"],
        "total_minutes": daily["total_minutes"], "tasks": tasks, "done_count": done_count, "main_count": main_count,
        "streak": streak, "week": week, "week_index": plan["week_index"], "week_end": plan["end_date"],
        "focus": [{"skill_key": k, "label": placement.skill_label(k)} for k in repo.jl(plan["focus_tags"], [])],
        "profile": {"cefr": profile["cefr"], "weak_points": profile["weak_points"]},
        "goal": {"target_type": goal["target_type"], "daily_minutes": goal["daily_minutes"], "accent": goal["accent"]},
        "week_finished": _today() >= plan["end_date"],
    }


def skip_task(conn, task_id):
    task, daily = _task_and_daily(conn, task_id)
    if task["status"] != "pending":
        raise ApiError(409, "bad_state", "只能跳过还没开始的任务")
    if daily["date"] != _today() or daily["status"] == "expired":
        raise ApiError(409, "task_expired", "这个任务已过期")
    conn.execute("UPDATE tasks SET status='skipped' WHERE id=?", (task_id,))
    rows = _q(conn, "SELECT status, adhoc FROM tasks WHERE daily_plan_id=?", (daily["id"],))
    main = [r for r in rows if not r["adhoc"]]
    done = sum(1 for r in main if r["status"] == "done")
    skipped = sum(1 for r in main if r["status"] == "skipped")
    if done + skipped == len(main):
        conn.execute("UPDATE daily_plans SET status='done' WHERE id=?", (daily["id"],))
    elif done + skipped > 0:
        conn.execute("UPDATE daily_plans SET status='partial' WHERE id=? AND status='active'", (daily["id"],))
    conn.commit()
    return today_view(conn)


# ================================================================ 复习本
def review_view(conn):
    today_end = _today() + " 23:59:59"
    due = _q(conn,
             """SELECT r.content_item_id, r.state, r.due_at, r.lapses, r.reps, c.type, c.title, c.cefr, c.topic, c.body
                FROM review_items r JOIN content_items c ON c.id = r.content_item_id
                WHERE r.user_id=? AND r.due_at <= ? AND c.is_active=1
                ORDER BY r.due_at ASC LIMIT 100""", (U, today_end))
    due_words = []
    for d in due:
        body = repo.jl(d.pop("body"), {})
        d["zh"] = body.get("zh", "")
        d["text"] = body.get("text", "")
        d["is_due"] = True
        if d["type"] == "word":
            due_words.append(d)
    due_sentences = [d for d in due if d["type"] == "sentence"]
    total_due = conn.execute("SELECT COUNT(*) c FROM review_items WHERE user_id=? AND due_at<=?", (U, today_end)).fetchone()["c"]
    total_items = conn.execute("SELECT COUNT(*) c FROM review_items WHERE user_id=?", (U,)).fetchone()["c"]

    rows = _q(conn,
              """SELECT m.id, m.content_item_id, m.skill_key, m.wrong_text, m.correction, m.created_at, m.resolved_at,
                        c.type AS content_type, c.cefr, c.title
                 FROM mistakes m LEFT JOIN content_items c ON c.id = m.content_item_id
                 WHERE m.user_id=? AND m.resolved_at IS NULL ORDER BY m.created_at DESC LIMIT 100""", (U,))
    skill_counts = {}
    for r in rows:
        r["label"] = placement.skill_label(r["skill_key"] or "")
        r["retryable"] = r["content_type"] in ("word", "sentence", "quiz")
        skill_counts[r["skill_key"]] = skill_counts.get(r["skill_key"], 0) + 1
    resolved = conn.execute("SELECT COUNT(*) c FROM mistakes WHERE user_id=? AND resolved_at IS NOT NULL", (U,)).fetchone()["c"]
    return {
        "due_total": total_due, "total_items": total_items, "due_words": due_words[:30],
        "due_sentences": due_sentences[:10], "due_word_count": len([d for d in due if d["type"] == "word"]),
        "mistakes": rows, "skill_counts": [{"skill_key": k, "label": placement.skill_label(k), "count": v}
                                           for k, v in sorted(skill_counts.items(), key=lambda x: -x[1])],
        "resolved_count": resolved,
    }


def _insert_adhoc_task(conn, daily_id, task_type, title, reason, minutes, payload):
    seq = conn.execute("SELECT COALESCE(MAX(seq),0)+1 s FROM tasks WHERE daily_plan_id=?", (daily_id,)).fetchone()["s"]
    tid = repo.new_id("t_")
    conn.execute(
        """INSERT INTO tasks (id, daily_plan_id, seq, task_type, title, reason, est_minutes, payload, status, adhoc)
           VALUES (?,?,?,?,?,?,?,?,?,1)""", (tid, daily_id, seq, task_type, title, reason, minutes, repo.jd(payload), "pending"))
    return tid


def _ensure_today_daily(conn):
    daily, state = engine.ensure_daily(conn, U)
    if state == "need_weekly" or not daily:
        raise ApiError(409, "need_weekly", "本周计划已结束，请先完成周复盘并生成新一周计划")
    return daily


def practice_due(conn):
    """把今日到期的单词做成一次加练任务。"""
    daily = _ensure_today_daily(conn)
    due = engine.due_word_rows(conn, U, _today(), limit=30)
    if not due:
        raise ApiError(400, "nothing_due", "现在没有到期的单词")
    cards = [engine._word_card(w) for w in due[:20]]
    tid = _insert_adhoc_task(conn, daily["id"], "word_review", f"加练 · 复习 {len(cards)} 个到期词",
                             "复习本 · 到期清单", max(2, math.ceil(len(cards) / 3)),
                             {"cards": cards, "threshold": 60})
    conn.commit()
    return {"task_id": tid}


def retry_mistake(conn, mistake_id):
    m = conn.execute("SELECT * FROM mistakes WHERE id=? AND user_id=?", (mistake_id, U)).fetchone()
    if not m:
        raise ApiError(404, "mistake_not_found", "错题不存在")
    if m["resolved_at"]:
        raise ApiError(409, "already_resolved", "这道题已经消错了")
    daily = _ensure_today_daily(conn)
    c = conn.execute("SELECT * FROM content_items WHERE id=?", (m["content_item_id"],)).fetchone()
    if not c:
        raise ApiError(400, "cannot_retry", "这道错题缺少原始内容，无法重练")
    body, ans, tags = repo.jl(c["body"], {}), repo.jl(c["answer"], {}), repo.jl(c["tags"], [])
    if c["type"] == "word":
        body["cefr"] = c["cefr"]
        w = {"id": c["id"], "title": c["title"], "cefr": c["cefr"], "body": body}
        tid = _insert_adhoc_task(conn, daily["id"], "word_review", f"重练 · {c['title']}", "复习本 · 单题重练", 1,
                                 {"cards": [engine._word_card(w)], "threshold": 60})
    elif c["type"] == "sentence":
        tid = _insert_adhoc_task(conn, daily["id"], "shadowing", "重练 · 跟读 1 句", "复习本 · 单句重练", 2,
                                 {"sentences": [{"content_item_id": c["id"], "text": body.get("text", ""),
                                                 "zh": body.get("zh", ""), "tags": tags}],
                                  "threshold": 60, "accent": _goal(conn)["accent"]})
    else:
        skill = tags[0] if tags else "grammar"
        item = {"content_item_id": c["id"], "kind": "grammar", "skill_key": skill, "prompt": body.get("q", ""),
                "options": body.get("options", []), "answer": ans.get("index", 0), "explain": ans.get("explain", "")}
        tid = _insert_adhoc_task(conn, daily["id"], "quiz", "重练 · 1 道语法题", "复习本 · 单题重练", 2, {"items": [item]})
    conn.commit()
    return {"task_id": tid}


# ================================================================ 周复盘与我的
def weekly_view(conn):
    stats = engine.weekly_stats(conn, U)
    if not stats:
        raise ApiError(409, "need_placement", "还没有周计划，先完成摸底测评")
    return stats


def start_next_week(conn):
    res = engine.start_next_week(conn, U)
    conn.commit()
    return {"plan": {"week_index": res["plan"]["week_index"], "start_date": res["plan"]["start_date"],
                     "end_date": res["plan"]["end_date"], "focus": res["focus"]}, "advice": res["advice"]}


def me_view(conn):
    user = _user(conn) or {}
    goal = _goal(conn)
    learner = engine.get_profile(conn, U)
    stats = {}
    stats["tasks_done"] = conn.execute("SELECT COUNT(*) c FROM tasks t JOIN daily_plans d ON d.id=t.daily_plan_id WHERE d.user_id=? AND t.status='done'", (U,)).fetchone()["c"]
    stats["minutes_spent"] = round((conn.execute("SELECT COALESCE(SUM(duration_sec),0) s FROM task_attempts WHERE user_id=? AND status='completed'", (U,)).fetchone()["s"] or 0) / 60)
    stats["reviews_logged"] = conn.execute("SELECT COUNT(*) c FROM review_logs WHERE user_id=?", (U,)).fetchone()["c"]
    stats["active_review_items"] = conn.execute("SELECT COUNT(*) c FROM review_items WHERE user_id=?", (U,)).fetchone()["c"]
    audio_dir = repo.AUDIO_DIR
    stats["audio_files"] = len([f for f in os.listdir(audio_dir) if f.endswith(".webm")]) if os.path.isdir(audio_dir) else 0
    contents = _q(conn, "SELECT source, license, COUNT(*) n FROM content_items WHERE is_active=1 GROUP BY source, license")
    return {
        "user": {"nickname": user.get("nickname", ""), "created_at": user.get("created_at")},
        "goal": goal, "profile": learner, "stats": stats, "sources": contents,
        "llm_enabled": llm.enabled(), "llm_model": llm.model_name() if llm.enabled() else None,
        "llm_config_path": config.config_path(), "db_path": repo.DB_PATH,
        "data_dir": repo.DATA_DIR,
    }


def update_me(conn, data):
    if "nickname" in data:
        nm = (data.get("nickname") or "").strip()[:20]
        if not nm:
            raise ApiError(400, "bad_nickname", "昵称不能为空")
        conn.execute("UPDATE profiles SET nickname=? WHERE user_id=?", (nm, U))
    goal = _goal(conn)
    if goal and any(k in data for k in ("daily_minutes", "accent", "deadline", "target_type", "exam_name")):
        try:
            minutes = int(data.get("daily_minutes", goal["daily_minutes"]))
        except (TypeError, ValueError):
            raise ApiError(400, "bad_minutes", "每日时长必须是数字")
        if minutes < 10 or minutes > 120:
            raise ApiError(400, "bad_minutes", "每日时长需在 10–120 分钟之间")
        accent = data.get("accent", goal["accent"])
        if accent not in ("us", "uk"):
            raise ApiError(400, "bad_accent", "口音只支持美音或英音")
        tt = data.get("target_type", goal["target_type"])
        if tt not in ("general", "speaking", "exam", "work", "travel"):
            raise ApiError(400, "bad_target", "目标类型不合法")
        deadline = data.get("deadline", goal["deadline"])
        if deadline:
            try:
                dt.date.fromisoformat(deadline)
            except (ValueError, TypeError):
                raise ApiError(400, "bad_deadline", "截止日期格式应为 YYYY-MM-DD")
        conn.execute("UPDATE user_goals SET daily_minutes=?, accent=?, deadline=?, target_type=?, exam_name=? WHERE id=?",
                     (minutes, accent, deadline, tt, (data.get("exam_name") or goal["exam_name"]) if tt == "exam" else None, goal["id"]))
    conn.commit()
    return me_view(conn)


def delete_audio(conn):
    removed = 0
    if os.path.isdir(repo.AUDIO_DIR):
        for f in os.listdir(repo.AUDIO_DIR):
            if f.endswith(".webm"):
                os.remove(os.path.join(repo.AUDIO_DIR, f))
                removed += 1
    conn.execute("UPDATE attempt_items SET audio_path=NULL WHERE user_id=?", (U,))
    repo.log_event(conn, U, "audio_deleted", {"files": removed})
    conn.commit()
    return {"removed": removed}


def reset_all(conn):
    tables = ["attempt_items", "task_attempts", "tasks", "daily_plans", "plans", "mistakes", "review_logs",
              "review_items", "skill_states", "learner_profiles", "user_goals", "profiles", "events"]
    for t in tables:
        conn.execute(f"DELETE FROM {t}")
    conn.commit()
    delete_audio(conn)
    return {"ok": True}
