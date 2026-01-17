import streamlit as st
import yfinance as yf
import pandas as pd
import pandas_ta as ta
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import feedparser
from datetime import datetime

# --- SAYFA AYARLARI (Mobil Uyumlu) ---
st.set_page_config(page_title="BIST Analiz", layout="wide", page_icon="📈")

# --- PARAMETRELER ---
HISSELER = ['ASELS.IS', 'THYAO.IS', 'SAHOL.IS', 'ASTOR.IS', 'MGROS.IS', 'AKBNK.IS']

# --- FONKSİYONLAR ---
@st.cache_data(ttl=300) # Veriyi 5 dk önbellekte tutar (Hız için)
def veri_getir(symbol):
    try:
        df = yf.download(symbol, start="2024-01-01", progress=False)
        if df.empty: return None, None
        
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        # İndikatörler
        bb = ta.bbands(df['Close'], length=20, std=2)
        df = pd.concat([df, bb], axis=1)
        df['RSI'] = ta.rsi(df['Close'], length=14)
        
        # Sütun İsimlerini Yakala
        bbl = [c for c in df.columns if 'BBL' in c][0]
        bbu = [c for c in df.columns if 'BBU' in c][0]
        
        # Analiz Mantığı
        son = df.iloc[-1]
        fiyat = son['Close']
        score = 100 - son['RSI']
        
        if fiyat <= son[bbl] * 1.02: score += 30
        if fiyat >= son[bbu] * 0.98: score -= 50
        
        durum = {
            'symbol': symbol.replace('.IS', ''),
            'fiyat': fiyat,
            'rsi': son['RSI'],
            'score': score,
            'destek': son[bbl],
            'direnc': son[bbu]
        }
        
        if score > 80 or son['RSI'] < 35:
            durum['sinyal'] = "ALIM FIRSATI"
            durum['renk'] = "success"
        elif score < 20 or son['RSI'] > 65:
            durum['sinyal'] = "SATIŞ BÖLGESİ"
            durum['renk'] = "error"
        else:
            durum['sinyal'] = "NÖTR"
            durum['renk'] = "warning"
            
        return df, durum
    except:
        return None, None

def haberleri_cek(symbol):
    clean = symbol.replace('.IS', '')
    url = f"https://news.google.com/rss/search?q={clean}+hisse+ekonomi&hl=tr&gl=TR&ceid=TR:tr"
    feed = feedparser.parse(url)
    haberler = []
    for entry in feed.entries[:8]:
        dt = datetime(*entry.published_parsed[:6]).strftime("%d.%m %H:%M")
        haberler.append({"baslik": entry.title, "link": entry.link, "tarih": dt, "kaynak": entry.source.title})
    return haberler

def grafik_ciz(df, symbol):
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_width=[0.25, 0.75], vertical_spacing=0.05)
    
    # Mum Grafiği
    fig.add_trace(go.Candlestick(x=df.index, open=df['Open'], high=df['High'], low=df['Low'], close=df['Close'], name='Fiyat'), row=1, col=1)
    
    # Bollinger
    bbu = [c for c in df.columns if 'BBU' in c][0]
    bbl = [c for c in df.columns if 'BBL' in c][0]
    fig.add_trace(go.Scatter(x=df.index, y=df[bbu], line=dict(color='red', width=1, dash='dot'), name='Direnç'), row=1, col=1)
    fig.add_trace(go.Scatter(x=df.index, y=df[bbl], line=dict(color='green', width=1, dash='dot'), name='Destek'), row=1, col=1)
    
    # RSI
    fig.add_trace(go.Scatter(x=df.index, y=df['RSI'], line=dict(color='purple'), name='RSI'), row=2, col=1)
    fig.add_hline(y=70, line_color='red', row=2, col=1)
    fig.add_hline(y=30, line_color='green', row=2, col=1)
    
    fig.update_layout(height=500, margin=dict(l=0, r=0, t=30, b=0), showlegend=False)
    return fig

# --- ARAYÜZ ---
st.title("🚀 BIST Cep Terminali")

if st.button("Verileri Yenile"):
    st.cache_data.clear()

# 1. GÜNÜN FIRSATLARI
st.header("🌟 Günün Fırsat Adayları")
tum_analizler = []
with st.spinner('Piyasa taranıyor...'):
    for h in HISSELER:
        _, sonuc = veri_getir(h)
        if sonuc: tum_analizler.append(sonuc)

tum_analizler.sort(key=lambda x: x['score'], reverse=True)

col1, col2 = st.columns(2)
for i, hisse in enumerate(tum_analizler[:2]):
    hedef_col = col1 if i == 0 else col2
    with hedef_col:
        st.info(f"**{hisse['symbol']}**")
        st.metric(label="Fiyat", value=f"{hisse['fiyat']:.2f} TL", delta=hisse['sinyal'])
        st.caption(f"Destek: {hisse['destek']:.2f} | RSI: {hisse['rsi']:.1f}")

# 2. DETAYLI ANALİZ
st.divider()
secilen_hisse = st.selectbox("Hisse İncele:", HISSELER, index=0)

df, analiz = veri_getir(secilen_hisse)
haberler = haberleri_cek(secilen_hisse)

tab1, tab2 = st.tabs(["📈 Grafik Analiz", "📰 Haberler"])

with tab1:
    if df is not None:
        st.plotly_chart(grafik_ciz(df, secilen_hisse), use_container_width=True)
        st.write(f"**Durum:** {analiz['sinyal']}")
        st.progress(analiz['score']/100 if 0 <= analiz['score'] <= 100 else 0.5)

with tab2:
    for h in haberler:
        st.markdown(f"**[{h['baslik']}]({h['link']})**")
        st.caption(f"📅 {h['tarih']} | {h['kaynak']}")
        st.divider()