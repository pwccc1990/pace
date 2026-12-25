"""核心逻辑测试：python3 -m unittest discover -s tests -v（在 pace 目录下运行）"""
import datetime as dt
import os
import sys
import tempfile
import unittest

TMP = tempfile.mkdtemp(prefix="pace_test_")
os.environ["PACE_DATA_DIR"] = TMP
os.environ["PACE_CONFIG"] = os.path.join(TMP, "no-such-config.json")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from app import content, engine, fsrs, placement, repo, service  # noqa: E402

U = repo.LOCAL_USER


def setUpModule():
    repo.init_db()
    conn = repo.connect()
    content.seed(conn)
    rows = conn.execute("SELECT title, cefr FROM content_items WHERE type='word' AND is_active=1").fetchall()
    placement.set_level_hint({r["title"].lower(): r["cefr"] for r in rows})
    conn.close()


class SkeletonTest(unittest.TestCase):
    def test_invariants_all_combinations(self):
        allowed = {"word_review", "listening", "shadowing", "quiz"}
        for budget in range(10, 121, 5):
            for due in (0, 3, 5, 12, 40):
                for target in ("general", "speaking", "exam", "work", "travel"):
                    for weekday in range(7):
                        slots = engine.build_skeleton(budget, target, due, weekday)
                        types = [s["type"] for s in slots]
                        self.assertEqual(sum(s["minutes"] for s in slots), budget, (budget, due, target, weekday, slots))
                        self.assertTrue(2 <= len(slots) <= 4, slots)
                        self.assertTrue(set(types) <= allowed, slots)
                        self.assertEqual(len(types), len(set(types)), slots)
                        self.assertTrue(all(s["minutes"] >= 3 for s in slots), slots)
                        if "quiz" in types:
                            self.assertIn(weekday, (1, 4))
                        if due < 5:
                            self.assertNotIn("word_review", types)
                        if target == "speaking" and budget >= 15:
                            self.assertIn("shadowing", types)

    def test_no_task_exceeds_budget_even_tiny(self):
        slots = engine.build_skeleton(10, "general", 0, 0)
        self.assertEqual(len(slots), 2)
        self.assertEqual(sum(s["minutes"] for s in slots), 10)


class FsrsTest(unittest.TestCase):
    def test_new_item_intervals(self):
        now = dt.datetime(2026, 1, 1, 9, 0, 0)
        s3 = fsrs.schedule({"reps": 0}, 3, now)
        s4 = fsrs.schedule({"reps": 0}, 4, now)
        s1 = fsrs.schedule({"reps": 0}, 1, now)
        self.assertGreater(s4["stability"], s3["stability"])
        self.assertGreater(s3["stability"], s1["stability"])
        self.assertEqual(s3["reps"], 1)
        self.assertTrue(s3["due_at"] > now.strftime("%Y-%m-%d %H:%M:%S"))

    def test_good_review_grows_stability(self):
        now = dt.datetime(2026, 1, 1, 9, 0, 0)
        first = fsrs.schedule({"reps": 0}, 3, now)
        item = {"reps": 1, "stability": first["stability"], "difficulty": first["difficulty"],
                "lapses": 0, "last_reviewed_at": first["last_reviewed_at"]}
        later = now + dt.timedelta(days=3)
        second = fsrs.schedule(item, 3, later)
        self.assertGreater(second["stability"], first["stability"])
        self.assertGreater(fsrs.interval_days(second["stability"]), fsrs.interval_days(first["stability"]))

    def test_lapse_increments(self):
        now = dt.datetime(2026, 1, 1, 9, 0, 0)
        first = fsrs.schedule({"reps": 0}, 3, now)
        item = {"reps": 1, "stability": first["stability"], "difficulty": first["difficulty"],
                "lapses": 0, "last_reviewed_at": first["last_reviewed_at"]}
        again = fsrs.schedule(item, 1, now + dt.timedelta(days=2))
        self.assertEqual(again["lapses"], 1)
        self.assertEqual(again["state"], "relearning")


class AdaptiveTest(unittest.TestCase):
    def test_theta_moves_in_right_direction(self):
        up = placement.update_theta(0.0, placement.BAND_LOGIT["B1"], True)
        down = placement.update_theta(0.0, placement.BAND_LOGIT["B1"], False)
        self.assertGreater(up, 0.0)
        self.assertLess(down, 0.0)

    def test_cefr_monotonic(self):
        levels = [placement.estimate_cefr(t) for t in (-3, -1.0, -0.6, 0.0, 0.8, 1.6, 2.5)]
        self.assertEqual(levels, ["A1", "A2", "A2", "B1", "B2", "C1", "C2"])

    def test_pick_next_is_closest_band(self):
        bank = [{"id": f"w{i}", "cefr": c} for i, c in enumerate(["A1", "A2", "B1", "B2", "C1"])]
        self.assertEqual(placement.pick_next_word([], bank, 0.05)["cefr"], "B1")
        self.assertEqual(placement.pick_next_word([], bank, 0.9)["cefr"], "B2")

    def test_speech_scoring(self):
        target = "If I had more time, I would travel around the country."
        perfect = placement.score_speech(target, target, 6000)
        garbage = placement.score_speech(target, "hello world", 6000)
        self.assertGreaterEqual(perfect["total"], 90)
        self.assertLess(garbage["total"], 50)
        self.assertEqual(perfect["source"], "asr")
        self.assertEqual(placement.score_speech(target, None, 3000, "ok")["source"], "self")

    def test_rubric_orders_quality(self):
        prompt = "Describe a recent trip or a place you would like to visit. Why does it interest you?"
        weak = placement.heuristic_rubric("I like travel. It is good.", prompt)
        strong = placement.heuristic_rubric(
            "Last summer I visited Kyoto, because I wanted to see the old temples. Although the city was crowded, "
            "the gardens were peaceful. For example, the bamboo forest was quieter than I expected. "
            "I would like to go back next year.", prompt)
        total = lambda r: r["grammar"] + r["vocabulary"] + r["coherence"] + r["relevance"]
        self.assertGreater(total(strong), total(weak))


class EndToEndTest(unittest.TestCase):
    def setUp(self):
        self.conn = repo.connect()
        service.reset_all(self.conn)
        service.login(self.conn, "测试同学")
        service.save_goals(self.conn, {"target_type": "speaking", "daily_minutes": 20, "accent": "us"})

    def tearDown(self):
        self.conn.close()

    def _run_placement(self):
        conn = self.conn
        init = service.placement_init(conn)
        tasks = {t["task_type"]: t["id"] for t in init["tasks"]}
        # 1) 自适应词汇：前 10 题答对，后 5 题答错
        st = service.start_task(conn, tasks["placement_word"])
        aid, q = st["attempt_id"], st["question"]
        for i in range(15):
            state = repo.jl(conn.execute("SELECT state FROM task_attempts WHERE id=?", (aid,)).fetchone()["state"], {})
            ans = state["current"]["answer_idx"]
            choice = ans if i < 10 else (ans + 1) % 4
            res = service.placement_word_answer(conn, aid, q["item_id"], choice)
            if res["done"]:
                self.assertEqual(res["result"]["total"], 15)
                break
            q = res["next"]
        # 2) 语法：4 对 1 错
        st = service.start_task(conn, tasks["placement_grammar"])
        payload = repo.jl(conn.execute("SELECT payload FROM tasks WHERE id=?", (tasks["placement_grammar"],)).fetchone()["payload"], {})
        answers = [{"index": i, "choice": (it["answer"] if i < 4 else (it["answer"] + 1) % 4)}
                   for i, it in enumerate(payload["items"])]
        res = service.complete_attempt(conn, st["attempt_id"], {"duration_sec": 90, "answers": answers})
        self.assertEqual(res["total"], 5)
        # 3) 朗读：用标准文本当识别结果
        st = service.start_task(conn, tasks["placement_speech"])
        text = st["payload"]["sentences"][0]["text"]
        res = service.complete_attempt(conn, st["attempt_id"], {
            "duration_sec": 8, "answers": [{"index": 0, "transcript": text, "duration_ms": 6000}]})
        self.assertGreaterEqual(res["score"], 80)
        # 4) 开放问答
        st = service.start_task(conn, tasks["placement_open"])
        essay = ("Last year I visited Hangzhou because my friend invited me. Although it was crowded, "
                 "the lake was beautiful and the food was cheap. For example, we tried local dishes near the lake. "
                 "I would like to go back next year and stay longer.")
        res = service.complete_attempt(conn, st["attempt_id"], {"duration_sec": 60, "answers": [{"index": 0, "text": essay}]})
        self.assertGreaterEqual(res["score"], 40)
        return essay

    def test_full_journey(self):
        conn = self.conn
        essay = self._run_placement()
        prof = engine.get_profile(conn, U)
        self.assertIsNotNone(prof)
        self.assertIn(prof["cefr"], placement.CEFR_ORDER)
        self.assertEqual(len(prof["weak_points"]), 3)
        self.assertEqual(service.bootstrap(conn)["need"], "today")
        plan = engine.get_active_weekly(conn, U)
        self.assertEqual(plan["week_index"], 1)

        tv = service.today_view(conn)
        self.assertEqual(tv["state"], "ok")
        self.assertTrue(all(t["status"] == "pending" for t in tv["tasks"]))
        self.assertEqual(sum(t["est_minutes"] for t in tv["tasks"] if not t["adhoc"]), 20)

        by_type = {t["task_type"]: t["id"] for t in tv["tasks"]}
        # 听力：全对
        st = service.start_task(conn, by_type["listening"])
        self.assertNotIn("answer", st["payload"]["quiz"][0])          # 答案不下发
        real = repo.jl(conn.execute("SELECT payload FROM tasks WHERE id=?", (by_type["listening"],)).fetchone()["payload"], {})
        answers = [{"index": i, "choice": q["answer"]} for i, q in enumerate(real["quiz"])]
        res = service.complete_attempt(conn, st["attempt_id"], {"duration_sec": 300, "answers": answers})
        self.assertTrue(res["passed"])
        self.assertEqual(res["score"], 100)
        new_words = len(real["new_words"])
        n_rev = conn.execute("SELECT COUNT(*) c FROM review_items WHERE user_id=?", (U,)).fetchone()["c"]
        self.assertEqual(n_rev, new_words)
        # 幂等重放
        again = service.complete_attempt(conn, st["attempt_id"], {"duration_sec": 1, "answers": []})
        self.assertEqual(again["score"], 100)
        self.assertEqual(conn.execute("SELECT COUNT(*) c FROM review_items WHERE user_id=?", (U,)).fetchone()["c"], n_rev)

        # 跟读：全部达标
        if "shadowing" in by_type:
            st = service.start_task(conn, by_type["shadowing"])
            sents = st["payload"]["sentences"]
            answers = [{"index": i, "transcript": s["text"], "duration_ms": 5000} for i, s in enumerate(sents)]
            res = service.complete_attempt(conn, st["attempt_id"], {"duration_sec": 120, "answers": answers})
            self.assertTrue(res["passed"], res)
            self.assertTrue(any(it["subscores"].get("source") == "asr" for it in res["items"]))
        # 如果当天有 quiz：故意错 1 题
        if "quiz" in by_type:
            st = service.start_task(conn, by_type["quiz"])
            real = repo.jl(conn.execute("SELECT payload FROM tasks WHERE id=?", (by_type["quiz"],)).fetchone()["payload"], {})
            answers = [{"index": i, "choice": (it["answer"] if i > 0 else (it["answer"] + 1) % 4)}
                       for i, it in enumerate(real["items"])]
            res = service.complete_attempt(conn, st["attempt_id"], {"duration_sec": 180, "answers": answers})
            self.assertEqual(res["total"], len(real["items"]))
            self.assertGreaterEqual(conn.execute("SELECT COUNT(*) c FROM mistakes WHERE user_id=? AND resolved_at IS NULL", (U,)).fetchone()["c"], 1)

        tv2 = service.today_view(conn)
        self.assertTrue(all(t["status"] in ("done", "skipped") for t in tv2["tasks"] if not t["adhoc"]))
        self.assertEqual(tv2["streak"], 1)

        # 次日：新词到期 → 自动出现 word_review
        tomorrow = repo.today() + dt.timedelta(days=1)
        daily2, state = engine.ensure_daily(conn, U, now=tomorrow)
        self.assertEqual(state, "ok")
        self.assertIn("word_review", [t["task_type"] for t in daily2["tasks"]])
        wr = next(t for t in daily2["tasks"] if t["task_type"] == "word_review")
        self.assertEqual(sum(t["est_minutes"] for t in daily2["tasks"]), 20)
        t2 = tomorrow.isoformat()
        st = service.start_task(conn, wr["id"], today=t2)
        cards = st["payload"]["cards"]
        answers = [{"index": i, "rating": (4 if i % 2 == 0 else 1), "elapsed_ms": 2500} for i in range(len(cards))]
        res = service.complete_attempt(conn, st["attempt_id"], {"duration_sec": 200, "answers": answers}, today=t2)
        self.assertEqual(res["total"], len(cards))
        rated = conn.execute("SELECT reps, state, due_at FROM review_items WHERE user_id=? AND content_item_id=?",
                             (U, cards[1]["content_item_id"])).fetchone()
        self.assertEqual(rated["reps"], 1)
        self.assertIsNotNone(rated["state"])
        # 自评 1 的卡片被记为错题
        wrong_cnt = conn.execute("SELECT COUNT(*) c FROM mistakes WHERE user_id=? AND resolved_at IS NULL", (U,)).fetchone()["c"]
        self.assertGreaterEqual(wrong_cnt, len(cards) // 2)

    def test_review_and_me(self):
        conn = self.conn
        self._run_placement()
        service.today_view(conn)
        rv = service.review_view(conn)
        self.assertIn("due_words", rv)
        self.assertIn("mistakes", rv)
        me = service.me_view(conn)
        self.assertEqual(me["user"]["nickname"], "测试同学")
        self.assertEqual(me["goal"]["daily_minutes"], 20)
        out = service.update_me(conn, {"daily_minutes": 30, "accent": "uk", "nickname": "新名字"})
        self.assertEqual(out["goal"]["daily_minutes"], 30)
        self.assertEqual(out["goal"]["accent"], "uk")
        with self.assertRaises(service.ApiError):
            service.update_me(conn, {"daily_minutes": 5})
        wk = service.weekly_view(conn)
        self.assertIn("completion_rate", wk)
        self.assertIn("advice", wk)


if __name__ == "__main__":
    unittest.main()
