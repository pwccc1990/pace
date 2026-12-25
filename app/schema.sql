-- Pace 配速英语 · 本地版数据库结构（SQLite）
-- 对应《自适应英语学习 App 开发架构与详细设计》第四章的 13 张核心表。
-- 与文档的差异：类型改为 SQLite 亲和类型，jsonb -> TEXT(JSON)，uuid -> TEXT。
-- 单机本地版只有一个用户，user_id 固定为 'local'，因此不做 RLS。

PRAGMA foreign_keys = ON;

-- 1. 账号资料
CREATE TABLE IF NOT EXISTS profiles (
  user_id      TEXT PRIMARY KEY,
  nickname     TEXT NOT NULL DEFAULT '',
  timezone     TEXT NOT NULL DEFAULT 'Asia/Shanghai',
  onboarded_at TEXT,
  created_at   TEXT NOT NULL
);

-- 2. 学习目标（同一用户只允许一条 active）
CREATE TABLE IF NOT EXISTS user_goals (
  id           TEXT PRIMARY KEY,
  user_id      TEXT NOT NULL,
  target_type  TEXT NOT NULL CHECK (target_type IN ('general','speaking','exam','work','travel')),
  exam_name    TEXT,
  deadline     TEXT,
  daily_minutes INTEGER NOT NULL CHECK (daily_minutes BETWEEN 10 AND 120),
  accent       TEXT NOT NULL DEFAULT 'us' CHECK (accent IN ('us','uk')),
  status       TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','archived')),
  created_at   TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_goal_active ON user_goals(user_id) WHERE status = 'active';

-- 3. 内容库（词 / 句 / 对话 / 题）
CREATE TABLE IF NOT EXISTS content_items (
  id          TEXT PRIMARY KEY,
  type        TEXT NOT NULL CHECK (type IN ('word','sentence','dialogue','quiz')),
  title       TEXT,
  cefr        TEXT NOT NULL CHECK (cefr IN ('A1','A2','B1','B2','C1','C2')),
  topic       TEXT,
  tags        TEXT NOT NULL DEFAULT '[]',
  body        TEXT NOT NULL,          -- JSON：题目正文（词义/句子/对话/题干）
  answer      TEXT,                   -- JSON：答案与解析，不下发客户端
  audio       TEXT,                   -- JSON：音频地址（本地版为空，前端用 TTS）
  source      TEXT NOT NULL DEFAULT 'pace_seed',
  license     TEXT NOT NULL DEFAULT 'CC BY 4.0',
  attribution TEXT,
  is_active   INTEGER NOT NULL DEFAULT 1,
  created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_content_type_cefr ON content_items(type, cefr);

-- 4. 复习状态（FSRS 字段直接落在这一行）
CREATE TABLE IF NOT EXISTS review_items (
  user_id          TEXT NOT NULL,
  content_item_id  TEXT NOT NULL,
  state            TEXT NOT NULL DEFAULT 'new' CHECK (state IN ('new','learning','review','relearning')),
  due_at           TEXT NOT NULL,
  stability        REAL NOT NULL DEFAULT 0,
  difficulty       REAL NOT NULL DEFAULT 0,
  reps             INTEGER NOT NULL DEFAULT 0,
  lapses           INTEGER NOT NULL DEFAULT 0,
  last_rating      INTEGER,
  last_reviewed_at TEXT,
  PRIMARY KEY (user_id, content_item_id)
);
CREATE INDEX IF NOT EXISTS idx_review_due ON review_items(user_id, due_at);

-- 5. 复习日志
CREATE TABLE IF NOT EXISTS review_logs (
  id              TEXT PRIMARY KEY,
  user_id         TEXT NOT NULL,
  content_item_id TEXT NOT NULL,
  rating          INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 4),
  elapsed_ms      INTEGER,
  stability_after REAL,
  difficulty_after REAL,
  reviewed_at     TEXT NOT NULL
);

-- 6. 学习者画像
CREATE TABLE IF NOT EXISTS learner_profiles (
  user_id      TEXT PRIMARY KEY,
  cefr         TEXT,
  theta        REAL,
  skills       TEXT NOT NULL DEFAULT '{}',
  weak_points  TEXT NOT NULL DEFAULT '[]',
  note         TEXT,
  diagnosed_at TEXT,
  updated_at   TEXT
);

-- 7. 技能掌握度（统一 skill_key = 域.点）
CREATE TABLE IF NOT EXISTS skill_states (
  user_id           TEXT NOT NULL,
  skill_key         TEXT NOT NULL,
  mastery           REAL NOT NULL DEFAULT 0.3,
  evidence_count    INTEGER NOT NULL DEFAULT 0,
  streak_correct    INTEGER NOT NULL DEFAULT 0,
  last_practiced_at TEXT,
  updated_at        TEXT,
  PRIMARY KEY (user_id, skill_key)
);

-- 8. 错题本
CREATE TABLE IF NOT EXISTS mistakes (
  id              TEXT PRIMARY KEY,
  user_id         TEXT NOT NULL,
  attempt_item_id TEXT NOT NULL,
  content_item_id TEXT,
  skill_key       TEXT,
  wrong_text      TEXT,
  correction      TEXT,
  resolved_at     TEXT,
  created_at      TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_mistake_attempt_item ON mistakes(attempt_item_id);
CREATE INDEX IF NOT EXISTS idx_mistake_open ON mistakes(user_id, resolved_at, skill_key);

-- 9. 计划（诊断计划 / 周计划）
CREATE TABLE IF NOT EXISTS plans (
  id         TEXT PRIMARY KEY,
  user_id    TEXT NOT NULL,
  goal_id    TEXT,
  kind       TEXT NOT NULL CHECK (kind IN ('diagnostic','weekly')),
  week_index INTEGER,
  start_date TEXT,
  end_date   TEXT,
  status     TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','done','archived')),
  focus_tags TEXT NOT NULL DEFAULT '[]',
  baseline   TEXT NOT NULL DEFAULT '{}',   -- 周计划开始时的画像快照，用于周复盘对比
  created_at TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_plan_active ON plans(user_id) WHERE status = 'active';

-- 10. 每日计划（同一计划同一天唯一）
CREATE TABLE IF NOT EXISTS daily_plans (
  id            TEXT PRIMARY KEY,
  user_id       TEXT NOT NULL,
  plan_id       TEXT NOT NULL,
  date          TEXT NOT NULL,
  focus_tags    TEXT NOT NULL DEFAULT '[]',
  total_minutes INTEGER NOT NULL,
  summary       TEXT,
  status        TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','partial','done','expired')),
  created_at    TEXT NOT NULL,
  UNIQUE (plan_id, date)
);
CREATE INDEX IF NOT EXISTS idx_daily_user_date ON daily_plans(user_id, date);

-- 11. 任务（payload 冻结生成内容，含标准答案，服务端按类型裁剪后再下发）
CREATE TABLE IF NOT EXISTS tasks (
  id             TEXT PRIMARY KEY,
  daily_plan_id  TEXT NOT NULL,
  seq            INTEGER NOT NULL,
  task_type      TEXT NOT NULL,
  title          TEXT NOT NULL,
  reason         TEXT NOT NULL DEFAULT '',
  est_minutes    INTEGER NOT NULL,
  payload        TEXT NOT NULL DEFAULT '{}',
  status         TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','in_progress','done','skipped')),
  completed_at   TEXT,
  adhoc          INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_task_plan ON tasks(daily_plan_id, seq);

-- 12. 一次作答会话
CREATE TABLE IF NOT EXISTS task_attempts (
  id           TEXT PRIMARY KEY,
  task_id      TEXT NOT NULL,
  user_id      TEXT NOT NULL,
  status       TEXT NOT NULL DEFAULT 'in_progress' CHECK (status IN ('in_progress','completed','abandoned')),
  score        REAL,
  duration_sec INTEGER,
  state        TEXT NOT NULL DEFAULT '{}',
  started_at   TEXT NOT NULL,
  finished_at  TEXT
);
CREATE INDEX IF NOT EXISTS idx_attempt_task ON task_attempts(task_id, status);

-- 13. 逐题记录（快照 + 作答 + 分项）
CREATE TABLE IF NOT EXISTS attempt_items (
  id              TEXT PRIMARY KEY,
  attempt_id      TEXT NOT NULL,
  user_id         TEXT NOT NULL,
  seq             INTEGER NOT NULL,
  content_item_id TEXT,
  skill_key       TEXT,
  item_snapshot   TEXT NOT NULL DEFAULT '{}',
  user_answer     TEXT,
  is_correct      INTEGER,
  score           REAL,
  subscores       TEXT,
  audio_path      TEXT,
  duration_ms     INTEGER,
  created_at      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_attempt_item ON attempt_items(attempt_id, seq);

-- 事件表（替代埋点，用于排障与降级统计）
CREATE TABLE IF NOT EXISTS events (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id    TEXT,
  name       TEXT NOT NULL,
  props      TEXT,
  created_at TEXT NOT NULL
);
