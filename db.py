from datetime import datetime
import sqlite3

DB = "quant_auto.db"

def init_db(seed=10000000):
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS account (id INT PRIMARY KEY, init_cash INT, cash INT)")
    cur.execute("CREATE TABLE IF NOT EXISTS port (code TEXT PRIMARY KEY, name TEXT, qty INT, avg INT, cur INT, tp INT, sl INT)")
    cur.execute("CREATE TABLE IF NOT EXISTS hist (id INTEGER PRIMARY KEY AUTOINCREMENT, time TEXT, act TEXT, name TEXT, price INT, qty INT, prof INT, rate REAL)")
    cur.execute("CREATE TABLE IF NOT EXISTS news_fact (id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, code TEXT, name TEXT, headline TEXT, grade TEXT, past_avg_rate REAL, summary TEXT)")
    cur.execute("INSERT OR IGNORE INTO account VALUES (1, ?, ?)", (seed, seed))
    con.commit()
    con.close()

def get_cash():
    con = sqlite3.connect(DB)
    res = con.execute("SELECT init_cash, cash FROM account WHERE id=1").fetchone()
    con.close()
    return res if res else (10000000, 10000000)

def get_today_stats():
    today = datetime.now().strftime("%Y-%m-%d")
    con = sqlite3.connect(DB)
    b_cnt = con.execute("SELECT COUNT(*) FROM hist WHERE time LIKE ? AND act='신규매수'", (f"{today}%",)).fetchone()[0]
    l_sum = con.execute("SELECT COALESCE(SUM(prof), 0) FROM hist WHERE time LIKE ? AND prof < 0", (f"{today}%",)).fetchone()[0]
    con.close()
    return b_cnt, l_sum

def save_fact(code, name, headline, grade, past_rate, summary):
    con = sqlite3.connect(DB)
    con.execute(
        "INSERT INTO news_fact (date,code,name,headline,grade,past_avg_rate,summary) VALUES (?,?,?,?,?,?,?)",
        (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), code, name, headline, grade, past_rate, summary),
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
