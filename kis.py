import requests


class KIS:
    def __init__(self, key, sec, mock=True):
        self.key = (key or "").strip()
        self.sec = (sec or "").strip()
        self.base = (
            "https://koreainvestment.com"
            if mock
            else "https://koreainvestment.com"
        )
        self.ua = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Content-Type": "application/json; charset=utf-8",
        }

    def token(self):
        if not self.key or not self.sec:
            return None, "APP Key 또는 Secret 미입력"
        try:
            r = requests.post(
                f"{self.base}/oauth2/tokenP",
                headers=self.ua,
                json={
                    "grant_type": "client_credentials",
                    "appkey": self.key,
                    "appsecret": self.sec,
                },
                timeout=8,
            )
            if not r.text.strip():
                return (
                    None,
                    f"한투 방화벽 해외IP 차단(HTTP {r.status_code}) → 실시간 백업 시세 자동 가동",
                )
            d = r.json()
            if "access_token" in d:
                return d["access_token"], "OK"
            return None, d.get("error_description", d.get("msg1", "토큰 거절"))
        except Exception as e:
            return None, f"통신 예외: {e}"

    def _hdr(self, tk, tr_id):
        return {
            "User-Agent": self.ua["User-Agent"],
            "content-type": "application/json; charset=utf-8",
            "authorization": f"Bearer {tk}",
            "appkey": self.key,
            "appsecret": self.sec,
            "tr_id": tr_id,
            "custtype": "P",
        }

    def market_index(self, tk, iscd="1001"):
        if tk:
            try:
                r = requests.get(
                    f"{self.base}/uapi/domestic-stock/v1/quotations/inquire-index-price",
                    headers=self._hdr(tk, "FHPUP02100000"),
                    params={"FID_COND_MRKT_DIV_CODE": "U", "FID_INPUT_ISCD": iscd},
                    timeout=5,
                ).json()
                return float(r.get("output", {}).get("bstp_nmix_prdy_ctrt", 0.0))
            except Exception:
                pass
        return fetch_naver_kosdaq_rate()

    def analyze_stock(self, tk, code, name):
        if tk:
            try:
                p = requests.get(
                    f"{self.base}/uapi/domestic-stock/v1/quotations/inquire-price",
                    headers=self._hdr(tk, "FHKST01010100"),
                    params={"FID_COND_MRKT_DIV_CODE": "J", "FID_INPUT_ISCD": code},
                    timeout=5,
                ).json().get("output", {})
                cur = int(p.get("stck_prpr", 0))
                if cur > 0:
                    op = int(p.get("stck_oprc", cur))
                    hi = int(p.get("stck_hgpr", cur))
                    lw = int(p.get("stck_lwpr", cur))
                    rt = float(p.get("prdy_ctrt", 0.0))
                    vr = float(p.get("prdy_vrss_vol_rate", 100.0))
                    return evaluate_defense(code, name, cur, op, hi, lw, rt, vr)
            except Exception:
                pass
        return fetch_naver_stock(code, name)


def evaluate_defense(code, name, cur, op, hi, lw, rt, vr):
    span = max(hi - lw, 1)
    wick_ratio = (hi - max(cur, op)) / span
    if wick_ratio > 0.45:
        return {"c": code, "n": name, "p": cur, "r": rt, "ok": False, "reason": f"윗꼬리 설거지 경고({wick_ratio*100:.0f}%)"}
    if rt > 18.0:
        return {"c": code, "n": name, "p": cur, "r": rt, "ok": False, "reason": f"단기 과열 추격금지({rt:+.1f}%)"}
    if cur < op:
        return {"c": code, "n": name, "p": cur, "r": rt, "ok": False, "reason": "시가 이탈 음봉 하락세"}
    return {"c": code, "n": name, "p": cur, "r": rt, "ok": True, "reason": f"정상 수급 양봉(거래비 {vr:.0f}%)"}


def fetch_naver_kosdaq_rate():
    try:
        r = requests.get(
            "https://naver.com",
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=5,
        ).json()
        return float(r.get("fluctuationsRatio", 0.0))
    except Exception:
        return 0.0


def fetch_naver_stock(code, name):
    try:
        r = requests.get(
            f"https://naver.com{code}/basic",
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=5,
        ).json()
        cur = int(str(r.get("closePrice", "0")).replace(",", ""))
        rt = float(r.get("fluctuationsRatio", 0.0))
        op = int(str(r.get("openPrice", cur)).replace(",", "")) or cur
        hi = int(str(r.get("highPrice", cur)).replace(",", "")) or cur
        lw = int(str(r.get("lowPrice", cur)).replace(",", "")) or cur
        if cur > 0:
            return evaluate_defense(code, name, cur, op, hi, lw, rt, 150.0)
    except Exception:
        pass
    return None


def get_virtual_market():
    samples = [
        ("042700", "한미반도체", 118500, 113000, 119200, 112500, 4.86, 240.0),
        ("298040", "효성중공업", 412000, 405000, 448000, 402000, 1.72, 310.0),
        ("035720", "카카오", 38400, 39100, 39300, 38200, -1.79, 95.0),
        ("012450", "한화에어로스페이스", 365000, 352000, 367000, 350000, 3.69, 185.0),
    ]
    return [evaluate_defense(*s) for s in samples]
