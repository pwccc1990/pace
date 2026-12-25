"""数据访问小工具：连接、JSON、ID、时间、事件日志。"""
import datetime as dt
import json
import os
import sqlite3
import uuid

APP_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(APP_DIR)
DATA_DIR = os.environ.get("PACE_DATA_DIR", os.path.join(ROOT_DIR, "data"))
DB_PATH = os.environ.get("PACE_DB", os.path.join(DATA_DIR, "pace.db"))
AUDIO_DIR = os.path.join(DATA_DIR, "audio")
SCHEMA_PATH = os.path.join(APP_DIR, "schema.sql")

LOCAL_USER = "local"


def now_dt():
    return dt.datetime.now().replace(microsecond=0)


def now_iso():
    return now_dt().strftime("%Y-%m-%d %H:%M:%S")


def today():
    return dt.date.today()


def new_id(prefix=""):
    return prefix + uuid.uuid4().hex[:16]


def connect():
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = connect()
    with open(SCHEMA_PATH, encoding="utf-8") as f:
        conn.executescript(f.read())
    conn.commit()
    conn.close()


def jl(value, default=None):
    if value is None or value == "":
        return default
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return default


def jd(value):
    return json.dumps(value, ensure_ascii=False)


def log_event(conn, user_id, name, props=None):
    conn.execute(
        "INSERT INTO events (user_id, name, props, created_at) VALUES (?,?,?,?)",
        (user_id, name, jd(props or {}), now_iso()),
    )
