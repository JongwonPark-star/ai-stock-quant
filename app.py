from datetime import datetime
import sqlite3
from ai_analyst import analyze_news_fact
import db
from kis import KIS
import pandas as pd
import streamlit as st
from trade_ui import render_history_tab, render_portfolio_tab

# ==============================================================================
# 🔑 Streamlit Cloud [Settings -> Secrets] 금고에서 개인 API 키를 안전하게 불러옵니다.
# ==============================================================================
KIS_APP_KEY = st.secrets.get("KIS_APP_KEY", "")
KIS_APP_SECRET = st.secrets.get("KIS_APP_SECRET", "")
KIS_CANO = st.secrets.get("KIS_CANO", "")
KIS_ACNT_PRDT = st.secrets.get("KIS_ACNT_PRDT", "01")
OPENDART_API_KEY = st.secrets.get("OPENDART_API_KEY", "")
GEMINI_API_KEY = st.secrets.get("GEMINI_API_KEY", "")
# ==============================================================================

st.set_page_config(page_title="AI 방어형 자동매매 퀀트", page_icon="📈", layout="wide")
db.init_db(10000000)

kis_api = KIS(KIS_APP_KEY, KIS_APP_SECRET)
if "tk" not in st.session_state:
    tk, tk_msg = kis_api.token()
    st.session_state.tk = tk
    st.session_state.tk_msg = tk_msg

init_c, cash = db.get_cash()

with st.sidebar:
    st.header("⚙️ 자동매매 시스템 설정")
    trade_mode = st.radio(
        "운용 모드 선택",
        ["모의투자 (실시간 호가 기록 모드)", "실전투자 (한투 실계좌 자동주문)"],
    )
    real_mode = "실전투자" in trade_mode
    if real_mode:
        st.warning("🚨 실전투자 모드: 조건 충족 시 한투 실계좌 주문이 전송됩니다.")
    else:
        st.success("🟢 모의투자 모드: 실시간 호가 체결 기준으로 매매일지가 기록됩니다.")

    st.caption(f"통신 상태: {st.session_state.get('tk_msg', '준비 완료')}")
    auto_exec = st.toggle("🤖 AI 추천주 조건 충족 시 즉시 자동매수", value=True)
    st.divider()
    seed = st.number_input("초기 운용자금 설정(원)", 1000000, 500000000, init_c, 1000000)
    if st.button("🔄 운용자금 및 매매일지 초기화", use_container_width=True):
        db.reset_db(seed)
        st.rerun()

st.title("📈 AI 방어형 고승률 자동매매 시스템")
st.caption("전략: 세력 윗꼬리 설거지 차단 + 거래량 급증 돌파 양봉 + DART 악재 필터링 → 목표 +3.5% 자동익절 / -1.8% 칼손절")

con = sqlite3.connect(db.DB)
df_p = pd.read_sql_query("SELECT * FROM port", con)
df_h = pd.read_sql_query("SELECT * FROM hist ORDER BY id DESC", con)
df_f = pd.read_sql_query("SELECT * FROM news_fact ORDER BY id DESC", con)
con.close()

tot = cash + (int((df_p["qty"] * df_p["cur"]).sum()) if not df_p.empty else 0)
sells = df_h[df_h["act"] != "신규매수"]
tot_realized = int(sells["prof"].sum()) if not sells.empty else 0
win_rate = (len(sells[sells["prof"] > 0]) / len(sells) * 100) if not sells.empty else 0.0

m1, m2, m3, m4 = st.columns(4)
m1.metric("총 평가자산", f"{tot:,}원", f"{tot - init_c:+,}원")
m2.metric("누적 수익률", f"{((tot - init_c) / init_c) * 100:+.2f}%", f"주문가능잔액: {cash:,}원")
m3.metric("누적 실현손익", f"{tot_realized:+,}원")
m4.metric("확정 매매 승률", f"{win_rate:.1f}%", f"완료 매매 {len(sells)}건")

t1, t2, t3, t4 = st.tabs(["🤖 AI 자동매매 스캔", "💼 실시간 보유·자동청산", "📊 매매일지·엑셀출력", "📰 DART·Gemini 팩트검증"])

with t1:
    if st.button("🚀 실시간 호가 스캔 & AI 전략 자동매매 실행", type="primary", use_container_width=True):
        watch_list = [
            ("042700", "한미반도체"),
            ("012450", "한화에어로스페이스"),
            ("000660", "SK하이닉스"),
            ("005930", "삼성전자"),
            ("298040", "효성중공업"),
            ("035720", "카카오"),
        ]
        results = []
        bought_count = 0
        for code, name in watch_list:
            q = kis_api.get_realtime_quote(st.session_state.tk, code, name)
            if not q:
                continue
            hd, gr, pr, sm, fact_ok = analyze_news_fact(name, code, OPENDART_API_KEY, GEMINI_API_KEY)
            db.save_fact(code, name, hd, gr, pr, sm)
            q["fact_grade"] = gr
            q["ok"] = q["ok"] and fact_ok
            if not fact_ok:
                q["reason"] = f"DART 악재 공시 차단 ({gr})"
            results.append(q)

            if auto_exec and q["ok"] and bought_count < 2 and code not in df_p["code"].values:
                _, cur_cash = db.get_cash()
                alloc = cur_cash * 0.30
                qty = int(alloc // (q["p"] * 1.00015))
                if qty > 0:
                    if real_mode:
                        ok_ord, ord_msg = kis_api.place_real_order(st.session_state.tk, KIS_CANO, KIS_ACNT_PRDT, code, qty, "BUY")
                        if not ok_ord:
                            st.error(f"[{name}] 실전 주문 실패: {ord_msg}")
                            continue
                    con = sqlite3.connect(db.DB)
                    con.execute("UPDATE account SET cash=? WHERE id=1", (cur_cash - int(qty * q["p"] * 1.00015),))
                    con.execute(
                        "INSERT INTO port VALUES (?,?,?,?,?,?,?)",
                        (code, name, qty, q["p"], q["p"], int(q["p"] * 1.035), int(q["p"] * 0.982)),
                    )
                    con.execute(
                        "INSERT INTO hist (time,act,name,price,qty,prof,rate) VALUES (?,?,?,?,?,?,?)",
                        (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "신규매수", name, q["p"], qty, 0, 0.0),
                    )
                    con.commit()
                    con.close()
                    bought_count += 1

        st.session_state.scan_results = results
        st.toast(f"⚡ 실시간 호가 스캔 완료! (AI 자동매수 {bought_count}건 체결)", icon="⚡")
        st.rerun()

    for item in st.session_state.get("scan_results", []):
        with st.container(border=True):
            badge = "🟢 매수적합" if item["ok"] else "🔴 진입차단"
            st.write(
                f"**{item['n']} ({item['c']})** | {badge} — {item['reason']} | `{item.get('fact_grade', '')}` | 실시간 호가 **{item['p']:,}원** ({item['r']:+.2f}%)"
            )

with t2:
    render_portfolio_tab(df_p, cash, kis_api, st.session_state.tk, real_mode, KIS_CANO, KIS_ACNT_PRDT)

with t3:
    render_history_tab(df_h)

with t4:
    if not df_f.empty:
        st.dataframe(
            df_f.rename(columns={
                "date": "검증일시", "name": "종목명", "headline": "공시 및 핵심뉴스",
                "grade": "AI팩트등급", "past_avg_rate": "과거유사등락(%)", "summary": "AI요약",
            }),
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("상단 '실시간 호가 스캔 & AI 전략 자동매매 실행'을 누르면 공시 및 AI 팩트 검증 이력이 자동 기록됩니다.")
