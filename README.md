# Pace 配速英语 · 本地可运行版 v0.1

按你的节奏，一级一级往上走。根据《自适应英语学习 App 开发架构与详细设计》实现的**可在本机直接运行的 MVP**：  
零第三方依赖（Python 3 标准库 + SQLite + 原生 JS），不需要账号、服务器、API Key 就能走通  
「引导 → 摸底测评 → 画像与首周计划 → 每日练习 → 复习本 → 周复盘」完整闭环。

## 快速开始

```bash
cd /pace
./run.sh                 # 等价于 python3 -m app.server，并自动打开浏览器
# 或指定端口
PACE_PORT=9000 ./run.sh
```

- 默认地址：<http://127.0.0.1:8765> （只监听本机 127.0.0.1）
- 要求：macOS / Linux 自带 Python 3.10+；浏览器建议 Chrome / Edge / Safari
- 数据文件：`data/pace.db`（SQLite）；录音：`data/audio/*.webm`。删掉 `data/` 目录即恢复初始状态（App 内「我的 → 重置全部数据」效果相同）

## 可选：接入大模型（不配置也能用）

大模型信息统一从项目根目录的 **`config.json`** 读取（`"llm"` 段），不再用环境变量。仓库里只提交模板 **`config_example.json`**，`config.json` 已在 `.gitignore` 中忽略（本地没有 `config.json` 时直接使用内置默认值，即未配置模型）：

```bash
cp config_example.json config.json   # 首次使用：复制模板，再填入自己的密钥
```

```json
{
  "llm": {
    "enabled": true,
    "base_url": "https://api.deepseek.com/v1",
    "api_key": "",
    "model": "deepseek-chat",
    "temperature": 0.2,
    "timeout": 8,
    "max_tokens": 600
  }
}
```

- `api_key` 留空（或仍是 `sk-...` 占位）时视为未配置：排课选材走规则模板、开放问答走本地量规、朗读评分走浏览器语音识别或自评。
- 填上密钥并保存，**无需重启服务**（按文件修改时间自动重载）；`enabled: false` 可临时关闭而不删密钥。
- 启用后：计划内容填充（在候选集内选材 + 写理由）与开放问答四维量规打分；两者都有严格校验，校验不过自动回退模板。
- `base_url` 可填任意 OpenAI 兼容地址，`model` 填该服务商支持的模型名；`timeout`/`max_tokens`/`temperature` 也可按需改。
- 密钥只保存在本机 `config.json`，不要把该文件发给别人或提交到仓库；健康检查 `/api/health` 只返回模型名与配置路径，不回显密钥。
- 想用别的配置文件路径：设置 `PACE_CONFIG=/path/to/config.json`（测试就是这样与真实配置隔离的）。

其他环境变量：`PACE_PORT`（默认 8765）、`PACE_DATA_DIR`、`PACE_DB`、`PACE_CONFIG`、`PACE_QUIET=1`（关闭访问日志）。

## 目录结构

```
pace/
├── run.sh                 一键启动
├── app/
│   ├── schema.sql         13 张核心表 + 事件表（对应设计文档第四章）
│   ├── repo.py            连接、JSON、事件日志
│   ├── content.py         种子内容：80 词 / 20 道语法题 / 6 段对话 / 15 句跟读句
│   ├── fsrs.py            FSRS 结构简化版调度（1–4 评分 → 下次到期）
│   ├── placement.py       Rasch 自适应词汇、朗读评分、开放问答量规、画像聚合
│   ├── engine.py          计划引擎：规则骨架 → 模板/LLM 填充 → 校验 → 入库；周复盘
│   ├── service.py         业务：引导、摸底、任务开始/提交事务、复习本、我的
│   ├── config.py          读取 config.json（按 mtime 热重载）
│   ├── llm.py             可选大模型网关（从 config.json 取模型信息；超时、重试 1 次、5 次失败熔断 5 分钟）
│   └── server.py          标准库 HTTP 服务 + API 路由 + 静态资源
├── web/                   单页前端（index.html / styles.css / app.js）
├── tests/
│   ├── test_core.py       单元测试 + 业务层端到端测试
│   ├── e2e_http.py        启动真实服务，用 HTTP 跑完整流程的冒烟脚本
│   └── seed_demo.py       生成演示数据（自定义 PACE_DATA_DIR）
└── data/                  运行时生成（不提交、可随时删除）
```

## 已实现的功能（对照设计文档）

| 模块   | 实现要点                                                                                                                                                       |
| ---- | ---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 引导   | 目标类型（综合/口语/职场/旅行/考试）、每日时长 10–120、口音（美/英）、截止日期；同一用户仅一条 active 目标（唯一索引）                                                                                      |
| 摸底测评 | 4 段挂在 `kind='diagnostic'` 计划下：15 题 Rasch 自适应词汇（在线更新 θ，按最近难度选题，15 题后映射 CEFR）、5 题语法（5 个高频 skill_key）、1 句朗读、1 道开放问答；可中断续做，24 小时内恢复同一 attempt                  |
| 画像   | CEFR、θ、六维起点、top3 薄弱点；写入 `learner_profiles` 与 `skill_states`（`vocab.B1`、`grammar.past_tense`、`pron.linking`、`listen.gist`、`writing.coherence` 等统一 `域.点` 命名） |
| 计划引擎 | `build_skeleton` 只做整数分钟分配并保证不变量：总时长 == 预算、2–4 个任务、类型白名单、不超预算；到期词 ≥5 才出单词复习（≤35%）；口语目标必有跟读；周二/周五 5 分钟小测替换听力后半段；其余时间全部给听读                                    |
| 内容填充 | 未配置模型：规则模板按到期顺序、薄弱点、最近 3 天去重选材；配置模型：候选 ID 清单交给模型选材 + 写 ≤30 字理由，经「结构 → 任务数量与类型 → 候选集合 → 数量上限 → 理由长度」校验，失败记事件并回退模板                                           |
| 三类练习 | 单词卡（翻面 + 忘记/模糊/记得/秒答 → FSRS 1–4）；听读（对话逐句高亮朗读 + 原文默认隐藏 + 2 道理解题 + 最多 8 个新词）；跟读（示范 → 录音 ≤30 秒 → 分项反馈）                                                        |
| 提交事务 | 单事务：结束 attempt → 更新任务/日计划 → 写 `attempt_items` → 错题写 `mistakes` → 复习状态写 `review_items` + `review_logs` → 更新 `skill_states`；幂等（重复提交回放既有结果，不重复写错题、不重复推进复习）    |
| 次日重排 | 惰性生成：打开首页时把过去未完成的 `daily_plans` 标 `expired`，今天没有计划才生成；昨日未完成任务不顺延，但到期词仍在 `review_items` 中自然进入今日配额                                                           |
| 复习本  | 到期单词队列（一键加练）、错题本按技能点筛选、单词/句子/语法错题的单题重练（加练任务 `adhoc=1`，不影响周完成率）                                                                                             |
| 周复盘  | 完成率、每日柱状、练习分钟、活跃天数、技能掌握度前后对比（来自计划 `baseline` 快照）、高频错题、带依据的建议与下周 1–2 个重点；生成下一周时归档旧计划并重建 baseline                                                            |
| 我的   | 改目标/时长/口音/截止日期；数据位置说明；删除全部录音；二次确认后重置全部数据；关于与内容来源                                                                                                           |

## 三类练习的评分口径（要跟用户说清楚）

- **单词卡**：自评映射 FSRS 评分 1–4；`忘记/模糊` 记为错并进入错题本，对应复习间隔缩短。
- **听读**：2 道理解题全对才算「达标」，得分 = 正确率；完成即把本次新词加入复习队列，**次日 04:00 到期**。
- **跟读 / 朗读**：有浏览器语音识别（Chrome/Edge 的 SpeechRecognition）时，按识别文本与目标句计算 WER 得到准确度、匹配词比例得到完整度、语速偏离理想区间得到流利度，总分 = 0.5·准确 + 0.25·流利 + 0.25·完整；拿不到识别结果时退回用户自评（待提高 45 / 一般 65 / 不错 82），并在结果里标注来源。默认 60 分为及格线，**低于 60 记错题**。这是练习反馈，不代表任何标准化考试结论。
- **开放问答**：配置模型时按语法/词汇/连贯/切题各 0–5 分量规打分；否则用本地启发式（句长与从属连词、词库命中的最高等级与词汇多样性、连接词数量、与题目关键词的重合度）。结果里会写明评分来源。

## 与设计文档的差异（本地版取舍）

1. **运行形态**：文档的 Supabase / 云部署改为本机 SQLite + 单用户 `local`，因此没有 RLS；表结构、字段名、约束尽量保持一致，后续换 Postgres 只需改类型与连接层。
2. **音频**：不调用云端 TTS。示范音由服务端 `app/tts.py` 调用 macOS 自带 `say` 生成 m4a（美音优先 Samantha、英音优先 Daniel，排除 Albert/Bad News 等彩蛋语音），缓存在 `data/tts/`，前端用 `<audio>` 播放 `/api/tts?text=&accent=&rate=`；非 macOS 或合成失败时回退到浏览器 `SpeechSynthesis`，并按优先表选声、屏蔽彩蛋语音。录音保存在本机 `data/audio`（每段 ≤1.5MB，webm），不实现 30 天过期清理任务。
3. **语音评测**：文档用 Azure/讯飞，本地版用「浏览器识别 + WER」或自评替代；`subscores.source` 会标 `asr` / `self`。
4. **FSRS**：为 FSRS 结构的简化实现（稳定度增长系数手调），不是官方权重；接口与字段一致，可替换为社区 FSRS 库。
5. **计划生成**：文档 5.2 说一次写 7 天、5.4 说惰性生成；本地版按 5.4 惰性生成每天计划（更省资源，也便于次日根据真实到期重排）。
6. **听力/阅读起点分**：摸底没有独立听读题，画像里这两项是词汇与语法的加权代理估计，界面与 `note` 字段均已注明。
7. **未包含**：微信登录、订阅支付、多用户、消息推送、内容管理后台。

## 测试

```bash
cd ~/Desktop/pace
python3 -m unittest discover -s tests -v     # 12 个用例：骨架不变量、FSRS、自适应、评分、完整业务流程
python3 tests/e2e_http.py                    # 启动真实服务用 HTTP 跑完整流程（临时数据目录，不影响 data/）

# 生成一份「已完成摸底、今日待做」的演示数据（写入你指定的临时目录）
PACE_DATA_DIR=/tmp/pace_demo python3 tests/seed_demo.py
PACE_DATA_DIR=/tmp/pace_demo PACE_PORT=8800 ./run.sh
```

## 后续接入真实服务时改哪里

- 换托管后端：把 `app/service.py` 里的 SQL 迁到云端 Postgres 并加 RLS，`repo.connect()` 换成连接池即可；接口层（`app/server.py` 的路由）基本不动。
- 换语音评测：替换 `placement.score_speech` 与 `service._h_shadowing` 中的打分调用，保留返回结构 `{total, accuracy, fluency, completeness, source}`。
- 扩充内容：往 `app/content.py` 的 `WORDS / GRAMMAR / DIALOGUES / SENTENCES` 追加即可（当前 80 词可支撑约 10 天不重复）；正式上线应改用「ECDICT 选词 + LLM 造句 + 词表校验 + TTS 批处理」的流水线，并保留 `source/license/attribution` 三列。
- 接大模型：把 `config_example.json` 复制为 `config.json`，编辑 `llm` 段（填 `api_key` / `model` / `base_url`）即可，无需改代码、无需重启；`config.json` 与本地 `data/` 已被 `.gitignore` 排除，不会随 git 提交。

## 内容与许可

- 内置词、句、对话、题目均为本项目自写的示例内容（`CC BY 4.0`，`source=pace_seed`），未搬运任何词书、真题或影视字幕。
- 词条字段设计参考 ECDICT（MIT）；FSRS 思路参考 open-spaced-repetition 社区公开资料；产品名 Pace / 配速英语为暂定名，上线前需做商标（第 9/41 类）与各平台名称查重。
