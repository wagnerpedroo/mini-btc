import html, time
from datetime import datetime
from zoneinfo import ZoneInfo
import streamlit as st
import dados, analise

st.set_page_config(page_title="MINI BTC ANALYST AI", page_icon="₿")
hora = lambda ts: datetime.fromtimestamp(ts, ZoneInfo("Africa/Luanda")).strftime("%d/%m %H:%M")
usd = lambda v: "n/d" if v is None else f"{v:,.0f}"

@st.cache_data(ttl=20, show_spinner=False)
def mercado(tf):
    sup = {"M5":"M30","M15":"H1","M30":"H4","H1":"H4","H4":"D1","D1":"D1"}[tf]
    return dados.resumo(), dados.velas(tf), dados.velas(sup), sup, time.time()

@st.cache_data(ttl=300, show_spinner=False)
def news():
    return dados.noticias()

st.title("MINI BTC ANALYST AI")
tf = st.radio("Timeframe", list(dados.TF), index=1, horizontal=True)
if st.button("Actualizar dados", use_container_width=True):
    st.cache_data.clear(); st.session_state.pop("r", None)
try:
    res, v, vs, sup, quando = mercado(tf)
except Exception as e:
    st.error(f"{e}\n\nSem dados não há análise."); st.stop()

d, ds = analise.indicadores(v), analise.indicadores(vs)
preco, var = float(res["lastPrice"]), float(res["priceChangePercent"])
itens, falhas = news()
saldo = sum({"POSITIVA":1,"NEGATIVA":-1,"NEUTRA":0}[n["tipo"]] for n in itens)
estado = "Indisponíveis" if not itens else "Positivas" if saldo > 1 else "Negativas" if saldo < -1 else "Mistas/neutras"

st.metric("BTC/USDT", f"{preco:,.2f}", f"{var:+.2f}% em 24h")
a, b = st.columns(2)
a.metric("Tendência " + tf, analise.tendencia(d)); b.metric("Notícias", estado)
st.caption(f"Volume 24h: {usd(float(res['quoteVolume']))} USDT. Actualizado {hora(quando)} (Luanda).")
atraso = time.time() - d.fecho.iloc[-1]/1000
velho = atraso > 2*(d.fecho.iloc[-1]-d.fecho.iloc[-2])/1000
if velho: st.warning("Dados desactualizados. A análise fica bloqueada.")

if st.button("ANALISAR BTC", type="primary", use_container_width=True, disabled=velho):
    st.cache_data.clear()
    res, v, vs, sup, quando = mercado(tf)
    r = analise.analisar(analise.indicadores(v), analise.indicadores(vs), float(res["lastPrice"]))
    st.session_state.r = (tf, sup, quando, r)

if "r" in st.session_state and st.session_state.r[0] == tf:
    _, sup, q, r = st.session_state.r
    st.subheader("Resultado")
    st.caption(f"Foto do mercado às {hora(q)}")
    if not r["sinal"]:
        st.warning("**SEM ENTRADA — AGUARDAR MELHOR OPORTUNIDADE.**\n\n" + r["motivo"])
    else:
        (st.success if r["sinal"] == "LONG" else st.error)(f"**SINAL {r['sinal']}**, confiança {r['confianca']}")
        st.table({"USDT": {"Entrada": usd(r["entrada"]), "Stop Loss": usd(r["sl"]),
                  "Take Profit 1": usd(r["tp1"]), "Take Profit 2": usd(r["tp2"])}})
        st.write("**Confirmam:** " + "; ".join(r["ok"]))
        if r["falta"]: st.write("**Não confirmam:** " + "; ".join(r["falta"]))
        st.write("**Invalidação:** " + r["invalida"])
        contra = saldo < -1 if r["sinal"] == "LONG" else saldo > 1
        if contra: st.warning("As notícias apontam no sentido contrário. Risco de volatilidade.")
        if not itens: st.warning("Sinal sem confirmação fundamental: notícias indisponíveis.")
    st.write(f"Suporte {usd(r['suporte'])} · Resistência {usd(r['resistencia'])} · RSI {r['rsi']:.0f} · "
             f"Volatilidade (ATR) {r['atr_pct']:.2f}% · {r['padrao']} · {sup}: {r['superior']}")

with st.expander("Notícias das últimas 48h"):
    st.caption("A classificação é automática, por palavras-chave. Confirme na fonte.")
    if falhas: st.warning("Fontes indisponíveis: " + ", ".join(falhas))
    for n in itens:
        st.markdown(f"**{n['tipo']}** · {n['fonte']} · {hora(n['ts'])}  \n<a href='{html.escape(n['link'])}'>{html.escape(n['titulo'])}</a>", unsafe_allow_html=True)
st.caption("Preços e notícias vêm das fontes; sinais e classificações são interpretação automática. Sem garantia de lucro.")
