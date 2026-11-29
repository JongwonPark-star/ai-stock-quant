from datetime import datetime
import sqlite3

DB = "paper_trading.db"


def init_db(seed=588000):
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute(
        "CREATE TABLE IF NOT EXISTS account (id INT PRIMARY KEY, init_cash INT, cash INT)"
    )
    cur.execute(
        "CREATE TABLE IF NOT EXISTS port (code TEXT PRIMARY KEY, name TEXT, qty INT, avg INT, cur INT, tp INT, sl INT)"
    )
    cur.execute(
        "CREATE TABLE IF NOT EXISTS hist (id INTEGER PRIMARY KEY AUTOINCREMENT, time TEXT, act TEXT, name TEXT, price INT, qty INT, prof INT, rate REAL)"
    )
    cur.execute(
        "CREATE TABLE IF NOT EXISTS user_cfg (uid TEXT PRIMARY KEY, pw TEXT, uname TEXT, phone TEXT, email TEXT, agreed INT, mock INT, appkey TEXT, secret TEXT, dart_key TEXT, gemini_key TEXT, plan TEXT DEFAULT 'ADMIN', sub_months INT DEFAULT 0, sub_paid INT DEFAULT 0, created_at TEXT)"
    )
    cur.execute(
        "CREATE TABLE IF NOT EXISTS news_fact (id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, code TEXT, name TEXT, headline TEXT, grade TEXT, past_avg_rate REAL, summary TEXT)"
    )
    cur.execute(
        "CREATE TABLE IF NOT EXISTS qna_board (id INTEGER PRIMARY KEY AUTOINCREMENT, uid TEXT, uname TEXT, category TEXT, title TEXT, content TEXT, reply TEXT, created_at TEXT)"
    )
    cur.execute(
        "INSERT OR IGNORE INTO account VALUES (1, ?, ?)", (seed, seed)
    )
    con.commit()
    con.close()


def save_user(
    uid, pw, uname, phone, email, agreed, mock, key, sec, dart_k="", gem_k="", plan="ADMIN"
):
    con = sqlite3.connect(DB)
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    con.execute(
        "INSERT OR REPLACE INTO user_cfg (uid, pw, uname, phone, email, agreed, mock, appkey, secret, dart_key, gemini_key, plan, sub_months, sub_paid, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,0,0,?)",
        (
            uid.strip(),
            pw.strip(),
            uname.strip(),
            phone.strip(),
            email.strip(),
            int(agreed),
            int(mock),
            key.strip(),
            sec.strip(),
            dart_k.strip(),
            gem_k.strip(),
            plan,
            now_str,
        ),
    )
    con.commit()
    con.close()


def update_user_byok(uid, dart_k, gem_k):
    con = sqlite3.connect(DB)
    con.execute(
        "UPDATE user_cfg SET dart_key=?, gemini_key=? WHERE uid=?",
        (dart_k.strip(), gem_k.strip(), uid.strip()),
    )
    con.commit()
    con.close()


def load_user(uid, pw):
    con = sqlite3.connect(DB)
    res = con.execute(
        "SELECT uname, mock, appkey, secret, dart_key, gemini_key, plan, sub_months, sub_paid, created_at FROM user_cfg WHERE uid=? AND pw=?",
        (uid.strip(), pw.strip()),
    ).fetchone()
    con.close()
    return res


def get_stage_info(plan, created_at):
    if plan in ("ADMIN", "PRO"):
        return plan, 999
    try:
        start_dt = datetime.strptime(created_at, "%Y-%m-%d %H:%M:%S")
        used = (datetime.now() - start_dt).days
        left = max(0, 14 - used)
        return ("TRIAL" if left > 0 else "EXPIRED"), left
    except Exception:
        return "TRIAL", 14


def add_qna(uid, uname, cat, title, content):
    con = sqlite3.connect(DB)
    con.execute(
        "INSERT INTO qna_board (uid, uname, category, title, content, reply, created_at) VALUES (?,?,?,?,?,'답변 대기 중',?)",
        (
            uid,
            uname,
            cat,
            title.strip(),
            content.strip(),
            datetime.now().strftime("%Y-%m-%d %H:%M"),
        ),
    )
    con.commit()
    con.close()


def get_qna_list(uid, is_admin=False):
    con = sqlite3.connect(DB)
    if is_admin:
        rows = con.execute(
            "SELECT id, uid, uname, category, title, content, reply, created_at FROM qna_board ORDER BY id DESC"
        ).fetchall()
    else:
        rows = con.execute(
            "SELECT id, uid, uname, category, title, content, reply, created_at FROM qna_board WHERE uid=? ORDER BY id DESC",
            (uid,),
        ).fetchall()
    con.close()
    return rows


def reply_qna(qid, reply_txt):
    con = sqlite3.connect(DB)
    con.execute(
        "UPDATE qna_board SET reply=? WHERE id=?", (reply_txt.strip(), qid)
    )
    con.commit()
    con.close()


def get_cash():
    con = sqlite3.connect(DB)
    res = con.execute("SELECT init_cash, cash FROM account WHERE id=1").fetchone()
    con.close()
    return res if res else (588000, 588000)


def get_today_stats():
    today = datetime.now().strftime("%Y-%m-%d")
    con = sqlite3.connect(DB)
    b_cnt = con.execute(
        "SELECT COUNT(*) FROM hist WHERE time LIKE ? AND act='신규매수'",
        (f"{today}%",),
    ).fetchone()
    l_sum = con.execute(
        "SELECT COALESCE(SUM(prof), 0) FROM hist WHERE time LIKE ? AND prof < 0",
        (f"{today}%",),
    ).fetchone()
    con.close()
    (buys,) = b_cnt
    (loss,) = l_sum
    return buys, loss


def save_fact(code, name, headline, grade, past_rate, summary):
    con = sqlite3.connect(DB)
    con.execute(
        "INSERT INTO news_fact (date,code,name,headline,grade,past_avg_rate,summary) VALUES (?,?,?,?,?,?,?)",
        (
            datetime.now().strftime("%Y-%m-%d %H:%M"),
            code,
            name,
            headline,
            grade,
            past_rate,
            summary,
        ),
    )
    con.commit()
    con.close()


def reset_db(seed):
    con = sqlite3.connect(DB)
    con.execute("UPDATE account SET init_cash=?, cash=? WHERE id=1", (seed, seed))
    con.execute("DELETE FROM port")
    con.execute("DELETE FROM hist")
    con.commit()
    con.close()
