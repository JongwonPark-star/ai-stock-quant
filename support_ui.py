import db
import pandas as pd
import streamlit as st

PRIVACY_TERMS = """[개인정보 수집·이용, 윤리적 사명 및 법적 투자 책임 동의서]
1. 수집 및 이용 목적: 회원 본인 확인, 유료 멤버십 결제 및 일할 환불 정산, 1:1 고객 불만 및 기술 지원 응대.
2. 수집 항목: 성명, 아이디, 휴대전화번호, 이메일 주소 (개인별 API 키는 사용자 본인 계정 내에 암호화 분리 저장되며 운영자가 임의로 열람·활용하지 않습니다).
3. 보유 및 파기: 회원 탈퇴 및 환불 정산 완료 후 전자상거래법 등 관계 법령에 따른 보존 기간 경과 시 지체 없이 파기합니다.
4. 윤리적 사명 및 도덕적 책임: 운영자는 투명한 데이터 검증을 통해 건전한 투자 문화를 지향하며, 이용자의 개인정보와 자산을 보호할 윤리적·법적 의무를 준수합니다.
5. 투자 원금 손실 및 최종 책임 고지: 본 어플리케이션이 제공하는 AI 분석 및 시세 정보는 투자 판단을 돕기 위한 보조 자료일 뿐, 수익을 보장하지 않으며 원금 손실이 발생할 수 있습니다. 모든 매수·매도 실행과 최종 투자 판단의 법적 책임은 전적으로 투자자 본인에게 있습니다."""


def render_byok_guide():
    with st.expander("🔑 [초보자 필독] 개인별 API 키(BYOK) 3분 무료 발급 가이드", expanded=False):
        st.markdown("""
본 어플은 보안을 위해 **회원님 본인의 API 키를 직접 입력(BYOK 방식)**하여 작동합니다. 아래 순서대로 무료 발급받으세요.

#### ① 한국투자증권 Open API 키 발급 (필수 - 실시간 시세 및 주문용)
1. **한국투자증권 계좌 개설** 후 PC에서 **한국투자증권 홈페이지(://koreainvestment.com)**에 로그인합니다.
2. 상단 메뉴 `[트레이딩] → [Open API] → [KIS Developers 신청]`을 클릭합니다.
3. 휴대폰 본인인증 후 **모의투자(또는 실전투자) 서비스 신청**을 누르면 **`APP Key`와 `APP Secret`** 두 가지 코드가 즉시 화면에 발급됩니다. (메모장에 복사해 두세요.)

#### ② 금감원 전자공시(DART) API 키 발급 (선택 - 유상증자·수주 공시 자동 검증용)
1. **오픈DART 홈페이지(opendart.fss.or.kr)**에 접속해 무료 회원가입을 합니다.
2. 상단 `[인증키 신청/관리] → [인증키 신청]`에서 활용 목적에 *"개인 주식 공시 분석"*을 적고 신청하면 몇 시간 내 승인되어 **40자리 인증키**가 발급됩니다.

#### ③ Google Gemini AI 키 발급 (선택 - AI 뉴스 팩트체크 요약용)
1. **Google AI Studio(://google.com)**에 접속해 구글 계정으로 로그인합니다.
2. 파란색 **`[Create API key]`** 버튼을 누르면 무료 AI 키(`AIza...`)가 5초 만에 생성됩니다.
""")


@st.dialog("📘 AI 방어형 단기 퀀트 어플 사용 매뉴얼 (필독)", width="large")
def show_manual_popup():
    st.markdown("""
### 1. 첫 사용 후 2주(14일) 무료 모의투자 검증 방법
* **① 실시간 AI 추천주 스캔:** `[🎯 AI추천·스캔]` 탭에서 장대양봉·거래량 급증 종목 중 세력 설거지(윗꼬리)와 하락장을 걸러낸 핵심 종목을 확인합니다.
* **② 모의투자로 수익 실현 테스트:** 2주(14일) 동안 가상 예치금으로 매수 버튼을 눌러 **`+5%` 자동 익절 / `-2.5%` 자동 손절**이 실제로 계좌 수익을 내는지 직접 검증하세요.
* **③ 2주 무료 기간 종료 후 안내 (안심하세요!):** 14일이 지나면 모의투자는 자동 종료되며 **자동 결제는 절대 이루어지지 않습니다. 그때 다시 유료화 신청을 하실지 정중히 여쭤볼 예정이니 걱정하지 마시고 편하게 테스트해 보세요.**

### 2. 실전 투자 유료 전환 및 스마트폰 긴급 알림 안내
* **유사 업계 최저 요금제:** 1개월 `29,000원` / 3개월 `79,000원` / 6개월 `149,000원` / 12개월 `269,000원` (현금 무통장입금·카드 결제 지원)
* **긴급 매수/매도 경고 팝업:** 실전 투자 전환 후 급등 포착이나 목표가 도달 시 화면 최상단에 **긴급 경고 팝업(Warning)**이 즉시 울립니다. 스마트폰 브라우저 메뉴에서 **`[홈 화면에 추가]` 및 `[알림 허용]`**을 켜두시면 더욱 빠르게 확인하실 수 있습니다.
""")
    render_byok_guide()
    if st.button("✅ 매뉴얼 및 API 발급 안내 확인 완료 (닫기)", use_container_width=True):
        st.session_state.manual_seen = True
        st.rerun()


def render_membership_and_support(uid, uname, is_admin):
    t_pay, t_ref, t_qna = st.tabs([
        "💎 유료 멤버십 & 결제",
        "🧮 주차별 일할 환불 계산기",
        "🔒 1:1 비밀 고객센터",
    ])

    with t_pay:
        st.subheader("💎 실전 투자 유료 전환 요금표 (유사 업계 최저 기준)")
        plan_df = pd.DataFrame([
            ["1개월 (30일)", "29,000원", "월 29,000원", "실전 AI 추천 + 긴급 매매 팝업"],
            ["3개월 (90일)", "79,000원", "월 26,333원 (9% 할인)", "실전 AI 추천 + DART 공시 검증"],
            ["6개월 (180일)", "149,000원", "월 24,833원 (14% 할인)", "전 기능 + 우선 고객지원"],
            ["12개월 (365일)", "269,000원", "월 22,416원 (23% 할인)", "전 기능 + VIP 전담 응대"],
        ], columns=["이용 기간", "결제 금액(VAT포함)", "월 환산 단가", "제공 혜택"])
        st.dataframe(plan_df, use_container_width=True, hide_index=True)

        c1, c2 = st.columns(2)
        with c1:
            sel_p = st.selectbox(
                "결제 희망 기간 선택",
                ["1개월 (29,000원)", "3개월 (79,000원)", "6개월 (149,000원)", "12개월 (269,000원)"],
            )
        with c2:
            pay_method = st.radio(
                "결제 수단 선택", ["현금 결제 (무통장입금)", "신용/체크카드 결제"]
            )

        if "현금" in pay_method:
            depositor = st.text_input("입금자 성함 (현금영수증 발급용 휴대폰 번호 선택 기재)")
            if st.button("💳 현금 결제 신청 및 입금계좌 확인", use_container_width=True):
                st.info(
                    f"✅ **[{sel_p}]** 현금 결제 신청이 접수되었습니다. 입금 확인 즉시 실전 투자 정보 및 긴급 매매 팝업이 활성화됩니다. (세부 계좌·현금영수증·PG 연동은 정식 오픈 시 확정 적용)"
                )
        else:
            if st.button("💳 카드 결제창 호출하기", use_container_width=True):
                st.info(
                    f"✅ **[{sel_p}]** 카드 결제 모듈 연동 준비 완료. 결제 완료 즉시 실전 투자 정보 및 긴급 매매 팝업이 활성화됩니다."
                )

    with t_ref:
        st.subheader("🧮 공정거래 기준 사용 주차별 일할 환불 산정")
        st.caption("결제 후 중도 해지 시 경과한 주차를 기준으로 잔여 금액을 투명하게 산출합니다. (결제 후 7일 이내 미사용 시 100% 전액 환불)")
        r_plan = st.selectbox(
            "가입 요금제 선택",
            [
                ("1개월 (4주)", 29000, 4),
                ("3개월 (13주)", 79000, 13),
                ("6개월 (26주)", 149000, 26),
                ("12개월 (52주)", 269000, 52),
            ],
            format_func=lambda x: f"{x} - {x:,}원",
        )
        used_weeks = st.slider("사용 경과 주차 선택 (주)", 0, r_plan, 1)
        weekly_fee = r_plan / r_plan
        deduct = int(weekly_fee * used_weeks)
        refund_amt = max(0, r_plan - deduct)
        m1, m2, m3 = st.columns(3)
        m1.metric("최초 결제금액", f"{r_plan:,}원")
        m2.metric(f"사용 차감액 ({used_weeks}주)", f"-{deduct:,}원")
        m3.metric("예상 환불금액", f"{refund_amt:,}원")

    with t_qna:
        st.subheader("🔒 1:1 비밀 고객불만 및 문의 게시판")
        st.caption("작성하신 글은 본인과 관리자 외 타인에게 절대 노출되지 않습니다.")
        with st.form("qna_form", clear_on_submit=True):
            cat = st.selectbox("문의 유형", ["결제/환불 문의", "매매/알림 오류", "API 발급/연동 문의", "기타 불만 접수"])
            q_title = st.text_input("제목")
            q_body = st.text_area("상세 내용")
            if st.form_submit_button("📩 비밀글 등록하기", use_container_width=True):
                if q_title and q_body:
                    db.add_qna(uid, uname, cat, q_title, q_body)
                    st.success("✅ 비밀글로 안전하게 접수되었습니다.")
                    st.rerun()

        rows = db.get_qna_list(uid, is_admin)
        for qid, q_uid, q_name, q_cat, q_t, q_c, q_rep, q_dt in rows:
            with st.container(border=True):
                st.write(f"**🔒 [{q_cat}] {q_t}** | 작성자: {q_name} ({q_dt})")
                st.write(q_c)
                st.info(f"**관리자 답변:** {q_rep}")
                if is_admin:
                    rep_in = st.text_input("관리자 답변 작성", key=f"rep_{qid}")
                    if st.button("답변 저장", key=f"btn_rep_{qid}"):
                        db.reply_qna(qid, rep_in)
                        st.rerun()
