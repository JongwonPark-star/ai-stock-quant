from datetime import datetime
import io
import sqlite3
import db
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
import pandas as pd
import streamlit as st

def execute_sell(p, sell_price, reason_label):
    con = sqlite3.connect(db.DB)
    _, cash = db.get_cash()
    gross = int(sell_price * p["qty"])
    fee_tax = int(gross * 0.00215)
    net_amt = gross - fee_tax
    prof = net_amt - int(p["avg"] * p["qty"])
    rate = round((prof / (p["avg"] * p["qty"])) * 100, 2)

    con.execute("UPDATE account SET cash=? WHERE id=1", (cash + net_amt,))
    con.execute("DELETE FROM port WHERE code=?", (p["code"],))
    con.execute(
        "INSERT INTO hist (time,act,name,price,qty,prof,rate) VALUES (?,?,?,?,?,?,?)",
        (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), reason_label, p["name"], sell_price, int(p["qty"]), prof, rate),
    )
    con.commit()
    con.close()

def render_portfolio_tab(df_p, cash, kis_api=None, tk=None, real_mode=False, cano="", acnt_prdt="01"):
    st.subheader("💼 실시간 보유 종목 및 자동 익절(+3.5%) · 칼손절(-1.8%) 감시")
    if df_p.empty:
        st.info("현재 보유 중인 종목이 없습니다. 상단 'AI 자동매매 스캔 및 실행'을 눌러보세요.")
        return

    for _, p in df_p.iterrows():
        q = kis_api.get_realtime_quote(tk, p["code"], p["name"]) if kis_api else None
        live_cur = q["p"] if q else int(p["cur"])
        if live_cur != int(p["cur"]):
            con = sqlite3.connect(db.DB)
            con.execute("UPDATE port SET cur=? WHERE code=?", (live_cur, p["code"]))
            con.commit()
            con.close()

        eval_amt = live_cur * p["qty"]
        buy_amt = p["avg"] * p["qty"]
        unrl_prof = eval_amt - buy_amt - int(eval_amt * 0.00215)
        unrl_rate = (unrl_prof / buy_amt) * 100

        if live_cur >= p["tp"]:
            if real_mode and kis_api:
                kis_api.place_real_order(tk, cano, acnt_prdt, p["code"], int(p["qty"]), "SELL")
            execute_sell(p, live_cur, "자동익절(+3.5%)")
            st.toast(f"🎉 [자동익절 체결] {p['name']} 목표수익 달성 매도 완료!", icon="🎉")
            st.rerun()
        elif live_cur <= p["sl"]:
            if real_mode and kis_api:
                kis_api.place_real_order(tk, cano, acnt_prdt, p["code"], int(p["qty"]), "SELL")
            execute_sell(p, live_cur, "자동손절(-1.8%)")
            st.toast(f"🛡️ [자동손절 체결] {p['name']} 손실방어 매도 완료!", icon="🛡️")
            st.rerun()

        with st.container(border=True):
            c1, c2, c3 = st.columns([2, 2, 1])
            c1.markdown(f"**{p['name']} ({p['code']})** | 보유 `{p['qty']}주`")
            c1.caption(f"매수평균: {p['avg']:,}원 → 현재호가: **{live_cur:,}원**")
            c2.metric("실시간 평가손익", f"{unrl_prof:+,}원", f"{unrl_rate:+.2f}%")
            c2.caption(f"목표익절: {p['tp']:,}원 / 방어손절: {p['sl']:,}원")
            if c3.button("즉시 수동매도", key=f"sell_{p['code']}", use_container_width=True):
                if real_mode and kis_api:
                    kis_api.place_real_order(tk, cano, acnt_prdt, p["code"], int(p["qty"]), "SELL")
                execute_sell(p, live_cur, "수동매도")
                st.rerun()

def build_exact_excel(df_h):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "매매일지"

    headers = ["거래번호", "체결일시", "매매구분", "종목명", "체결단가(원)", "체결수량(주)", "실현손익(원)", "수익률(%)"]
    ws.append(headers)

    header_fill = PatternFill(start_color="F2F2F2", end_color="F2F2F2", fill_type="solid")
    summary_fill = PatternFill(start_color="F9F9F9", end_color="F9F9F9", fill_type="solid")
    thin_side = Side(style="thin", color="BFBFBF")
    border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    for col_idx in range(1, 9):
        cell = ws.cell(row=1, column=col_idx)
        cell.font = Font(name="맑은 고딕", size=10, bold=True)
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = border

    for idx, row in df_h.iterrows():
        r_num = idx + 2
        rate_val = float(row["rate"]) / 100.0
        prof_val = int(row["prof"])
        vals = [int(row["id"]), str(row["time"]), str(row["act"]), str(row["name"]), int(row["price"]), int(row["qty"]), prof_val, rate_val]
        ws.append(vals)

        for c_idx in range(1, 9):
            c = ws.cell(row=r_num, column=c_idx)
            c.font = Font(name="맑은 고딕", size=10)
            c.border = border
            if c_idx in (1, 5, 6, 7, 8):
                c.alignment = Alignment(horizontal="right", vertical="center")
            elif c_idx == 2:
                c.alignment = Alignment(horizontal="center", vertical="center")
            else:
                c.alignment = Alignment(horizontal="left", vertical="center")

        ws.cell(row=r_num, column=5).number_format = "#,##0"
        ws.cell(row=r_num, column=6).number_format = "#,##0"
        ws.cell(row=r_num, column=7).number_format = "#,##0"
        ws.cell(row=r_num, column=8).number_format = "0.00%"

        if prof_val < 0:
            ws.cell(row=r_num, column=7).font = Font(name="맑은 고딕", size=10, color="1F4E78")
            ws.cell(row=r_num, column=8).font = Font(name="맑은 고딕", size=10, color="1F4E78")
        elif prof_val > 0:
            ws.cell(row=r_num, column=7).font = Font(name="맑은 고딕", size=10, color="C00000")
            ws.cell(row=r_num, column=8).font = Font(name="맑은 고딕", size=10, color="C00000")

    sells = df_h[df_h["act"] != "신규매수"]
    tot_prof = int(sells["prof"].sum()) if not sells.empty else 0
    win_rate = (len(sells[sells["prof"] > 0]) / len(sells)) if not sells.empty else 0.0

    sum_row1 = len(df_h) + 2
    sum_row2 = len(df_h) + 3

    ws.cell(row=sum_row1, column=6, value="총 실현손익 합계").font = Font(name="맑은 고딕", size=10, bold=True)
    ws.cell(row=sum_row1, column=7, value=tot_prof).number_format = "#,##0"
    ws.cell(row=sum_row1, column=7).font = Font(
        name="맑은 고딕", size=10, bold=True, color="1F4E78" if tot_prof < 0 else ("C00000" if tot_prof > 0 else "000000")
    )

    ws.cell(row=sum_row2, column=6, value="매매 승률(%)").font = Font(name="맑은 고딕", size=10, bold=True)
    ws.cell(row=sum_row2, column=8, value=win_rate).number_format = "0.00%"
    ws.cell(row=sum_row2, column=8).font = Font(name="맑은 고딕", size=10, bold=True)

    for r in (sum_row1, sum_row2):
        for c_idx in range(6, 9):
            cell = ws.cell(row=r, column=c_idx)
            cell.fill = summary_fill
            cell.border = border

    widths = [11, 21, 14, 18, 15, 14, 15, 12]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.getvalue()

def render_history_tab(df_h):
    st.subheader("📊 실시간 매매일지 및 엑셀 다운로드")
    if df_h.empty:
        st.info("아직 체결된 매매 기록이 없습니다.")
        return

    excel_bytes = build_exact_excel(df_h)
    st.download_button(
        label="📥 매매일지 엑셀(.xlsx) 다운로드 (요약·승률 포함)",
        data=excel_bytes,
        file_name=f"AI_퀀트_매매일지_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
    )

    disp = df_h.rename(columns={
        "id": "거래번호", "time": "체결일시", "act": "매매구분", "name": "종목명",
        "price": "체결단가(원)", "qty": "체결수량(주)", "prof": "실현손익(원)", "rate": "수익률(%)",
    })
    st.dataframe(disp, use_container_width=True, hide_index=True)
