"""计划生成引擎：规则骨架 -> 内容填充（LLM 可选 / 模板兜底）-> 校验 -> 入库。

严格对应设计文档 5.2 与 6.2：
- 任务数、时长、类型白名单只由规则决定；
- 模型只在候选集合内选材并写 reason，且必须通过结构与范围校验；
- 任何失败都降级为模板计划，不阻塞用户。
"""
import datetime as dt
import random

from . import content as C
from . import llm, placement, repo

TASK_ORDER = {"word_review": 0, "listening": 1, "shadowing": 2, "quiz": 3}

TASK_META = {
    "word_review": {"label": "单词复习", "icon": "cards", "desc": "翻卡自评，按遗忘曲线安排复习"},
    "listening": {"label": "听读", "icon": "headphones", "desc": "听对话、答 2 题，顺便认识新词"},
    "shadowing": {"label": "跟读", "icon": "mic", "desc": "听示范、录音、拿分项反馈"},
    "quiz": {"label": "小测", "icon": "check", "desc": "本周词汇与语法混合小测"},
    "placement_word": {"label": "词汇定位", "icon": "cards", "desc": "15 题自适应，找到你的词汇等级"},
    "placement_grammar": {"label": "语法小测", "icon": "check", "desc": "5 题，覆盖 5 个高频语法点"},
    "placement_speech": {"label": "朗读一段", "icon": "mic", "desc": "读一句话，测发音与流利度"},
    "placement_open": {"label": "开放问答", "icon": "pen", "desc": "写几句英文，看表达水平"},
}

CEFR_ORDER = placement.CEFR_ORDER


def band_allowed(profile_cefr, cefr, up=1, down=1):
    if profile_cefr not in CEFR_ORDER or cefr not in CEFR_ORDER:
        return True
    p = CEFR_ORDER.index(profile_cefr)
    c = CEFR_ORDER.index(cefr)
    return (p - down) <= c <= min(len(CEFR_ORDER) - 1, p + up)


def _cut(text, n=30):
    return text if len(text) <= n else text[:n]


# ---------------------------------------------------------------- 骨架
def build_skeleton(daily_minutes, target_type, due_count, weekday):
    """输入每日预算（分钟）、目标类型、到期复习数量、星期（0=周一），输出任务骨架。

    不变量：总时长 == budget；任务类型全部在白名单内；2–4 个任务；
    永远不超过预算。超出约束时退回单项听力。
    """
    budget = int(daily_minutes)
    quiz_day = weekday in (1, 4)  # 周二 / 周五
    slots = []
    listen_share = round(budget * 0.40)
    if listen_share < 3:
        listen_share = budget

    # 1) 小测：用 5 分钟替换当日听力的后半段
    if quiz_day and budget >= 15 and listen_share - 5 >= 2:
        slots.append({"type": "quiz", "minutes": 5})
        listen_share -= 5

    # 2) 跟读：口语目标必选；其他目标在有富余时加入
    sh = 0
    if target_type == "speaking" and budget >= 15:
        sh = max(5, round(budget * 0.25))
    elif budget >= 25 and listen_share + 5 * len(slots) <= round(budget * 0.60):
        sh = max(4, round(budget * 0.20))
    while sh and (budget - sh - listen_share - 5 * len(slots) < 3):
        sh -= 1
    if sh < 4:
        sh = 0

    # 3) 单词复习：到期词 ≥ 5 才出现，且不超过预算 35%
    wr = 0
    if due_count >= 5:
        wr = max(3, min(5, round(budget * 0.35)))
        while wr >= 3 and (budget - wr - listen_share - 5 * len(slots) - sh < 3):
            wr -= 1
        if wr < 3:
            wr = 0

    if wr:
        slots.append({"type": "word_review", "minutes": wr})
    if sh:
        slots.append({"type": "shadowing", "minutes": sh})

    # 4) 听力拿走剩余全部时间，保证总时长精确等于预算
    listen_min = budget - sum(s["minutes"] for s in slots)
    if listen_min < 3:
        return [{"type": "listening", "minutes": budget}]
    slots.append({"type": "listening", "minutes": listen_min})

    # 只有一项时补一个短跟读，保证至少 2 个任务
    if len(slots) == 1 and budget >= 10:
        sh2 = min(4, budget - 3)
        slots = [{"type": "shadowing", "minutes": sh2}, {"type": "listening", "minutes": budget - sh2}]

    slots.sort(key=lambda s: TASK_ORDER[s["type"]])
    return slots


# ---------------------------------------------------------------- 取数
def _rows(conn, sql, args=()):
    return [dict(r) for r in conn.execute(sql, args).fetchall()]


def get_goal(conn, user_id):
    r = conn.execute("SELECT * FROM user_goals WHERE user_id=? AND status='active'", (user_id,)).fetchone()
    return dict(r) if r else None


def get_profile(conn, user_id):
    r = conn.execute("SELECT * FROM learner_profiles WHERE user_id=?", (user_id,)).fetchone()
    if not r:
        return None
    p = dict(r)
    p["skills"] = repo.jl(p["skills"], {})
    p["weak_points"] = repo.jl(p["weak_points"], [])
    return p


def get_active_weekly(conn, user_id):
    r = conn.execute("SELECT * FROM plans WHERE user_id=? AND status='active' AND kind='weekly'", (user_id,)).fetchone()
    return dict(r) if r else None


def top_mistake_skills(conn, user_id, days=7, limit=5):
    since = (repo.today() - dt.timedelta(days=days)).isoformat() + " 00:00:00"
    rows = conn.execute(
        """SELECT skill_key, COUNT(*) c FROM mistakes
           WHERE user_id=? AND created_at>=? AND skill_key IS NOT NULL
           GROUP BY skill_key ORDER BY c DESC, skill_key LIMIT ?""", (user_id, since, limit)).fetchall()
    return [(r["skill_key"], r["c"]) for r in rows]


def completion_rate(conn, user_id, days=3):
    since = (repo.today() - dt.timedelta(days=days)).isoformat()
    r = conn.execute(
        """SELECT
             SUM(CASE WHEN t.status IN ('done','skipped') THEN 1 ELSE 0 END) done,
             COUNT(*) total
           FROM tasks t JOIN daily_plans d ON d.id = t.daily_plan_id
           WHERE d.user_id=? AND d.date>=? AND d.date<?  AND t.adhoc=0""",
        (user_id, since, repo.today().isoformat())).fetchone()
    if not r["total"]:
        return None
    return (r["done"] or 0) / r["total"]


def _recent_content_ids(conn, user_id, task_type, days=3):
    since = (repo.today() - dt.timedelta(days=days)).isoformat()
    rows = conn.execute(
        """SELECT t.payload FROM tasks t JOIN daily_plans d ON d.id=t.daily_plan_id
           WHERE d.user_id=? AND d.date>=? AND t.task_type=?""", (user_id, since, task_type)).fetchall()
    ids = set()
    for r in rows:
        p = repo.jl(r["payload"], {})
        if task_type == "listening" and p.get("dialogue_id"):
            ids.add(p["dialogue_id"])
        elif task_type == "shadowing":
            ids.update(s["content_item_id"] for s in p.get("sentences", []))
    return ids


# ---------------------------------------------------------------- 各题型载荷构造
def _word_card(w):
    return {"content_item_id": w["id"], "word": w["title"], "phonetic": w["body"].get("phonetic", ""),
            "pos": w["body"].get("pos", ""), "zh": w["body"].get("zh", ""), "example": w["body"].get("example", ""),
            "cefr": w["cefr"]}


def _load_content(conn, ids):
    out = {}
    for cid in ids:
        r = conn.execute("SELECT * FROM content_items WHERE id=? AND is_active=1", (cid,)).fetchone()
        if r:
            d = dict(r)
            d["body"] = repo.jl(d["body"], {})
            d["answer"] = repo.jl(d["answer"], {})
            d["tags"] = repo.jl(d["tags"], [])
            out[cid] = d
    return out


def due_word_rows(conn, user_id, date_iso, limit=20):
    rows = conn.execute(
        """SELECT c.*, r.due_at, r.lapses FROM review_items r
           JOIN content_items c ON c.id = r.content_item_id
           WHERE r.user_id=? AND r.due_at <= ? AND c.type='word' AND c.is_active=1
           ORDER BY r.due_at ASC, r.lapses DESC, r.stability ASC LIMIT ?""",
        (user_id, date_iso + " 23:59:59", limit)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["body"] = repo.jl(d["body"], {})
        out.append(d)
    return out


def make_word_mcq(conn, rng, word_row):
    """给一个词条生成 4 选 1 的词义题。"""
    zh = word_row["body"].get("zh", "")
    others = _rows(conn, """SELECT body, cefr FROM content_items WHERE type='word' AND id<>? AND is_active=1
                            AND cefr=?""", (word_row["id"], word_row["cefr"]))
    pool = [repo.jl(o["body"], {}).get("zh") for o in others if repo.jl(o["body"], {}).get("zh") != zh]
    if len(pool) < 3:
        rows = _rows(conn, "SELECT body FROM content_items WHERE type='word' AND id<>? AND is_active=1", (word_row["id"],))
        pool = [repo.jl(o["body"], {}).get("zh") for o in rows if repo.jl(o["body"], {}).get("zh") != zh]
    pool = sorted(set(pool))
    distractors = rng.sample(pool, 3) if len(pool) >= 3 else pool
    options = [zh] + distractors[:3]
    rng.shuffle(options)
    return {
        "content_item_id": word_row["id"], "kind": "word", "skill_key": f"vocab.{word_row['cefr']}",
        "prompt": f"Which meaning matches \u201c{word_row['title']}\u201d?",
        "options": options, "answer": options.index(zh),
        "explain": f"{word_row['title']}：{zh}。例：{word_row['body'].get('example', '')}",
    }


def _pick_weak_skills(profile, mistake_skills, focus_tags):
    weak = []
    for k in (focus_tags or []):
        if k not in weak:
            weak.append(k)
    for k, _ in mistake_skills:
        if k not in weak:
            weak.append(k)
    for w in (profile or {}).get("weak_points", []):
        if w["skill_key"] not in weak:
            weak.append(w["skill_key"])
    return weak


# ---------------------------------------------------------------- 模板填充（兜底 + 默认）
def fill_template(conn, user_id, date_iso, slots, ctx):
    """按规则选材，输出完整任务列表（含冻结 payload），不依赖任何外部服务。"""
    rng = random.Random(f"{user_id}|{date_iso}|v1")
    profile, goal = ctx["profile"], ctx["goal"]
    cefr = profile["cefr"]
    accent = goal["accent"]
    due_words = ctx["due_words"]          # 已取出的到期词（完整行）
    weak = ctx["weak_skills"]
    tasks = []

    for slot in slots:
        ttype, minutes = slot["type"], slot["minutes"]

        if ttype == "word_review":
            cards = [_word_card(w) for w in due_words[: min(12, max(4, minutes * 2))]]
            if not cards:
                continue
            n = len(cards)
            reasons = [f"到期复习 {n} 个词，先清旧账", f"{n} 个词到点了，翻卡过一遍",
                       f"按遗忘曲线，今天该看这 {n} 个词"]
            tasks.append({
                "task_type": ttype, "est_minutes": minutes, "reason": _cut(rng.choice(reasons)),
                "title": f"复习 {n} 个到期词",
                "payload": {"cards": cards, "threshold": 60},
            })

        elif ttype == "listening":
            allowed = [c for c in ctx["dialogues"] if band_allowed(cefr, c["cefr"], up=1)]
            if not allowed:
                allowed = ctx["dialogues"]
            recent = ctx["recent_listening"]
            fresh = [c for c in allowed if c["id"] not in recent]
            pick = rng.choice(fresh or allowed)
            body, ans = pick["body"], pick["answer"]
            quiz = []
            for i, q in enumerate(body.get("quiz", [])):
                a = ans.get("quiz", [{}] * (i + 1))[i] if i < len(ans.get("quiz", [])) else {}
                quiz.append({"id": f"{pick['id']}_q{i + 1}", "q": q["q"], "options": q["options"],
                             "answer": a.get("index", 0), "explain": a.get("explain", ""),
                             "skill_key": q["skill"]})
            # 新词：同主题优先、等级不超过画像 +1、未在复习队列中
            pool = [w for w in ctx["words_allowed"] if w["id"] not in ctx["review_ids"]]
            same_topic = [w for w in pool if w["topic"] == pick["topic"]]
            others = [w for w in pool if w["topic"] != pick["topic"]]
            chosen = rng.sample(same_topic, min(5, len(same_topic)))
            need = 8 - len(chosen)
            chosen += rng.sample(others, min(need, len(others)))
            new_words = [_word_card(w) for w in chosen[:8]]
            topic_zh = C.TOPIC_ZH.get(pick["topic"], pick["topic"])
            reasons = [f"{topic_zh}场景，{pick['cefr']} 难度精听",
                       f"听一段{pick['cefr']}对话，抓主旨和细节",
                       f"{pick['cefr']} 听力 + {len(new_words)} 个新词"]
            tasks.append({
                "task_type": ttype, "est_minutes": minutes, "reason": _cut(rng.choice(reasons)),
                "title": f"听读 · {pick['title']}",
                "payload": {"dialogue_id": pick["id"], "title": pick["title"], "scene": body.get("scene", ""),
                            "cefr": pick["cefr"], "topic": pick["topic"], "lines": body.get("lines", []),
                            "quiz": quiz, "new_words": new_words},
            })

        elif ttype == "shadowing":
            allowed = [s for s in ctx["sentences"] if band_allowed(cefr, s["cefr"], up=1)]
            if not allowed:
                allowed = ctx["sentences"]
            focused = [s for s in allowed if set(s["tags"]) & set(weak)]
            recent = ctx["recent_shadowing"]
            fresh = [s for s in focused if s["id"] not in recent] or [s for s in allowed if s["id"] not in recent]
            pool = fresh or focused or allowed
            rng.shuffle(pool)
            picked = sorted(pool[:4], key=lambda s: s["id"])
            sents = []
            for s in picked:
                sents.append({"content_item_id": s["id"], "text": s["body"].get("text", ""),
                              "zh": s["body"].get("zh", ""), "tags": s["tags"]})
            focus_tag = next((t for t in (sents[0]["tags"] if sents else [])), None)
            label = placement.skill_label(focus_tag) if focus_tag else "发音"
            reasons = [f"补发音：{label}，逐句录音对比", f"重点练{label}，薄弱点在这",
                       f"{len(sents)} 句跟读，盯住{label}"]
            tasks.append({
                "task_type": ttype, "est_minutes": minutes, "reason": _cut(rng.choice(reasons)),
                "title": f"跟读 {len(sents)} 句 · {label}",
                "payload": {"sentences": sents, "threshold": 60, "accent": accent},
            })

        elif ttype == "quiz":
            items = []
            # 2 道语法题：来自薄弱语法点
            g_skills = [k for k in weak if k.startswith("grammar.")]
            pool_g = [g for g in ctx["grammar_all"] if g["skill_key"] in g_skills and band_allowed(cefr, g["cefr"], up=2)]
            if len(pool_g) < 2:
                pool_g += [g for g in ctx["grammar_all"] if band_allowed(cefr, g["cefr"], up=2) and g not in pool_g]
            rng.shuffle(pool_g)
            for g in pool_g[:2]:
                opts = list(g["options"])
                items.append({"content_item_id": g["id"], "kind": "grammar", "skill_key": g["skill_key"],
                              "prompt": g["q"], "options": opts, "answer": g["answer"], "explain": g["explain"]})
            # 3 道词义题：优先到期词
            seed_words = due_words[:] or ctx["words_allowed"][:]
            rng.shuffle(seed_words)
            used_g = {it["content_item_id"] for it in items}
            used_w = set()
            for w in seed_words:
                if len([i for i in items if i["kind"] == "word"]) >= 3:
                    break
                if w["id"] in used_w:
                    continue
                items.append(make_word_mcq(conn, rng, w))
                used_w.add(w["id"])
            if len(items) < 3:
                continue
            reasons = ["周五小测：本周词汇 + 语法混合复习" if date_iso and ctx["weekday"] == 4 else "周二小测：本周词汇 + 语法混合复习",
                       "5 道混合题，检查这周的旧账"]
            tasks.append({
                "task_type": ttype, "est_minutes": minutes, "reason": _cut(rng.choice(reasons)),
                "title": f"小测 · {len(items)} 题", "payload": {"items": items},
            })

    return tasks


# ---------------------------------------------------------------- LLM 填充 + 校验
def fill_with_llm(conn, user_id, date_iso, slots, template_tasks, ctx):
    """让模型在候选集合内选材、写 reason。任何校验失败都返回 (None, 错误摘要)。"""
    if not llm.enabled() or llm.breaker_open():
        return None, "disabled_or_open"
    cand = {}
    lines = []
    for t in template_tasks:
        tt = t["task_type"]
        if tt == "word_review":
            ids = [w["id"] for w in ctx["due_words"]][:20]
            cand[tt] = ids
        elif tt == "listening":
            ids = [c["id"] for c in ctx["dialogues"]]
            cand[tt] = [i for i in ids]
        elif tt == "shadowing":
            ids = [s["id"] for s in ctx["sentences"]]
            cand[tt] = ids
        else:
            cand[tt] = []
    meta = {w["id"]: ("word", w["cefr"], w["topic"], w["title"]) for w in ctx["due_words"]}
    meta.update({c["id"]: ("dialogue", c["cefr"], c["topic"], c["title"]) for c in ctx["dialogues"]})
    meta.update({s["id"]: ("sentence", s["cefr"], "pron", s["body"].get("text", "")[:40]) for s in ctx["sentences"]})
    for tt, ids in cand.items():
        if not ids:
            continue
        lines.append(f"[{tt}] " + "; ".join(f"{i} | {meta[i][1]} | {meta[i][2]} | {meta[i][3]}" for i in ids[:20] if i in meta))
    skeleton_txt = ", ".join(f"{s['type']} {s['minutes']}min" for s in slots)
    system = ("You are the content selector of an English learning app. You MUST only pick ids from the candidate lists. "
              "Never invent ids. Never change task types or minutes. Output ONLY JSON: "
              '{"tasks":[{"task_type":"...","reason":"<=30 Chinese chars, specific to the learner",'
              '"items":["id1","id2"]}]}')
    user = (f"Learner CEFR: {ctx['profile']['cefr']}. Daily goal: {ctx['goal']['target_type']}. "
            f"Weak skills: {', '.join(ctx['weak_skills'][:5]) or 'none'}.\n"
            f"Required tasks (fixed): {skeleton_txt}\nCandidates:\n" + "\n".join(lines))
    data = llm.chat_json(system, user, max_tokens=600)
    err = validate_llm_fill(data, slots, cand, ctx["profile"]["cefr"])
    if err:
        return None, err
    out = []
    by_type = {t["task_type"]: t for t in template_tasks}
    for item in data["tasks"]:
        tt = item["task_type"]
        base = by_type.get(tt)
        if not base:
            return None, "unexpected_task_type"
        merged = dict(base)
        merged["reason"] = _cut(str(item["reason"]).strip())
        if tt == "word_review":
            order = {w["id"]: w for w in ctx["due_words"]}
            merged["payload"] = {"cards": [_word_card(order[i]) for i in item["items"]], "threshold": 60}
        elif tt == "listening":
            row = next((c for c in ctx["dialogues"] if c["id"] == item["items"][0]), None)
            if row:
                body, ans = row["body"], row["answer"]
                playlist = []
                for i, q in enumerate(body.get("quiz", [])):
                    a = ans.get("quiz", [{}] * (i + 1))[i] if i < len(ans.get("quiz", [])) else {}
                    playlist.append({"id": f"{row['id']}_q{i + 1}", "q": q["q"], "options": q["options"],
                                     "answer": a.get("index", 0), "explain": a.get("explain", ""), "skill_key": q["skill"]})
                merged["payload"] = {"dialogue_id": row["id"], "title": row["title"], "scene": body.get("scene", ""),
                                     "cefr": row["cefr"], "topic": row["topic"], "lines": body.get("lines", []),
                                     "quiz": playlist, "new_words": base["payload"].get("new_words", [])}
                merged["title"] = f"听读 · {row['title']}"
        elif tt == "shadowing":
            order = {s["id"]: s for s in ctx["sentences"]}
            sents = [{"content_item_id": i, "text": order[i]["body"].get("text", ""),
                      "zh": order[i]["body"].get("zh", ""), "tags": order[i]["tags"]} for i in item["items"] if i in order]
            merged["payload"] = {"sentences": sents, "threshold": 60, "accent": ctx["goal"]["accent"]}
            focus_tag = next((t for t in (sents[0]["tags"] if sents else [])), None)
            merged["title"] = f"跟读 {len(sents)} 句 · {placement.skill_label(focus_tag) if focus_tag else '发音'}"
        out.append(merged)
    return out, None


def validate_llm_fill(data, slots, cand, profile_cefr):
    """文档表 16 的校验：结构 -> 候选集合 -> 任务类型与数量 -> 难度 -> 理由。"""
    if not isinstance(data, dict) or not isinstance(data.get("tasks"), list):
        return "bad_structure"
    tasks = data["tasks"]
    if len(tasks) != len(slots):
        return "task_count_mismatch"
    want = [s["type"] for s in slots]
    got = [t.get("task_type") for t in tasks if isinstance(t, dict)]
    if sorted(want) != sorted(got):
        return "task_types_mismatch"
    for t in tasks:
        reason = t.get("reason")
        if not isinstance(reason, str) or not (1 <= len(reason.strip()) <= 30):
            return "bad_reason"
        items = t.get("items")
        if not isinstance(items, list) or not items:
            return "empty_items"
        allowed = set(cand.get(t["task_type"], []))
        if t["task_type"] == "quiz":
            return "llm_must_not_fill_quiz"
        if not allowed or not all(isinstance(i, str) and i in allowed for i in items):
            return "item_out_of_candidates"
        if len(items) > (12 if t["task_type"] == "word_review" else (5 if t["task_type"] == "shadowing" else 1)):
            return "too_many_items"
    return None


# ---------------------------------------------------------------- 生成与入库
def _load_ctx(conn, user_id, date_iso):
    goal = get_goal(conn, user_id)
    profile = get_profile(conn, user_id)
    if not goal or not profile:
        raise ValueError("缺少目标或画像，无法生成计划")
    cefr = profile["cefr"]
    all_words = _rows(conn, "SELECT * FROM content_items WHERE type='word' AND is_active=1")
    for w in all_words:
        w["body"] = repo.jl(w["body"], {})
    allowed = [w for w in all_words if band_allowed(cefr, w["cefr"], up=1, down=0)]
    review_ids = {r["content_item_id"] for r in conn.execute(
        "SELECT content_item_id FROM review_items WHERE user_id=?", (user_id,)).fetchall()}
    dialogues = []
    for r in _rows(conn, "SELECT * FROM content_items WHERE type='dialogue' AND is_active=1"):
        r["body"] = repo.jl(r["body"], {})
        r["answer"] = repo.jl(r["answer"], {})
        dialogues.append(r)
    sentences = []
    for r in _rows(conn, "SELECT * FROM content_items WHERE type='sentence' AND is_active=1"):
        r["body"] = repo.jl(r["body"], {})
        r["tags"] = repo.jl(r["tags"], [])
        sentences.append(r)
    grammar = []
    for r in _rows(conn, "SELECT * FROM content_items WHERE type='quiz' AND is_active=1"):
        r["body"] = repo.jl(r["body"], {})
        r["answer"] = repo.jl(r["answer"], {})
        r["tags"] = repo.jl(r["tags"], [])
        grammar.append({"id": r["id"], "cefr": r["cefr"], "skill_key": r["tags"][0] if r["tags"] else "grammar",
                        "q": r["body"].get("q", ""), "options": r["body"].get("options", []),
                        "answer": r["answer"].get("index", 0), "explain": r["answer"].get("explain", "")})
    due_count = conn.execute(
        """SELECT COUNT(*) c FROM review_items r JOIN content_items c ON c.id = r.content_item_id
           WHERE r.user_id=? AND r.due_at <= ? AND c.type='word' AND c.is_active=1""",
        (user_id, date_iso + " 23:59:59")).fetchone()["c"]
    return {
        "goal": goal, "profile": profile, "due_words": due_word_rows(conn, user_id, date_iso, limit=20),
        "due_count": due_count, "weak_skills": _pick_weak_skills(profile, top_mistake_skills(conn, user_id), ctx_focus(conn, user_id)),
        "words_allowed": allowed, "review_ids": review_ids, "dialogues": dialogues, "sentences": sentences,
        "grammar_all": grammar, "weekday": dt.date.fromisoformat(date_iso).weekday(),
        "recent_listening": _recent_content_ids(conn, user_id, "listening"),
        "recent_shadowing": _recent_content_ids(conn, user_id, "shadowing"),
    }


def ctx_focus(conn, user_id):
    r = conn.execute("SELECT focus_tags FROM plans WHERE user_id=? AND status='active' AND kind='weekly'", (user_id,)).fetchone()
    return repo.jl(r["focus_tags"], []) if r else []


def generate_day(conn, user_id, date_iso):
    """生成某天计划并入库，返回 (daily_plan, tasks)。"""
    ctx = _load_ctx(conn, user_id, date_iso)
    goal, profile = ctx["goal"], ctx["profile"]
    slots = build_skeleton(goal["daily_minutes"], goal["target_type"], ctx["due_count"], ctx["weekday"])

    template_tasks = fill_template(conn, user_id, date_iso, slots, ctx)
    # 模板填充可能因候选不足少产出任务；用剩余时间补足，保持总时长 = 预算
    template_tasks = _rebalance(slots, template_tasks, goal["daily_minutes"], ctx, conn, user_id, date_iso)

    tasks = template_tasks
    fill_source = "template"
    if llm.enabled():
        llm_tasks, err = fill_with_llm(conn, user_id, date_iso, slots, template_tasks, ctx)
        if llm_tasks:
            tasks, fill_source = llm_tasks, "llm"
        else:
            repo.log_event(conn, user_id, "llm_validation_failed", {"stage": "plan_fill", "err": err})
    if fill_source == "template" and llm.enabled():
        repo.log_event(conn, user_id, "plan_fallback_used", {"reason": "llm_fill_unavailable"})

    total = sum(t["est_minutes"] for t in tasks)
    assert total == goal["daily_minutes"], f"skeleton mismatch {total} != {goal['daily_minutes']}"
    plan = get_active_weekly(conn, user_id)
    daily = _persist_day(conn, user_id, plan, date_iso, tasks, fill_source)
    repo.log_event(conn, user_id, "daily_plan_generated", {"date": date_iso, "source": fill_source,
                                                          "tasks": [t["task_type"] for t in tasks]})
    return daily


def _rebalance(slots, tasks, budget, ctx, conn, user_id, date_iso):
    """模板任务若缺项（例如到期词不够），把它的分钟数并入听力，保证总时长仍等于预算。"""
    got = [t["task_type"] for t in tasks]
    dropped_min = sum(s["minutes"] for s in slots if s["type"] not in got)
    if not dropped_min and tasks and sum(t["est_minutes"] for t in tasks) == budget:
        return tasks
    keep = [t for t in tasks if t["task_type"] != "listening"]
    listen = next((dict(t) for t in tasks if t["task_type"] == "listening"), None)
    if listen is None:
        picked = fill_template(conn, user_id, date_iso, [{"type": "listening", "minutes": budget}], ctx)
        if not picked:
            raise RuntimeError("内容库缺少可用的听力对话")
        listen = picked[0]
    listen["est_minutes"] = budget - sum(t["est_minutes"] for t in keep)
    out = keep + [listen]
    out.sort(key=lambda t: TASK_ORDER.get(t["task_type"], 9))
    return out


def _persist_day(conn, user_id, plan, date_iso, tasks, fill_source):
    if not plan:
        raise ValueError("没有 active 的周计划")
    dp_id = "dp_" + date_iso.replace("-", "")
    ts = repo.now_iso()
    existing = conn.execute("SELECT id FROM daily_plans WHERE plan_id=? AND date=?", (plan["id"], date_iso)).fetchone()
    if existing:
        dp_id = existing["id"]
    else:
        conn.execute(
            """INSERT INTO daily_plans (id, user_id, plan_id, date, focus_tags, total_minutes, summary, status, created_at)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (dp_id, user_id, plan["id"], date_iso, plan["focus_tags"], sum(t["est_minutes"] for t in tasks),
             _summary(tasks, fill_source), "active", ts))
    for i, t in enumerate(tasks, start=1):
        conn.execute(
            """INSERT INTO tasks (id, daily_plan_id, seq, task_type, title, reason, est_minutes, payload, status)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (repo.new_id("t_"), dp_id, i, t["task_type"], t["title"], t["reason"], t["est_minutes"],
             repo.jd(t["payload"]), "pending"))
    conn.commit()
    return get_daily(conn, user_id, date_iso, plan["id"])


def _summary(tasks, source):
    labels = "、".join(TASK_META.get(t["task_type"], {}).get("label", t["task_type"]) for t in tasks)
    return f"{len(tasks)} 项任务：{labels}；按你的每日时长预算排好（来源：{'模型选材' if source == 'llm' else '规则模板'}）"


def get_daily(conn, user_id, date_iso, plan_id=None):
    if plan_id:
        dp = conn.execute("SELECT * FROM daily_plans WHERE user_id=? AND plan_id=? AND date=?",
                          (user_id, plan_id, date_iso)).fetchone()
    else:
        dp = conn.execute("SELECT * FROM daily_plans WHERE user_id=? AND date=? ORDER BY created_at DESC LIMIT 1",
                          (user_id, date_iso)).fetchone()
    if not dp:
        return None
    d = dict(dp)
    rows = conn.execute("SELECT id, seq, task_type, title, reason, est_minutes, status, adhoc FROM tasks WHERE daily_plan_id=? ORDER BY seq",
                        (d["id"],)).fetchall()
    d["tasks"] = [dict(r) for r in rows]
    d["focus_tags"] = repo.jl(d["focus_tags"], [])
    return d


def expire_old_plans(conn, user_id, today_iso):
    """把今天之前仍未结束的每日计划标为 expired（昨日任务不顺延为今日任务）。"""
    conn.execute(
        """UPDATE daily_plans SET status='expired'
           WHERE user_id=? AND date < ? AND status IN ('active','partial')""", (user_id, today_iso))
    conn.commit()


def ensure_daily(conn, user_id, now=None):
    """用户打开首页时调用：把过去日期标过期，今天没有计划就惰性生成。

    返回 (daily, state)：state 为 'ok' | 'need_weekly'（本周计划已到期，需要周复盘）。
    """
    today_iso = (now or repo.today()).isoformat()
    expire_old_plans(conn, user_id, today_iso)
    plan = get_active_weekly(conn, user_id)
    if not plan or today_iso > plan["end_date"]:
        return None, "need_weekly"
    daily = get_daily(conn, user_id, today_iso, plan["id"])
    if daily:
        return daily, "ok"
    return generate_day(conn, user_id, today_iso), "ok"


# ---------------------------------------------------------------- 周计划与周复盘
def baseline_snapshot(conn, user_id):
    states = {r["skill_key"]: round(r["mastery"], 3) for r in conn.execute(
        "SELECT skill_key, mastery FROM skill_states WHERE user_id=?", (user_id,)).fetchall()}
    prof = get_profile(conn, user_id)
    return {"cefr": prof["cefr"] if prof else None, "skills": prof["skills"] if prof else {}, "skill_mastery": states}


def create_weekly_plan(conn, user_id, week_index, start_date, focus_tags, baseline=None, goal_id=None):
    conn.execute("UPDATE plans SET status='done' WHERE user_id=? AND status='active'", (user_id,))
    end = (dt.date.fromisoformat(start_date) + dt.timedelta(days=6)).isoformat()
    plan_id = repo.new_id("p_")
    conn.execute(
        """INSERT INTO plans (id, user_id, goal_id, kind, week_index, start_date, end_date, status, focus_tags, baseline, created_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (plan_id, user_id, goal_id, "weekly", week_index, start_date, end, "active", repo.jd(focus_tags or []),
         repo.jd(baseline or baseline_snapshot(conn, user_id)), repo.now_iso()))
    conn.commit()
    return get_active_weekly(conn, user_id)


def initial_focus_tags(profile):
    tags = []
    for w in profile.get("weak_points", []):
        k = w["skill_key"]
        if k in tags:
            continue
        tags.append(k)
        if len(tags) >= 2:
            break
    return tags or [f"vocab.{profile.get('cefr', 'B1')}"]


def weekly_stats(conn, user_id):
    plan = get_active_weekly(conn, user_id)
    if not plan:
        return None
    start, end = plan["start_date"], plan["end_date"]
    today_iso = repo.today().isoformat()
    days = conn.execute("SELECT * FROM daily_plans WHERE plan_id=? ORDER BY date", (plan["id"],)).fetchall()
    total = done = skipped = 0
    active_days = 0
    secs = 0
    per_day = []
    for d in days:
        ts = conn.execute("SELECT t.status, t.adhoc, a.duration_sec, a.id aid FROM tasks t "
                          "LEFT JOIN task_attempts a ON a.task_id=t.id AND a.status='completed' "
                          "WHERE t.daily_plan_id=?", (d["id"],)).fetchall()
        t_all = [r for r in ts if not r["adhoc"]]
        d_done = sum(1 for r in t_all if r["status"] == "done")
        d_skip = sum(1 for r in t_all if r["status"] == "skipped")
        total += len(t_all)
        done += d_done
        skipped += d_skip
        if d_done or d_skip:
            active_days += 1
        secs += sum((r["duration_sec"] or 0) for r in ts)
        per_day.append({"date": d["date"], "status": d["status"], "done": d_done, "total": len(t_all),
                        "minutes": d["total_minutes"]})
    completion = round(done / total, 3) if total else 0.0
    base = repo.jl(plan["baseline"], {})
    base_m = base.get("skill_mastery", {})
    deltas = []
    for r in conn.execute("SELECT skill_key, mastery, evidence_count FROM skill_states WHERE user_id=? ORDER BY mastery",
                          (user_id,)).fetchall():
        if r["skill_key"] in base_m:
            delta = round(r["mastery"] - base_m[r["skill_key"]], 3)
            if abs(delta) >= 0.01 or r["skill_key"] in repo.jl(plan["focus_tags"], []):
                deltas.append({"skill_key": r["skill_key"], "label": placement.skill_label(r["skill_key"]),
                               "before": base_m[r["skill_key"]], "after": round(r["mastery"], 3),
                               "delta": delta, "evidence": r["evidence_count"]})
    deltas.sort(key=lambda x: x["delta"], reverse=True)

    week_start = start + " 00:00:00"
    top = conn.execute(
        """SELECT skill_key, COUNT(*) c FROM mistakes WHERE user_id=? AND created_at>=?
           GROUP BY skill_key ORDER BY c DESC, skill_key LIMIT 3""", (user_id, week_start)).fetchall()
    top_mistakes = [{"skill_key": r["skill_key"], "label": placement.skill_label(r["skill_key"]), "count": r["c"]} for r in top]
    unresolved = conn.execute("SELECT COUNT(*) c FROM mistakes WHERE user_id=? AND resolved_at IS NULL", (user_id,)).fetchone()["c"]
    review_due = conn.execute("SELECT COUNT(*) c FROM review_items WHERE user_id=? AND due_at <= ?",
                              (user_id, today_iso + " 23:59:59")).fetchone()["c"]
    review_total = conn.execute("SELECT COUNT(*) c FROM review_items WHERE user_id=?", (user_id,)).fetchone()["c"]

    # 建议与下周重点：都要写出依据
    finished = today_iso >= end
    if total == 0:
        advice = "这一周还没有生成过每日计划，先完成今天的计划再来看复盘。"
    elif not finished and completion < 0.4:
        advice = (f"本周还在进行中：已安排 {total} 项、完成 {done} 项，先不用调整配速；"
                  f"到 {end} 结算时若完成率仍低于 40%，再考虑把每日时长下调约 25%。")
    elif completion < 0.4:
        advice = f"本周完成率只有 {round(completion * 100)}%，建议把每日时长从 {_goal_minutes(conn, user_id)} 分钟下调约 25%，先把习惯立住。"
    elif completion >= 0.8:
        avg_score = _avg_score(conn, user_id, week_start)
        if avg_score is not None and avg_score >= 80:
            advice = f"完成率 {round(completion * 100)}%、平均分 {round(avg_score)}，节奏稳，可以考虑在「我的」里每天加 5 分钟或增加新词。"
        else:
            advice = f"完成率 {round(completion * 100)}% 很稳；平均分 {round(avg_score or 0)}，下周重点放在错得最多的知识点上。"
    else:
        advice = f"完成率 {round(completion * 100)}%，保持在现有配速，先补齐未完成的任务类型。"

    focus = []
    for t in top_mistakes:
        if t["count"] >= 1 and t["skill_key"] not in focus:
            focus.append(t["skill_key"])
    for d in sorted(deltas, key=lambda x: x["after"])[:3]:
        if d["skill_key"] not in focus:
            focus.append(d["skill_key"])
    focus = focus[:2] or repo.jl(plan["focus_tags"], [])

    return {
        "plan": {"id": plan["id"], "week_index": plan["week_index"], "start_date": start, "end_date": end,
                 "focus_tags": repo.jl(plan["focus_tags"], [])},
        "today": today_iso, "finished": finished,
        "tasks_total": total, "tasks_done": done, "tasks_skipped": skipped,
        "completion_rate": completion, "active_days": active_days, "days_planned": len(days),
        "minutes_spent": round(secs / 60),
        "per_day": per_day, "skill_deltas": deltas, "top_mistakes": top_mistakes,
        "unresolved_mistakes": unresolved, "review_due": review_due, "review_total": review_total,
        "advice": advice, "next_focus": focus,
        "cefr_before": base.get("cefr"), "cefr_now": (get_profile(conn, user_id) or {}).get("cefr"),
    }


def _goal_minutes(conn, user_id):
    g = get_goal(conn, user_id)
    return g["daily_minutes"] if g else 20


def _avg_score(conn, user_id, since):
    r = conn.execute(
        """SELECT AVG(a.score) s FROM task_attempts a JOIN tasks t ON t.id=a.task_id
           JOIN daily_plans d ON d.id=t.daily_plan_id
           WHERE a.user_id=? AND a.status='completed' AND d.date>=?""", (user_id, since[:10])).fetchone()
    return r["s"]


def start_next_week(conn, user_id):
    stats = weekly_stats(conn, user_id)
    if not stats:
        raise ValueError("没有可复盘的周计划")
    plan = get_active_weekly(conn, user_id)
    goal = get_goal(conn, user_id)
    profile = get_profile(conn, user_id)
    baseline = baseline_snapshot(conn, user_id)
    start = repo.today().isoformat()
    new_plan = create_weekly_plan(conn, user_id, (plan["week_index"] or 1) + 1, start, stats["next_focus"],
                                  baseline=baseline, goal_id=goal["id"] if goal else None)
    repo.log_event(conn, user_id, "weekly_review_done", {"week": plan["week_index"], "next_focus": stats["next_focus"]})
    return {"plan": new_plan, "focus": stats["next_focus"], "advice": stats["advice"]}
