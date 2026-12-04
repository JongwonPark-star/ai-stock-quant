import base64
from datetime import datetime
import hashlib
import secrets
import sqlite3

DB = "paper_trading.db"


def _xor_stream(data_bytes, secret_seed):
    out = bytearray()
    counter = 0
    while len(out) < len(data_bytes):
        block = hashlib.sha256(
            f"{secret_seed}:{counter}".encode("utf-8")
        ).digest()
        out.extend(block)
        counter += 1
    return bytes(a ^ b for a, b in zip(data_bytes, out[: len(data_bytes)]))


def encrypt_secret(plain_text, uid, pw):
    if not plain_text:
        return ""
    salt = secrets.token_hex(16)
    seed = hashlib.pbkdf2_hmac(
        "sha256",
        f"{uid}:{pw}".encode("utf-8"),
        salt.encode("utf-8"),
        10000,
    ).hex()
    cipher = _xor_stream(plain_text.encode("utf-8"), seed)
    b64_cipher = base64.urlsafe_b64encode(cipher).decode("ascii")
    return f"{salt}${b64_cipher}"


def decrypt_secret(enc_text, uid, pw):
    if not enc_text or "$" not in enc_text:
        return enc_text or ""
    try:
        salt, b64_cipher = enc_text.split("$", 1)
        seed = hashlib.pbkdf2_hmac(
            "sha256",
            f"{uid}:{pw}".encode("utf-8"),
            salt.encode("utf-8"),
            10000,
        ).hex()
        cipher = base64.urlsafe_b64decode(b64_cipher.encode("ascii"))
        return _xor_stream(cipher, seed).decode("utf-8")
    except Exception:
        return ""


def hash_pw(pw, salt=None):
    salt = salt or secrets.token_hex(8)
    h = hashlib.sha256(f"{salt}:{pw}".encode("utf-8")).hexdigest()
    return f"{salt}${h}"


def verify_pw(pw, stored_pw):
    if "$" not in stored_pw:
        return pw == stored_pw
    salt, _ = stored_pw.split("$", 1)
    return hash_pw(pw, salt) == stored_pw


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
        "CREATE TABLE IF NOT EXISTS user_cfg (uid TEXT PRIMARY KEY, pw TEXT, uname TEXT, phone TEXT, email TEXT, agreed INT, mock INT, appkey TEXT, secret TEXT, dart_key TEXT, gemini_key TEXT, plan TEXT DEFAULT 'ADMIN', created_at TEXT, last_rotated TEXT)"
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
    uid_c, pw_c = uid.strip(), pw.strip()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    con = sqlite3.connect(DB)
    con.execute(
        "INSERT OR REPLACE INTO user_cfg (uid, pw, uname, phone, email, agreed, mock, appkey, secret, dart_key, gemini_key, plan, created_at, last_rotated) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            uid_c,
            hash_pw(pw_c),
            uname.strip(),
            phone.strip(),
            email.strip(),
            int(agreed),
            int(mock),
            encrypt_secret(key.strip(), uid_c, pw_c),
            encrypt_secret(sec.strip(), uid_c, pw_c),
            encrypt_secret(dart_k.strip(), uid_c, pw_c),
            encrypt_secret(gem_k.strip(), uid_c, pw_c),
            plan,
            now_str,
            now_str,
        ),
    )
    con.commit()
    con.close()


def load_and_rotate_user(uid, pw):
    uid_c, pw_c = uid.strip(), pw.strip()
    con = sqlite3.connect(DB)
    res = con.execute(
        "SELECT pw, uname, mock, appkey, secret, dart_key, gemini_key, plan, created_at FROM user_cfg WHERE uid=?",
        (uid_c,),
    ).fetchone()
    if not res or not verify_pw(pw_c, res[0]):
        con.close()
        return None

    _, uname, mock, enc_k, enc_s, enc_dk, enc_gk, plan, c_at = res
    dec_k = decrypt_secret(enc_k, uid_c, pw_c)
    dec_s = decrypt_secret(enc_s, uid_c, pw_c)
    dec_dk = decrypt_secret(enc_dk, uid_c, pw_c)
    dec_gk = decrypt_secret(enc_gk, uid_c, pw_c)

    rot_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    new_enc_k = encrypt_secret(dec_k, uid_c, pw_c)
    new_enc_s = encrypt_secret(dec_s, uid_c, pw_c)
    new_enc_dk = encrypt_secret(dec_dk, uid_c, pw_c)
    new_enc_gk = encrypt_secret(dec_gk, uid_c, pw_c)

    con.execute(
        "UPDATE user_cfg SET appkey=?, secret=?, dart_key=?, gemini_key=?, last_rotated=? WHERE uid=?",
        (new_enc_k, new_enc_s, new_enc_dk, new_enc_gk, rot_time, uid_c),
    )
    con.commit()
    con.close()
    return (uname, mock, dec_k, dec_s, dec_dk, dec_gk, plan, c_at, new_enc_k[:24] + "...")


def update_user_byok(uid, pw, dart_k, gem_k):
    uid_c, pw_c = uid.strip(), pw.strip()
    con = sqlite3.connect(DB)
    con.execute(
        "UPDATE user_cfg SET dart_key=?, gemini_key=? WHERE uid=?",
        (encrypt_secret(dart_k.strip(), uid_c, pw_c), encrypt_secret(gem_k.strip(), uid_c, pw_c), uid_c),
    )
    con.commit()
    con.close()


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
        (uid, uname, cat, title.strip(), content.strip(), datetime.now().strftime("%Y-%m-%d %H:%M")),
    )
    con.commit()
    con.close()


def get_qna_list(uid, is_admin=False):
    con = sqlite3.connect(DB)
    if is_admin:
        rows = con.execute("SELECT id, uid, uname, category, title, content, reply, created_at FROM qna_board ORDER BY id DESC").fetchall()
    else:
        rows = con.execute("SELECT id, uid, uname, category, title, content, reply, created_at FROM qna_board WHERE uid=? ORDER BY id DESC", (uid,)).fetchall()
    con.close()
    return rows


def reply_qna(qid, reply_txt):
    con = sqlite3.connect(DB)
    con.execute("UPDATE qna_board SET reply=? WHERE id=?", (reply_txt.strip(), qid))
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
    b_cnt = con.execute("SELECT COUNT(*) FROM hist WHERE time LIKE ? AND act='신규매수'", (f"{today}%",)).fetchone()
    l_sum = con.execute("SELECT COALESCE(SUM(prof), 0) FROM hist WHERE time LIKE ? AND prof < 0", (f"{today}%",)).fetchone()
    con.close()
    (buys,), (loss,) = b_cnt, l_sum
    return buys, loss


def save_fact(code, name, headline, grade, past_rate, summary):
    con = sqlite3.connect(DB)
    con.execute(
        "INSERT INTO news_fact (date,code,name,headline,grade,past_avg_rate,summary) VALUES (?,?,?,?,?,?,?)",
        (datetime.now().strftime("%Y-%m-%d %H:%M"), code, name, headline, grade, past_rate, summary),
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
