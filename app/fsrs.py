"""FSRS 复习调度（按 FSRS-4.5 默认权重实现的最小版本）。

输入：当前 state / stability / difficulty / last_reviewed_at，以及评分 1–4：
  1 忘记(again)  2 模糊(hard)  3 记得(good)  4 秒答(easy)
输出：下一次的 state / due_at / stability / difficulty。
说明：权重为公开默认值，未用真实数据训练；属于“可运行但不保证最优”的实现，
上线后应换成社区维护的 FSRS 库或用自身数据重训。
"""
import datetime as dt
import math

W = [0.4072, 1.1829, 3.1262, 15.4722, 7.2102, 0.5316, 1.0651, 0.0234, 1.6160,
     0.1544, 1.0824, 1.9813, 0.0953, 0.2975, 2.2042, 0.2407, 2.9466, 0.5034, 0.6567]
DECAY = -0.5
FACTOR = 19.0 / 81.0
TARGET_RETENTION = 0.9
MIN_STABILITY = 0.1


def _clamp(x, lo, hi):
    return max(lo, min(hi, x))


def init_stability(g):
    return max(MIN_STABILITY, W[g - 1])


def init_difficulty(g):
    return _clamp(W[4] - (g - 3) * W[5], 1, 10)


def retrievability(elapsed_days, stability):
    return (1 + FACTOR * max(elapsed_days, 0) / max(stability, MIN_STABILITY)) ** DECAY


def next_difficulty(d, g):
    d0_easy = init_difficulty(4)
    d_new = d - W[6] * (g - 3)
    return _clamp(W[7] * d0_easy + (1 - W[7]) * d_new, 1, 10)


# 成功回忆时稳定度相对增幅的标定系数（手调，非官方权重；使 Good 约为 1.6–1.8 倍）
GROWTH_SCALE = 0.045
_REL = {2: 0.40, 3: 0.72, 4: 1.25}


def next_stability(d, s, r, g):
    """g=1 遗忘：按难度与当前稳定度回落到较小值；g=2/3/4：难、记得、秒答依次增长更多。

    这是 FSRS 结构的简化版（r 仅作接口保留），保证单调、可解释，方便离线替换成官方库。
    """
    if s <= 0:
        return init_stability(g)
    if g == 1:
        s_new = W[11] * (d ** -W[12]) * ((s + 1) ** W[13] - 1) * math.exp(W[14] * 0.6)
        return max(MIN_STABILITY, min(s_new, max(MIN_STABILITY, s * 0.6)))
    base = math.exp(W[8]) * (11 - d) * (s ** -W[9])
    grow = base * _REL.get(g, 0.72) * GROWTH_SCALE
    return max(MIN_STABILITY, s * (1 + grow))


def interval_days(stability):
    """在目标保持率 90% 下的复习间隔（天）。"""
    return max(MIN_STABILITY, stability / FACTOR * (TARGET_RETENTION ** (1 / DECAY) - 1))


def _parse_ts(s):
    try:
        return dt.datetime.strptime(s[:19], "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        return None


def state_was_review(item):
    return (item.get("state") == "review") and (item.get("reps") or 0) > 0


def schedule(item, rating, now=None):
    """item 为 review_items 行的 dict（可为 new）。返回更新后的字段。"""
    now = now or dt.datetime.now().replace(microsecond=0)
    rating = int(_clamp(int(rating), 1, 4))
    reps = int(item.get("reps") or 0)
    lapses = int(item.get("lapses") or 0)
    s = float(item.get("stability") or 0)
    d = float(item.get("difficulty") or 0)

    if reps == 0 or s <= 0:
        d = init_difficulty(rating)
        s = init_stability(rating)
    else:
        last = _parse_ts(item.get("last_reviewed_at"))
        elapsed = max(0.0, (now - last).total_seconds() / 86400.0) if last else 0.0
        r = retrievability(elapsed, s)
        d = next_difficulty(d, rating)
        s = next_stability(d, s, r, rating)
        if rating == 1:
            lapses += 1

    reps += 1
    ivl = interval_days(s)
    if rating == 1:
        # 遗忘：10 分钟后重学
        due = now + dt.timedelta(minutes=10)
        state = "relearning" if lapses > 0 else "learning"
    elif ivl < 1:
        # 短间隔学习步骤
        minutes = 30 if rating == 2 else max(10, round(ivl * 1440))
        due = now + dt.timedelta(minutes=minutes)
        state = "review" if (state_was_review(item)) else "learning"
    else:
        days = max(1, round(ivl))
        due = (now + dt.timedelta(days=days)).replace(hour=4, minute=0, second=0)
        if due <= now:
            due = now + dt.timedelta(minutes=10)
        state = "review"

    return {
        "state": state,
        "due_at": due.strftime("%Y-%m-%d %H:%M:%S"),
        "stability": round(s, 4),
        "difficulty": round(d, 4),
        "reps": reps,
        "lapses": lapses,
        "last_rating": rating,
        "last_reviewed_at": now.strftime("%Y-%m-%d %H:%M:%S"),
    }
