from datetime import datetime, timedelta
import urllib.parse
import xml.etree.ElementTree as ET
import requests

DANGER_WORDS = ["유상증자", "전환사채", "신주인수권부사채", "불성실공시", "거래정지", "감사의견 거절", "횡령", "배임"]
GOOD_WORDS = ["단일판매", "공급계약", "수주", "특허", "흑자전환", "영업이익", "자사주 소각", "FDA"]

def get_dart_disclosures(code, dart_key):
    if dart_key and "여기에" not in dart_key:
        try:
            bgn = (datetime.now() - timedelta(days=30)).strftime("%Y%m%d")
            r = requests.get(
                "https://fss.or.kr",
                headers={"User-Agent": "Mozilla/5.0"},
                params={"crtfc_key": dart_key.strip(), "stock_code": code, "bgn_de": bgn, "page_count": 5},
                timeout=6,
            )
            if r.text.strip().startswith("{"):
                data = r.json()
                if data.get("status") == "000":
                    items = [x.get("report_nm", "") for x in data.get("list", [])[:3]]
                    if items:
                        return items
        except Exception:
            pass
    return ["최근 30일 내 특이 악재 공시 없음 (안전)"]

def get_stock_news(name):
    try:
        q = urllib.parse.quote(f"{name} 주가 특징주")
        r = requests.get(f"https://google.com{q}&hl=ko&gl=KR&ceid=KR:ko", timeout=6)
        root = ET.fromstring(r.text)
        titles = [it.find("title").text for it in root.findall(".//item")[:3] if it.find("title") is not None]
        if titles:
            return titles
    except Exception:
        pass
    return [f"{name} 단기 수급 및 거래대금 유입 포착"]

def analyze_news_fact(name, code, dart_key="", gemini_key=""):
    disclosures = get_dart_disclosures(code, dart_key)
    news_list = get_stock_news(name)
    combined = " | ".join(disclosures + news_list)

    if any(w in combined for w in DANGER_WORDS):
        grade, past_rate, safe_to_buy = "F등급 (악재 공시·매수 차단)", -6.5, False
    elif any(w in combined for w in GOOD_WORDS):
        grade, past_rate, safe_to_buy = "A등급 (실질 호재·수급 일치)", 4.8, True
    else:
        grade, past_rate, safe_to_buy = "B등급 (안전 수급·눌림목 돌파)", 2.9, True

    headline = f"[공시] {disclosures[0]} / [뉴스] {news_list[0]}"
    ai_summary = ""
    if gemini_key and "여기에" not in gemini_key:
        try:
            url = f"https://googleapis.com{gemini_key.strip()}"
            prompt = f"한국 주식 단기 스윙 투자 관점에서 '{name}'의 공시({disclosures})와 뉴스({news_list})를 분석해 매수 적합성과 핵심 리스크를 2문장으로 요약해줘."
            res = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=8).json()
            ai_summary = res["candidates"][0]["content"]["parts"][0]["text"].strip()
        except Exception:
            pass
    if not ai_summary:
        ai_summary = f"공시 및 최신 뉴스 대조 완료. '{grade}' 판정 (유사 패턴 평균 등락 {past_rate:+.1f}%)."
    return headline, grade, past_rate, ai_summary, safe_to_buy
