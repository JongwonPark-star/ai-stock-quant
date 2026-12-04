from datetime import datetime
import sqlite3
from ai_analyst import analyze_news_fact
import db
from kis import KIS, get_virtual_market
import pandas as pd
import streamlit as st
from support_ui import (
    PRIVACY_TERMS,
    render_byok_guide,
    render_membership_and_support,
    show_manual_popup,
)
from trade_ui import render_history_tab, render_portfolio_tab

st.set_page_config(page_title="AI 단기 퀀트 프로", page_icon="📈")
db.init_db(588000)
MASTER_CODE = "202611"

if "auth_ok" not in st.session_state:
    st.session_state.auth_ok = False
    st.session_state.manual_seen = False

if not st.session_state.auth_ok:
    st.title("🔒 AI 단기 퀀트 시스템")
    st.error("⚠️ **[투자 유의사항 및 책임 고지]** 본 어플리케이션은 투자 보조 정보를 제공하며 원금 손실 가능성이 있습니다. 최종 투자 판단 책임은 본인에게 있습니다.")
    t_l, t_r = st.tabs(["ID / Password 로그인", "최초 관리자 · 회원 가입 (BYOK 암호화)"])
    with t_l:
        lid = st.text_input("아이디 (ID)", key="g_id")
        lpw = st.text_input("비밀번호 (Password)", type="password", key="g_pw")
        if st.button("🚀 로그인 (암호화 키 자동 복호화 및 랜덤 재암호화)", use_container_width=True):
            cfg = db.load_and_rotate_user(lid, lpw)
            if not cfg:
                st.error("아이디 또는 비밀번호가 일치하지 않습니다.")
            else:
                uname, m_flag, sk, ss, dk, gk, plan, c_at, rot_preview = cfg
                stage, left = db.get_stage_info(plan, c_at)
                tk, tk_err = KIS(sk, ss, bool(m_flag)).token()
                st.session_state.update({
                    "auth_ok": True, "uid": lid, "upw": lpw, "uname": uname,
                    "k": sk, "s": ss, "m": bool(m_flag), "dk": dk or "",
                    "gk": gk or "", "tk": tk, "tk_err": tk_err,
                    "real_stage": stage, "days_left": left, "rot_preview": rot_preview,
                })
                st.rerun()
    with t_r:
        render_byok_guide()
        m_in = st.text_input("관리자 인증코드 (최초 관리자 등록 시 202611 입력)", type="password")
        uname_in = st.text_input("성명 (고객 응대 및 환불 정산용)")
        phone_in = st.text_input("휴대전화번호 (긴급 알림 및 본인확인용)")
        email_in = st.text_input("이메일 주소")
        rid = st.text_input("사용할 아이디 (ID)", key="r_id")
        rpw = st.text_input("비밀번호 (Password)", type="password", key="r_pw")
        rm = "모의" in st.radio("한투 계좌 구분", ["실전투자용 키", "모의투자용 키"])
        rk = st.text_input("개인 한투 APP Key (필수 - 암호화 저장)", type="password")
        rs = st.text_input("개인 한투 APP Secret No. (필수 - 암호화 저장)", type="password")
        r_dk = st.text_input("개인 금감원 DART API 키 (선택 - 암호화 저장)", type="password")
        r_gk = st.text_input("개인 Google Gemini API 키 (선택 - 암호화 저장)", type="password")
        with st.expander("📜 개인정보 수집·이용, 윤리적 사명 및 투자 책임 동의서", expanded=True):
            st.text(PRIVACY_TERMS)
        agree_all = st.checkbox("✅ 원금 손실 가능성과 본인 투자 책임 고지를 확인했으며, 위 규정에 모두 동의합니다. (필수)")
        if st.button("💾 동의 후 암호화 저장 및 가입 완료", use_container_width=True):
            if not agree_all:
                st.error("필수 동의 항목에 체크해 주세요.")
            elif not (uname_in and phone_in and rid and rpw and rk and rs):
                st.error("필수 회원 정보와 개인 한투 API 키를 입력해 주세요.")
            else:
                u_plan = "ADMIN" if m_in == MASTER_CODE else "TRIAL"
                db.save_user(rid, rpw, uname_in, phone_in, email_in, 1, rm, rk, rs, r_dk, r_gk, u_plan)
                st.success("✅ 암호화 저장 완료! 왼쪽 탭에서 ID와 Password만으로 로그인하세요.")
    st.stop()
if not st.session_state.get("manual_seen", False):
    show_manual_popup()

init_c, cash = db.get_cash()
real_stage = st.session_state.get("real_stage", "ADMIN")
is_admin = real_stage == "ADMIN"

with st.sidebar:
    st.header(f"👤 {st.session_state.get('uname', '회원')}님")
    st.caption(f"🔐 동적 암호문 갱신: `{st.session_state.get('rot_preview', '')}`")
    if st.session_state.get("tk"):
        st.success("🟢 한투 API 실시간 연결됨")
    else:
        st.warning(f"🔴 한투 미연결: {st.session_state.get('tk_err', '토큰 확인 필요')}")
        if st.button("🔄 한투 토큰 즉시 재발급", use_container_width=True):
            tk, tk_err = KIS(st.session_state.k, st.session_state.s, st.session_state.m).token()
            st.session_state.tk, st.session_state.tk_err = tk, tk_err
            st.rerun()
    if st.button("📘 사용 매뉴얼 & API 발급 가이드", use_container_width=True):
        show_manual_popup()
    sim_mode = st.selectbox("🔍 유료화 전환 미리보기", ["관리자 단독 모드", "2주 무료 체험 중", "2주 종료 → 유료 안내"]) if is_admin else "실제 등급"
    dk_in = st.text_input("내 DART API 키 (BYOK)", value=st.session_state.get("dk", ""), type="password")
    gk_in = st.text_input("내 Gemini AI 키 (BYOK)", value=st.session_state.get("gk", ""), type="password")
    if st.button("💾 내 개인 API 키 암호화 갱신", use_container_width=True):
        db.update_user_byok(st.session_state.uid, st.session_state.upw, dk_in, gk_in)
        st.session_state.dk, st.session_state.gk = dk_in.strip(), gk_in.strip()
        st.success("✅ 개인 API 키 암호화 저장 완료!")
    st.divider()
    seed = st.number_input("초기 예치금(원)", 100000, 100000000, init_c, 10000)
    if st.button("예치금 리셋", use_container_width=True):
        db.reset_db(seed)
        st.rerun()
    if st.button("🚪 로그아웃", use_container_width=True):
        st.session_state.clear()
        st.rerun()

stage = "TRIAL" if "2주 무료" in sim_mode else ("EXPIRED" if "2주 종료" in sim_mode else real_stage)
st.title("📈 AI 방어형 단기 퀀트 시스템")
if stage == "TRIAL":
    st.info(f"🎁 **[2주 무료 체험 중 | 잔여 {st.session_state.days_left}일]** 기간 종료 후 자동 결제되지 않으며 유료 전환 여부를 다시 여쭤볼 예정이니 걱정하지 마세요!")
elif stage == "EXPIRED":
    st.error("🔒 **2주 무료 모의투자가 종료되어 폐쇄되었습니다.** 아래 `[💎 멤버십·고객센터]` 탭에서 기간별 요금을 확인하실 수 있습니다.")

con = sqlite3.connect(db.DB)
df_p = pd.read_sql_query("SELECT * FROM port", con)
df_h = pd.read_sql_query("SELECT * FROM hist ORDER BY id DESC", con)
df_f = pd.read_sql_query("SELECT * FROM news_fact ORDER BY id DESC", con)
con.close()

if not df_p.empty:
    for _, p in df_p.iterrows():
        if p["cur"] >= p["tp"] or p["cur"] <= p["sl"]:
            st.toast(f"🚨 [긴급 매도 타이밍 경고] {p['name']} 목표가/손절가 도달!", icon="🚨")
            st.warning(f"🚨 **[긴급 매도 알림]** `{p['name']}` 현재가({p['cur']:,}원)가 자동 대응 구간에 진입했습니다!")

tot = cash + (int((df_p["qty"] * df_p["cur"]).sum()) if not df_p.empty else 0)
c1, c2 = st.columns(2)
c1.metric("총 평가자산", f"{tot:,}원", f"{tot-init_c:+,}원")
c2.metric("누적 수익률", f"{((tot-init_c)/init_c)*100:+.2f}%", f"잔액: {cash:,}원")

today_buys, today_loss = db.get_today_stats()
loss_limit, market_safe = -int(init_c * 0.035), st.session_state.get("kosdaq_rate", 0.5) > -1.2

t1, t2, t3, t4, t5 = st.tabs(["🎯 AI추천·스캔", "📰 DART·AI팩트", "💼 보유/자동매도", "📊 손익일지", "💎 멤버십·고객센터"])
with t1:
    b_real, b_virt = st.columns(2)
    with b_real:
        if st.button("🔍 실시간 AI 추천주 스캔", use_container_width=True):
            if not st.session_state.get("tk"):
                st.error(f"한투 토큰 미연결 사유: {st.session_state.get('tk_err', '사이드바에서 토큰 재발급 버튼을 눌러주세요.')}")
            else:
                api = KIS(st.session_state.k, st.session_state.s, st.session_state.m)
                st.session_state.kosdaq_rate = api.market_index(st.session_state.tk, "1001")
                watch = [("042700", "한미반도체"), ("298040", "효성중공업"), ("035720", "카카오"), ("012450", "한화에어로스페이스")]
                st.session_state.scan = [d for c, n in watch if (d := api.analyze_stock(st.session_state.tk, c, n))]
                st.toast("⚡ [긴급 매수 타이밍 스캔 완료]", icon="⚡")
                st.rerun()
    with b_virt:
        if st.button("🧪 가상 시세·설거지 판별 테스트", use_container_width=True):
            st.session_state.kosdaq_rate = 0.65
            st.session_state.scan = get_virtual_market()
            st.toast("⚡ [매수 타이밍 포착] 정상 눌림목 종목 감지!", icon="⚡")
            st.rerun()

    for x in st.session_state.get("scan", []):
        with st.container(border=True):
            is_locked = stage == "EXPIRED"
            disp_name = f"{x['n']}** (유료전환 시 공개)" if is_locked else x["n"]
            st.write(f"**{disp_name} ({x['c']})** | {'🟢 통과' if x['ok'] else '🔴 차단'} ({x['reason']}) | 현재가 **{x['p']:,}원** ({x['r']:+.2f}%)")
            can_buy = (not is_locked) and x["ok"] and market_safe and (today_buys < 2) and (today_loss > loss_limit)
            qty = int((cash * 0.45) // (x["p"] * 1.00015))
            if st.button("🔒 모의투자 폐쇄 (유료 전환 필요)" if is_locked else f"⚡ {disp_name} 주문 실행 ({qty}주)", key=f"b_{x['c']}", disabled=not can_buy, use_container_width=True):
                if qty > 0 and x["c"] not in df_p["code"].values:
                    con = sqlite3.connect(db.DB)
                    con.execute("UPDATE account SET cash=? WHERE id=1", (cash - int(qty * x["p"] * 1.00015),))
                    con.execute("INSERT INTO port VALUES (?,?,?,?,?,?,?)", (x["c"], x["n"], qty, x["p"], x["p"], int(x["p"] * 1.05), int(x["p"] * 0.975)))
                    con.execute("INSERT INTO hist (time,act,name,price,qty,prof,rate) VALUES (?,?,?,?,?,?,?)", (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "신규매수", x["n"], x["p"], qty, 0, 0.0))
                    con.commit()
                    con.close()
                    st.rerun()

with t2:
    scan_list = st.session_state.get("scan", [])
    if scan_list:
        target = next(s for s in scan_list if s["n"] == st.selectbox("분석할 종목 선택", [s["n"] for s in scan_list]))
        if st.button("🤖 DART 공시 대조 + AI 정밀 분석 실행", use_container_width=True):
            hd, gr, pr, sm, _ = analyze_news_fact(target["n"], target["c"], st.session_state.get("dk", ""), st.session_state.get("gk", ""))
            db.save_fact(target["c"], target["n"], hd, gr, pr, sm)
            st.rerun()
    if not df_f.empty:
        st.dataframe(df_f.rename(columns={"date": "분석일시", "name": "종목명", "headline": "DART공시 및 핵심뉴스", "grade": "AI팩트등급", "past_avg_rate": "과거유사상승률(%)", "summary": "AI브리핑 요약"}), use_container_width=True, hide_index=True)

with t3:
    if stage == "EXPIRED":
        st.warning("🔒 2주 무료 체험 종료로 모의투자가 폐쇄되었습니다. `[💎 멤버십·고객센터]` 탭에서 유료 전환 후 실전 투자를 시작하세요.")
    else:
        render_portfolio_tab(df_p, cash)

with t4:
    render_history_tab(df_h)

with t5:
    render_membership_and_support(st.session_state.get("uid", "admin"), st.session_state.get("uname", "관리자"), is_admin)
