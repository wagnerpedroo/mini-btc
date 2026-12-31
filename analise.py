import numpy as np, pandas as pd

def indicadores(df):
    d, c = df.copy(), df.close
    for n in (9, 21, 50, 200):
        d[f"ema{n}"] = c.ewm(span=n, adjust=False).mean()
    delta = c.diff()
    w = lambda s: s.ewm(alpha=1/14, adjust=False).mean()
    d["rsi"] = 100 - 100/(1 + w(delta.clip(lower=0))/w(-delta.clip(upper=0)))
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    d["hist"] = macd - macd.ewm(span=9, adjust=False).mean()
    pc = c.shift()
    d["atr"] = w(pd.concat([d.high-d.low, (d.high-pc).abs(), (d.low-pc).abs()], axis=1).max(axis=1))
    d["vmed"] = d.volume.shift().rolling(20).mean()
    return d

def tendencia(d):
    u = d.iloc[-1]
    if u.close > u.ema50 > u.ema200: return "Alta"
    if u.close < u.ema50 < u.ema200: return "Baixa"
    return "Consolidação"

def niveis(d, n=3):
    """Suporte e resistência: pivôs das últimas 150 velas."""
    r = d.tail(150); preco = d.close.iloc[-1]
    altos = r.high[r.high == r.high.rolling(2*n+1, center=True).max()]
    baixos = r.low[r.low == r.low.rolling(2*n+1, center=True).min()]
    pivos = pd.concat([altos, baixos])
    sup, res = pivos[pivos < preco], pivos[pivos > preco]
    return (sup.max() if len(sup) else None), (res.min() if len(res) else None)

def padrao(d):
    a, b = d.iloc[-2], d.iloc[-1]
    corpo = abs(b.close-b.open)
    cima, baixo = b.high-max(b.open,b.close), min(b.open,b.close)-b.low
    if b.close > b.open and a.close < a.open and b.close >= a.open and b.open <= a.close: return 1, "Engolfo de alta"
    if b.close < b.open and a.close > a.open and b.close <= a.open and b.open >= a.close: return -1, "Engolfo de baixa"
    if baixo > 2*corpo and cima < corpo: return 1, "Martelo"
    if cima > 2*corpo and baixo < corpo: return -1, "Estrela cadente"
    return 0, "Sem padrão"

def analisar(d, superior, preco):
    u = d.iloc[-1]; atr = u.atr
    sup, res = niveis(d)
    t, ts, (pv, pn) = tendencia(d), tendencia(superior), padrao(d)
    rec, ant = d.tail(10), d.iloc[-20:-10]
    melhor = None
    for s, lado, nome in ((1, "LONG", "Alta"), (-1, "SHORT", "Baixa")):
        estrutura = s*(rec.high.max()-ant.high.max()) > 0 and s*(rec.low.min()-ant.low.min()) > 0
        crit = {
          "EMAs alinhadas (9/21 e preço/50)": s*(u.ema9-u.ema21) > 0 and s*(u.close-u.ema50) > 0,
          f"Timeframe superior em {nome.lower()}": ts == nome,
          "MACD a favor": s*u["hist"] > 0,
          "RSI com força, sem extremo": (50 < u.rsi < 70) if s == 1 else (30 < u.rsi < 50),
          "Volume acima da média na direcção": u.volume > 1.2*u.vmed and s*(u.close-u.open) > 0,
          "Price action ou candlestick": estrutura or pv == s}
        ok = [k for k, v in crit.items() if v]
        if melhor is None or len(ok) > len(melhor[2]): melhor = (s, lado, ok, crit)
    s, lado, ok, crit = melhor
    base = dict(tendencia=t, superior=ts, suporte=sup, resistencia=res, rsi=u.rsi, atr_pct=100*atr/u.close, padrao=pn)
    def nao(m): return {**base, "sinal": None, "motivo": m}
    obrig = [k for k in crit][:2]
    if len(ok) < 4 or not all(crit[k] for k in obrig):
        return nao(f"Confluência insuficiente ({len(ok)}/6; exige 4, incluindo as EMAs e o timeframe superior).")
    if abs(preco-u.close) > 0.5*atr: return nao("O preço já se afastou do fecho analisado. Não persiga o movimento.")
    extremo = d.low.tail(10).min() if s == 1 else d.high.tail(10).max()
    risco = max(abs(preco-(extremo - s*0.2*atr)), 1.2*atr)
    if risco > 3*atr: return nao("Stop demasiado distante para a volatilidade actual.")
    obst = res if s == 1 else sup
    if obst is not None and abs(obst-preco) < risco:
        return nao("Suporte/resistência demasiado próximo: relação risco/retorno fraca.")
    sl = preco - s*risco
    return {**base, "sinal": lado, "entrada": preco, "sl": sl, "tp1": preco+s*risco, "tp2": preco+s*2*risco,
            "ok": ok, "falta": [k for k in crit if k not in ok],
            "confianca": {4: "Baixa", 5: "Moderada", 6: "Alta"}[len(ok)],
            "invalida": f"Fecho de vela {'abaixo' if s==1 else 'acima'} de {sl:,.0f} USDT."}
