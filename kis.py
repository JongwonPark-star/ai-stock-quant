import random
import requests


class KIS:

    def __init__(self, key, secret, mock=True):
        self.url = (
            "https://koreainvestment.com"
            if mock
            else "https://koreainvestment.com"
        )
        self.key = key.strip()
        self.secret = secret.strip()

    def token(self):
        try:
            r = requests.post(
                f"{self.url}/oauth2/tokenP",
                json={
                    "grant_type": "client_credentials",
                    "appkey": self.key,
                    "appsecret": self.secret,
                },
                timeout=5,
            )
            data = r.json()
            if r.status_code == 200 and "access_token" in data:
                return data["access_token"], "연결 성공"
            return None, f"서버 응답({r.status_code}): {data}"
        except Exception as e:
            return None, f"통신 오류: {e}"

    def market_index(self, tk, idx_code="1001"):
        h = {
            "authorization": f"Bearer {tk}",
            "appkey": self.key,
            "appsecret": self.secret,
            "tr_id": "FHPUP02100000",
        }
        p = {"FID_COND_MRKT_DIV_CODE": "U", "FID_INPUT_ISCD": idx_code}
        out = (
            requests.get(
                f"{self.url}/uapi/domestic-stock/v1/quotations/inquire-index-price",
                headers=h,
                params=p,
                timeout=5,
            )
            .json()
            .get("output", {})
        )
        return float(out.get("bstp_nmix_prdy_ctrt", 0.0)) if out else 0.0

    def analyze_stock(self, tk, code, name):
        h = {
            "authorization": f"Bearer {tk}",
            "appkey": self.key,
            "appsecret": self.secret,
            "tr_id": "FHKST01010100",
        }
        p = {"FID_COND_MRKT_DIV_CODE": "J", "FID_INPUT_ISCD": code}
        out = (
            requests.get(
                f"{self.url}/uapi/domestic-stock/v1/quotations/inquire-price",
                headers=h,
                params=p,
                timeout=5,
            )
            .json()
            .get("output", {})
        )
        if not out:
            return None
        cur, op, hi, lo = (
            int(out.get("stck_prpr", 0)),
            int(out.get("stck_oprc", 0)),
            int(out.get("stck_hgpr", 0)),
            int(out.get("stck_lwpr", 0)),
        )
        rate, vol = float(out.get("prdy_ctrt", 0.0)), float(
            out.get("prdy_vrss_vol_rate", 0.0)
        )
        return evaluate_defense(code, name, cur, op, hi, lo, rate, vol)


def evaluate_defense(code, name, cur, op, hi, lo, rate, vol):
    total_range = max(hi - lo, 1)
    upper_wick_ratio = (hi - cur) / total_range
    mid_line = (op + hi) / 2
    is_wash_trading = (upper_wick_ratio >= 0.40) or (cur < op)
    is_support = (cur >= mid_line) and (vol >= 150) and (not is_wash_trading)
    reason = "정상 눌림목(중심선 지지)"
    if is_wash_trading:
        reason = f"설거지 주의(윗꼬리 {upper_wick_ratio*100:.0f}%/음봉)"
    elif cur < mid_line:
        reason = "중심선(50%) 이탈"
    elif vol < 150:
        reason = f"거래량 부족({vol:.0f}%)"
    return {
        "c": code,
        "n": name,
        "p": cur,
        "o": op,
        "h": hi,
        "l": lo,
        "r": rate,
        "v": vol,
        "ok": is_support,
        "reason": reason,
    }


def get_virtual_market():
    samples = [
        ("042700", "한미반도체", 24800, 23500, 25200, 23400, 5.53, 285),
        ("298040", "효성중공업", 18100, 17800, 19800, 17600, 1.68, 340),
        ("035720", "카카오", 39200, 38000, 39600, 37900, 3.15, 195),
        ("012450", "한화에어로스페이스", 41000, 42500, 43500, 40800, -3.52, 410),
    ]
    return [evaluate_defense(*s) for s in samples]