import calendar, re, time
import feedparser, pandas as pd, requests

BASES = ["https://data-api.binance.vision", "https://api.binance.com"]
TF = {"M5": "5m", "M15": "15m", "M30": "30m", "H1": "1h", "H4": "4h", "D1": "1d"}
FEEDS = {"CoinDesk": "https://www.coindesk.com/arc/outboundfeeds/rss/",
         "Cointelegraph": "https://cointelegraph.com/rss",
         "Reserva Federal": "https://www.federalreserve.gov/feeds/press_all.xml"}
TEMA = r"bitcoin|btc|crypto|fed|fomc|inflation|cpi|interest rate|etf|sec|regulat|tariff|recession"
BOAS = r"surge[sd]?|rall(y|ies)|soar[sd]?|inflows?|approv\w*|adopt\w*|rate cuts?|record high|gains?|jumps?"
MAS = r"crash\w*|plunge[sd]?|hacks?|hacked|outflows?|ban(s|ned)?|lawsuit|rate hikes?|falls?|drops?|sell-?off|liquidat\w*"

def _get(caminho, **p):
    for base in BASES:
        try:
            r = requests.get(base + caminho, params=p, timeout=10)
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            erro = e
    raise RuntimeError(f"Dados da Binance indisponíveis: {erro}")

def resumo():
    return _get("/api/v3/ticker/24hr", symbol="BTCUSDT")

def velas(tf):
    """Devolve só velas já fechadas."""
    k = _get("/api/v3/klines", symbol="BTCUSDT", interval=TF[tf], limit=600)
    df = pd.DataFrame([x[:7] for x in k], columns=["t","open","high","low","close","volume","fecho"]).astype(float)
    return df[df.fecho < time.time()*1000].reset_index(drop=True)

def noticias(horas=48):
    itens, falhas = [], []
    for fonte, url in FEEDS.items():
        try:
            r = requests.get(url, timeout=10, headers={"User-Agent": "Mozilla/5.0"})
            r.raise_for_status()
            entradas = feedparser.parse(r.content).entries
            if not entradas: raise ValueError("feed vazio")
        except Exception:
            falhas.append(fonte); continue
        for e in entradas:
            d = e.get("published_parsed")
            if not d: continue
            ts = calendar.timegm(d)
            txt = e.title.lower()
            if time.time()-ts > horas*3600 or not re.search(rf"\b({TEMA})", txt): continue
            n = len(re.findall(rf"\b({BOAS})\b", txt) and [1]) - len(re.findall(rf"\b({MAS})\b", txt) and [1])
            itens.append(dict(fonte=fonte, titulo=e.title, link=e.link, ts=ts,
                              tipo="POSITIVA" if n > 0 else "NEGATIVA" if n < 0 else "NEUTRA"))
    return sorted(itens, key=lambda x: -x["ts"])[:12], falhas
