from datetime import datetime
import io
import random
import sqlite3
import db
from kis import KIS
from openpyxl.styles import Font, PatternFill
import pandas as pd
import streamlit as st


def execute_sell(p, cash_now, reason="수동매도"):
    net = int(p["cur"] * p["qty"] * 0.99805)
    buy_c = int(p["avg"] * p["qty"] * 1.00015)
    prof = net - buy_c
    rate = round((prof / buy_c) * 100, 2)
    con = sqlite3.connect(db.DB)
    con.execute("UPDATE account SET cash=? WHERE id=1", (cash_now + net,))
    con.execute("DELETE FROM port WHERE code=?", (p["code"],))
    con.execute(
        "INSERT INTO hist (time,act,name,price,qty,prof,rate) VALUES (?,?,?,?,?,?,?)",
        (
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            reason,
            p["name"],
            p["cur"],
            p["qty"],
            prof,
            rate,
        ),
    )
    con.commit()
    con.close()


def render_portfolio_tab(df_p, cash):
    auto_on = st.toggle(
        "🤖 완전 자동 익절(+5%)·손절(-2.5%) 감시 엔진 가동", value=True
    )
    if not df_p.empty:
        c1, c2 = st.columns(2)
        with c1:
            if st.button("🔄 한투 현재가 갱신", use_container_width=True):
                if st.session_state.get("tk"):
                    api = KIS(
                        st.session_state.k,
                        st.session_state.s,
                        st.session_state.m,
                    )
                    con = sqlite3.connect(db.DB)
                    for _, r in df_p.iterrows():
                        d = api.analyze_stock(
                            st.session_state.tk, r["code"], r["name"]
                        )
                        if d:
                            con.execute(
                                "UPDATE port SET cur=? WHERE code=?",
                                (d["p"], r["code"]),
                            )
                    con.commit()
                    con.close()
                    st.rerun()
        with c2:
            if st.button("🎲 가상 주가 변동 테스트", use_container_width=True):
                con = sqlite3.connect(db.DB)
                for _, r in df_p.iterrows():
                    np = int(
                        (r["cur"] * (1 + random.uniform(-0.035, 0.06)))
                        // 100
                        * 100
                    )
                    con.execute(
                        "UPDATE port SET cur=? WHERE code=?",
                        (max(1000, np), r["code"]),
                    )
                con.commit()
                con.close()
                st.rerun()

        if auto_on:
            for _, p in df_p.iterrows():
                if p["cur"] >= p["tp"]:
                    execute_sell(p, cash, "자동익절(+5%)")
                    st.rerun()
                elif p["cur"] <= p["sl"]:
                    execute_sell(p, cash, "자동손절(-2.5%)")
                    st.rerun()

    for _, p in df_p.iterrows():
        with st.container(border=True):
            pf = int((p["cur"] - p["avg"]) * p["qty"])
            rt = ((p["cur"] - p["avg"]) / p["avg"]) * 100
            st.write(
                f"**{p['name']}** {p['qty']}주 | 평단 {p['avg']:,}원 → 현재 **{p['cur']:,}원** (**{pf:+,}원 / {rt:+.2f}%**)"
            )
            if st.button(
                f"🔔 {p['name']} 수동매도",
                key=f"s_{p['code']}",
                use_container_width=True,
            ):
                execute_sell(p, cash, "수동매도")
                st.rerun()


def color_hts(val):
    if isinstance(val, (int, float)):
        if val > 0:
            return "color: #d60000; font-weight: bold;"
        elif val < 0:
            return "color: #0051c7; font-weight: bold;"
    return ""


def render_history_tab(df_h):
    if df_h.empty:
        st.info("체결 내역 없음")
        return
    df_disp = df_h.rename(
        columns={
            "id": "거래번호",
            "time": "체결일시",
            "act": "매매구분",
            "name": "종목명",
            "price": "체결단가(원)",
            "qty": "체결수량(주)",
            "prof": "실현손익(원)",
            "rate": "수익률(%)",
        }
    )
    styled_df = df_disp.style.map(
        color_hts, subset=["실현손익(원)", "수익률(%)"]
    ).format(
        {
            "체결단가(원)": "{:,}",
            "체결수량(주)": "{:,}",
            "실현손익(원)": "{:+,}",
            "수익률(%)": "{:+.2f}%",
        }
    )
    st.dataframe(styled_df, use_container_width=True, hide_index=True)

    fname = f"매매일지_{datetime.now().strftime('%Y%m%d')}.xlsx"
    buf = io.BytesIO()
    max_r = len(df_disp) + 1
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        df_disp.to_excel(w, index=False, sheet_name="매매일지")
        ws = w.sheets["매매일지"]
        for r in range(2, max_r + 1):
            buy_sum = f'SUMIFS($E$2:$E${max_r},$D$2:$D${max_r},D{r},$C$2:$C${max_r},"신규매수")'
            buy_cost = f"ROUND({buy_sum}*F{r}*1.00015,0)"
            ws[f"G{r}"] = (
                f'=IF(C{r}="신규매수",0,ROUND(E{r}*F{r}*0.99805,0)-{buy_cost})'
            )
            ws[f"H{r}"] = f'=IF(C{r}="신규매수",0,G{r}/{buy_cost})'
            ws[f"E{r}"].number_format = "#,##0"
            ws[f"F{r}"].number_format = "#,##0"
            ws[f"G{r}"].number_format = "[Red]+#,##0;[Blue]-#,##0;0"
            ws[f"H{r}"].number_format = "[Red]+0.00%;[Blue]-0.00%;0.00%"

        sum_r = max_r + 1
        win_r = max_r + 2
        bold_font = Font(bold=True)
        gray_fill = PatternFill("solid", fgColor="F2F2F2")

        ws[f"F{sum_r}"] = "총 실현손익 합계"
        ws[f"G{sum_r}"] = f"=SUM(G2:G{max_r})"
        ws[f"G{sum_r}"].number_format = "[Red]+#,##0;[Blue]-#,##0;0"

        ws[f"F{win_r}"] = "매매 승률(%)"
        ws[f"G{win_r}"] = (
            f'=IFERROR(COUNTIF(G2:G{max_r},">0")/COUNTIF(C2:C{max_r},"<>신규매수"),0)'
        )
        ws[f"G{win_r}"].number_format = "0.00%"

        for row_idx in (sum_r, win_r):
            for col_let in ("A", "B", "C", "D", "E", "F", "G", "H"):
                ws[f"{col_let}{row_idx}"].font = bold_font
                ws[f"{col_let}{row_idx}"].fill = gray_fill

        for col in ws.columns:
            col_letter = next(iter(col)).column_letter
            max_len = 0
            for cell in col:
                val = str(cell.value or "")
                if val.startswith("="):
                    val = "+1,234,567" if col_letter == "G" else "+12.34%"
                char_w = sum(2 if ord(ch) > 127 else 1.1 for ch in val)
                if char_w > max_len:
                    max_len = char_w
            ws.column_dimensions[col_letter].width = max_len + 4

    st.download_button(
        f"📥 {fname} 다운로드",
        data=buf.getvalue(),
        file_name=fname,
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
    )
