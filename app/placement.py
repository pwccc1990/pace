"""摸底测评：Rasch 自适应词汇、朗读评分、开放问答量规、画像聚合。"""
import math
import re

from . import llm, repo

BAND_LOGIT = {"A1": -1.6, "A2": -0.8, "B1": 0.0, "B2": 0.8, "C1": 1.6, "C2": 2.4}
CUTOFFS = [("A1", -1.2), ("A2", -0.4), ("B1", 0.4), ("B2", 1.2), ("C1", 2.0)]
CEFR_BASE = {"A1": 15, "A2": 30, "B1": 48, "B2": 65, "C1": 82, "C2": 95}
CEFR_ORDER = ["A1", "A2", "B1", "B2", "C1", "C2"]

SKILL_LABELS = {
    "vocab": "词汇词义",
    "pron.th": "th 音", "pron.linking": "连读", "pron.rhythm": "节奏与重音",
    "pron.stress": "句子重音", "pron.intonation": "语调",
    "listen.gist": "听大意", "listen.detail": "听细节",
    "writing.grammar": "句子语法", "writing.vocab": "用词多样",
    "writing.coherence": "连贯衔接", "writing.relevance": "切题展开",
    "grammar.past_tense": "一般过去时", "grammar.articles": "冠词",
    "grammar.prepositions_time": "时间介词", "grammar.comparatives": "比较级与最高级",
    "grammar.present_perfect": "现在完成时", "grammar.conditionals": "条件句",
    "grammar.passive_voice": "被动语态", "grammar.subject_verb_agreement": "主谓一致",
    "grammar.infinitive_gerund": "不定式与动名词", "grammar.modals": "情态动词",
}


def skill_label(key):
    if key in SKILL_LABELS:
        return SKILL_LABELS[key]
    if key.startswith("vocab."):
        return f"{key.split('.', 1)[1]} 词汇词义"
    return key


# ---------- 词汇自适应（对应文档 5.1 的简化 Rasch 代码） ----------
def prob_correct(theta, b):
    return 1.0 / (1.0 + math.exp(-(theta - b)))


def update_theta(theta, b, correct, k=0.7):
    p = prob_correct(theta, b)
    return theta + k * ((1.0 if correct else 0.0) - p)


def estimate_cefr(theta):
    for name, cut in CUTOFFS:
        if theta < cut:
            return name
    return "C2"


def pick_next_word(asked, bank, theta):
    candidates = [q for q in bank if q["id"] not in asked]
    if not candidates:
        return None
    return min(candidates, key=lambda q: (abs(BAND_LOGIT[q["cefr"]] - theta), q["id"]))


# ---------- 朗读评分 ----------
_WORD_RE = re.compile(r"[a-z']+")


def _norm(text):
    return _WORD_RE.findall((text or "").lower().replace("’", "'"))


def word_error_rate(target, transcript):
    ref, hyp = _norm(target), _norm(transcript)
    if not ref:
        return 1.0
    m, n = len(ref), len(hyp)
    dp = list(range(n + 1))
    for i in range(1, m + 1):
        prev, dp[0] = dp[0], i
        for j in range(1, n + 1):
            cur = dp[j]
            cost = 0 if ref[i - 1] == hyp[j - 1] else 1
            dp[j] = min(dp[j] + 1, dp[j - 1] + 1, prev + cost)
            prev = cur
    return dp[n] / m


def score_speech(target, transcript=None, duration_ms=None, self_assess=None):
    """有识别文本则按 WER/语速评分；没有则退回用户自评（并标注来源）。"""
    if transcript and transcript.strip():
        wer = word_error_rate(target, transcript)
        accuracy = round(max(0.0, 100 * (1 - 1.2 * wer)))
        hyp = _norm(transcript)
        ref = _norm(target)
        matched = max(0, len(hyp) - round(wer * len(ref)))
        completeness = round(min(100.0, 100 * matched / max(1, len(ref))))
        minutes = max((duration_ms or 0) / 60000.0, 0.05)
        wpm = len(hyp) / minutes
        fluency = round(max(0.0, min(100.0, 100 - max(0.0, abs(wpm - 135) - 25) * 1.6)))
        total = round(0.5 * accuracy + 0.25 * fluency + 0.25 * completeness)
        return {"total": total, "accuracy": accuracy, "fluency": fluency, "completeness": completeness, "source": "asr"}
    base = {"bad": 45, "ok": 65, "good": 82}.get(self_assess or "ok")
    return {"total": base, "accuracy": base, "fluency": base, "completeness": base, "source": "self"}


# ---------- 开放问答量规 ----------
_STOP = set("a an the and or but so of to in on at for with from by as is am are was were be been being i you he she it we they my your his her our their this that these those have has had do does did will would can could should may might not no yes very really about into over after before during than then there here what which who whom when where why how".split())
_CONNECTORS = ["however", "also", "because", "although", "though", "therefore", "moreover", "furthermore",
               "for example", "in addition", "on the other hand", "finally", "first", "then", "so", "but", "since"]
_PROMPT_HINTS = {"trip", "travel", "place", "visit", "city", "country", "why", "because", "interesting", "interest",
                 "attract", "culture", "food", "people", "scenery", "beach", "mountain"}
_VALUE_ORDER = {"A1": 1, "A2": 2, "B1": 3, "B2": 4, "C1": 5, "C2": 5}


def _clamp5(x):
    return int(max(0, min(5, round(x))))


def heuristic_rubric(text, prompt):
    text = (text or "").strip()
    words = _norm(text)
    content = [w for w in words if w not in _STOP and len(w) > 2]
    sents = [s.strip() for s in re.split(r"[.!?]+", text) if s.strip()]
    low = text.lower()

    avg_len = len(words) / max(1, len(sents))
    grammar = 2
    if 8 <= avg_len <= 26:
        grammar += 1
    if any(c in low for c in ("because", "although", "which", "when", "if ", "that ", "while", "since")):
        grammar += 1
    if len(sents) >= 3 and text[:1].isupper() and all(s[:1].isupper() for s in sents):
        grammar += 1
    if len(words) >= 35:
        grammar += 1
    if len(words) < 15:
        grammar = min(grammar, 2)
    if avg_len > 38:
        grammar -= 1

    # 用词：看命中内置词库的最高等级 + 多样性（词库等级映射由 set_level_hint 注入）
    levels = _LEVEL_HINT
    best = 0
    for w in content:
        lv = levels.get(w)
        if lv:
            best = max(best, _VALUE_ORDER.get(lv, 1))
    diversity = len(set(content)) / max(1, len(content))
    vocab = (best if best else 1) + (1 if diversity >= 0.7 else 0) + (1 if len(content) >= 22 else 0)
    vocab = _clamp5(vocab)

    conn_hits = sum(1 for c in _CONNECTORS if c in low)
    coherence = 1 + min(2, conn_hits) + (1 if len(sents) >= 3 else 0) + (1 if len(content) >= 20 else 0)
    coherence = _clamp5(coherence)

    hints = {w for w in _WORD_RE.findall(low) if w in _PROMPT_HINTS}
    relevance = 2 + min(3, len(hints)) - (0 if len(words) >= 25 else 1)
    relevance = _clamp5(relevance)

    dims = {"grammar": _clamp5(grammar), "vocabulary": vocab, "coherence": coherence, "relevance": relevance}
    names = {"grammar": "句子语法", "vocabulary": "用词", "coherence": "连贯", "relevance": "切题"}
    high = max(dims, key=dims.get)
    lowd = min(dims, key=dims.get)
    comment = f"亮点：{names[high]}（{dims[high]}/5）；可提升：{names[lowd]}（{dims[lowd]}/5）。"
    if len(words) < 30:
        comment += " 篇幅偏短，再补充一两句细节。"
    dims.update({"comment": comment, "source": "heuristic"})
    return dims


def llm_rubric(text, prompt):
    """配置了模型时按四维量规打分；失败或越界返回 None 由启发式兜底。"""
    sys = ("You are an English writing rater. Score the learner's answer to the prompt on four dimensions, "
           "each an integer 0-5: grammar, vocabulary, coherence, relevance. Also give a one-sentence comment "
           "in Chinese. Output ONLY a JSON object with keys grammar, vocabulary, coherence, relevance, comment.")
    user = f"Prompt: {prompt}\nAnswer: {text}"
    data = llm.chat_json(sys, user, max_tokens=300)
    if not data:
        return None
    try:
        out = {k: int(data[k]) for k in ("grammar", "vocabulary", "coherence", "relevance")}
        if any(v < 0 or v > 5 for v in out.values()):
            return None
        out["comment"] = str(data.get("comment", ""))[:80]
        out["source"] = "llm"
        return out
    except (KeyError, TypeError, ValueError):
        return None


_LEVEL_HINT = {}


def set_level_hint(mapping):
    global _LEVEL_HINT
    _LEVEL_HINT = mapping


# ---------- 画像聚合 ----------
def aggregate_profile(conn, user_id):
    """把诊断计划里的作答汇总为 learner_profiles 与 skill_states，并返回画像。"""
    rows = conn.execute(
        """SELECT ai.*, t.task_type, a.state AS attempt_state
           FROM attempt_items ai
           JOIN task_attempts a ON a.id = ai.attempt_id
           JOIN tasks t ON t.id = a.task_id
           WHERE ai.user_id = ? AND a.status = 'completed' AND t.task_type LIKE 'placement_%'
           ORDER BY ai.created_at""", (user_id,)).fetchall()

    theta = 0.0
    for r in rows:
        if r["task_type"] == "placement_word":
            st = repo.jl(r["attempt_state"], {})
            if "theta" in st:
                theta = float(st["theta"])
    cefr = estimate_cefr(theta)

    band_stat = {}
    grammar_stat = {}
    speech_item = None
    open_item = None
    for r in rows:
        snap = repo.jl(r["item_snapshot"], {})
        tt = r["task_type"]
        if tt == "placement_word":
            b = snap.get("cefr") or "A1"
            c, n = band_stat.get(b, (0, 0))
            band_stat[b] = (c + (1 if r["is_correct"] else 0), n + 1)
        elif tt == "placement_grammar":
            k = r["skill_key"]
            c, n = grammar_stat.get(k, (0, 0))
            grammar_stat[k] = (c + (1 if r["is_correct"] else 0), n + 1)
        elif tt == "placement_speech":
            speech_item = r
        elif tt == "placement_open":
            open_item = r

    vocab_score = CEFR_BASE.get(cefr, 48)
    g_total = sum(n for _, n in grammar_stat.values())
    g_correct = sum(c for c, _ in grammar_stat.values())
    grammar_score = round(100 * g_correct / g_total) if g_total else vocab_score
    speech_sub = repo.jl(speech_item["subscores"], {}) if speech_item else {}
    speaking_score = round(speech_sub.get("total", 0)) if speech_item else None
    rubric = repo.jl(open_item["subscores"], {}) if open_item else {}
    writing_score = round(5 * sum(rubric.get(k, 0) for k in ("grammar", "vocabulary", "coherence", "relevance"))) if rubric else None

    # 听力/阅读为代理估计：摸底没有独立听读题，用词汇与语法加权，3 天后由真实练习重估
    listening_score = round(0.55 * vocab_score + 0.45 * grammar_score)
    reading_score = round(0.60 * vocab_score + 0.40 * grammar_score)

    ts = repo.now_iso()

    def upsert_skill(key, mastery, evidence):
        conn.execute(
            """INSERT INTO skill_states (user_id, skill_key, mastery, evidence_count, streak_correct, last_practiced_at, updated_at)
               VALUES (?,?,?,?,0,?,?)
               ON CONFLICT(user_id, skill_key) DO UPDATE SET
                 mastery=excluded.mastery, evidence_count=excluded.evidence_count,
                 last_practiced_at=excluded.last_practiced_at, updated_at=excluded.updated_at""",
            (user_id, key, round(max(0.02, min(0.98, mastery)), 3), evidence, ts, ts))

    for b, (c, n) in band_stat.items():
        upsert_skill(f"vocab.{b}", (c + 0.5) / (n + 1), n)
    for k, (c, n) in grammar_stat.items():
        upsert_skill(k, (c + 0.5) / (n + 1), n)
    if speech_item:
        for tag in repo.jl(speech_item["item_snapshot"], {}).get("tags", []):
            upsert_skill(tag, speech_sub.get("accuracy", 0) / 100.0, 1)
    for dim, key in (("grammar", "writing.grammar"), ("vocabulary", "writing.vocab"),
                     ("coherence", "writing.coherence"), ("relevance", "writing.relevance")):
        if rubric:
            upsert_skill(key, rubric.get(dim, 0) / 5.0, 1)

    # 薄弱点 top3：优先本次摸底答错/低分的技能，其次 mastery 最低
    candidates = []
    for k, (c, n) in grammar_stat.items():
        if c < n:
            candidates.append((c / n, k, f"摸底语法 {n} 题错 {n - c} 题"))
    for b, (c, n) in band_stat.items():
        if n - c >= 1:
            candidates.append((c / n, f"vocab.{b}", f"{b} 词 {n} 题错 {n - c} 题"))
    if speech_item and speaking_score is not None and speaking_score < 75:
        for tag in repo.jl(speech_item["item_snapshot"], {}).get("tags", []):
            candidates.append((speaking_score / 100.0, tag, f"朗读得分 {speaking_score}"))
    if rubric:
        for dim, key in (("grammar", "writing.grammar"), ("vocabulary", "writing.vocab"),
                         ("coherence", "writing.coherence"), ("relevance", "writing.relevance")):
            if rubric.get(dim, 5) <= 2:
                candidates.append((rubric[dim] / 5.0, key, f"开放题{skill_label(key)} {rubric[dim]}/5"))
    candidates.sort(key=lambda x: (x[0], x[1]))

    weak = []
    seen = set()
    for rate, key, detail in candidates:
        if key in seen:
            continue
        seen.add(key)
        row = conn.execute("SELECT mastery FROM skill_states WHERE user_id=? AND skill_key=?", (user_id, key)).fetchone()
        weak.append({"skill_key": key, "label": skill_label(key), "mastery": round(rate, 3),
                     "mastery_state": row["mastery"] if row else round(rate, 3), "detail": detail})
        if len(weak) >= 3:
            break
    if not weak:
        weak.append({"skill_key": f"vocab.{cefr}", "label": f"{cefr} 词汇词义", "mastery": 0.6,
                     "mastery_state": 0.6, "detail": "摸底未发现明显短板，先按当前等级稳扎稳打"})

    skills = {"vocabulary": vocab_score, "grammar": grammar_score, "listening": listening_score,
              "reading": reading_score, "speaking": speaking_score, "writing": writing_score}
    note = ("评分口径：听力与阅读为基于词汇、语法的初始估计，练几天后会被真实练习替换；朗读评分来源：" +
            ("语音识别文本（WER/语速）" if speech_sub.get("source") == "asr" else "用户自评（未获得语音识别）") +
            "；开放题评分来源：" + ("大模型四维量规" if rubric.get("source") == "llm" else "本地启发式量规"))
    conn.execute(
        """INSERT INTO learner_profiles (user_id, cefr, theta, skills, weak_points, note, diagnosed_at, updated_at)
           VALUES (?,?,?,?,?,?,?,?)
           ON CONFLICT(user_id) DO UPDATE SET cefr=excluded.cefr, theta=excluded.theta, skills=excluded.skills,
             weak_points=excluded.weak_points, note=excluded.note, diagnosed_at=excluded.diagnosed_at, updated_at=excluded.updated_at""",
        (user_id, cefr, round(theta, 3), repo.jd(skills), repo.jd(weak), note, ts, ts))
    return {"cefr": cefr, "theta": round(theta, 3), "skills": skills, "weak_points": weak, "note": note}


def get_level_hint_map():
    return dict(_LEVEL_HINT)
