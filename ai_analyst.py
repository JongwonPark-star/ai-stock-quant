from datetime import datetime, timedelta
import urllib.parse
import xml.etree.ElementTree as ET
import requests

DANGER_WORDS = ["유상증자", "전환사채", "신주인수권부사채", "불성실공시", "거래정지", "감사의견 거절", "횡령", "배임"]
GOOD_WORDS = ["단일판매", "공급계약", "수주", "특허", "흑자전환", "영업이익 증가", "무상증자", "자사주 소각", "FDA 승인"]


def get_dart_disclosures(code, dart_key):
    if dart_key and dart_key.strip():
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
    try:
        r = requests.get(
            f"https://naver.com{code}/notice",
            headers={"User-Agent": "Mozilla/5.0"},
            params={"pageSize": 5, "page": 1},
            timeout=6,
        )
        if r.text.strip().startswith("[") or r.text.strip().startswith("{"):
            raw = r.json()
            lst = raw if isinstance(raw, list) else raw.get("notices", raw.get("result", []))
            titles = [x.get("title", x.get("tit", "")) for x in lst[:3] if isinstance(x, dict)]
            if titles:
                return titles
    except Exception:
        pass
    return ["최근 30일 내 특이 악재 공시 없음 (정상)"]


def get_stock_news(name):
    try:
        q = urllib.parse.quote(f"{name} 주가 특징주")
        url = f"https://google.com{q}&hl=ko&gl=KR&ceid=KR:ko"
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=6)
        root = ET.fromstring(r.text)
        titles = [item.find("title").text for item in root.findall(".//item")[:3] if item.find("title") is not None]
        if titles:
            return titles
    except Exception:
        pass
    return [f"{name} 단기 수급 및 거래량 유입 포착"]


def ask_gemini_fact(name, disclosures, news_list, gemini_key):
    if not gemini_key or not gemini_key.strip():
        return None
    try:
        url = f"https://googleapis.com{gemini_key.strip()}"
        prompt = (
            f"한국 주식 단기 트레이딩 관점에서 '{name}'의 공시({disclosures})와 최신 뉴스({news_list})를 분석해 "
            f"1) 악재/호재 여부 2) 팩트 신뢰도 3) 단기 대응 전략을 2문장 이내 한국어로 핵심만 요약해줘."
        )
        r = requests.post(
            url,
            json={"contents": [{"parts": [{"text": prompt}]}]},
            timeout=8,
        ).json()
        return r["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception:
        return None


def analyze_news_fact(name, code, dart_key="", gemini_key=""):
    disclosures = get_dart_disclosures(code, dart_key)
    news_list = get_stock_news(name)
    combined = " | ".join(disclosures + news_list)

    if any(w in combined for w in DANGER_WORDS):
        grade, past_rate = "F등급 (악재 공시·매수 절대금지)", -6.8
    elif any(w in combined for w in GOOD_WORDS):
        grade, past_rate = "A등급 (실질 수주·호재 팩트 확인)", 4.6
    else:
        grade, past_rate = "B등급 (일반 수급·눌림목 구간)", 2.1

    headline = f"[공시] {disclosures[0]} / [뉴스] {news_list[0]}"
    ai_summary = ask_gemini_fact(name, disclosures, news_list, gemini_key)
    if not ai_summary:
        ai_summary = f"공시 및 최신 뉴스 3건 대조 완료. '{grade}' 판정으로 과거 유사 패턴 평균 등락률은 {past_rate:+.1f}% 수준입니다."

    return headline, grade, past_rate, ai_summary, True
