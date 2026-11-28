# -*- coding: utf-8 -*-
"""Analiz nesnesini yapay zekaya yapıştırılacak metne çevirir. Yorum etiketi eklemez."""
import numpy as np
import pandas as pd

import gostergeler as gst

# ==================== YARDIMCI FONKSİYONLAR ====================
def fmt(v, suffix="", na="N/A"):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return na
    try:
        return f"{v:.2f}{suffix}"
    except (ValueError, TypeError):
        return str(v)

def fmt_buyuk(v, na="N/A"):
    if v is None:
        return na
    try:
        return f"{v:,.0f}"
    except (ValueError, TypeError):
        return str(v)

def fmt_yuzde(v, na="N/A"):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return na
    try:
        return f"{v*100:.2f}%"
    except (ValueError, TypeError):
        return str(v)

# ==================== METİN BÖLÜMLERİ (yeni göstergeler) ====================
def _p(v):
    """Fiyat biçimi: 1 TL altında 4 hane."""
    return f"{v:.4f}" if abs(v) < 1 else f"{v:.2f}"

def _yon(b):
    return "N/A (veri yetersiz)" if b is None else ("YUKARI" if b else "AŞAĞI")

def bolum_para_akisi(df, info, tarih_str):
    cmf_v, mfi_v = df["CMF20"].iloc[-1], df["MFI14"].iloc[-1]
    L = [f"\nHACİM BAZLI GÖSTERGELER ({tarih_str})",
         f"  CMF (20)     : {fmt(cmf_v)}",
         f"  MFI (14)     : {fmt(mfi_v)}"]
    L.append(f"  Kurumsal Sahip.: {fmt_yuzde(info.get('heldPercentInstitutions'))} (Yahoo, varsa)")
    L.append(f"  İçeriden Sahip.: {fmt_yuzde(info.get('heldPercentInsiders'))} (Yahoo, varsa)")
    L.append("  Not          : Kurum alım-satım (AKD) verisi Yahoo'da yok.")
    return L

def bolum_haftalik_aylik(df, d, tarih_str):
    son_tarih = gst.gunluk_indeks(df["Close"]).index[-1]
    son_fiyat = df["Close"].iloc[-1]

    def liste(seri, adet, fmt_tarih):
        L = []
        degisim = seri.pct_change() * 100
        for t in seri.index[-adet:]:
            devam = "  (devam ediyor)" if t > son_tarih else ""
            dg = degisim.loc[t]
            dg_s = f"{dg:+.2f}%" if pd.notna(dg) else "N/A"
            L.append(f"  {t.strftime(fmt_tarih):<12}{_p(seri.loc[t]):>10}  {dg_s:>8}{devam}")
        return L

    L = [f"\nHAFTALIK KAPANIŞ (son 5, Cuma) ({tarih_str})"]
    L += liste(d["hafta"], 5, "%d.%m.%Y")
    if pd.notna(d["h_ema21"]):
        L.append(f"  EMA 21 (H)   : {_p(d['h_ema21'])}  (fiyat {((son_fiyat/d['h_ema21']-1)*100):+.2f}%)")
    else:
        L.append("  EMA 21 (H)   : N/A (21 haftadan az veri)")
    if pd.notna(d["h_ema50"]):
        L.append(f"  EMA 50 (H)   : {_p(d['h_ema50'])}  (fiyat {((son_fiyat/d['h_ema50']-1)*100):+.2f}%)")
    else:
        L.append("  EMA 50 (H)   : N/A (50 haftadan az veri)")

    L.append(f"\nAYLIK KAPANIŞ (son 6) ({tarih_str})")
    L += liste(d["ay"], 6, "%m.%Y")
    if pd.notna(d["a_ema10"]):
        L.append(f"  EMA 10 (A)   : {_p(d['a_ema10'])}  (fiyat {((son_fiyat/d['a_ema10']-1)*100):+.2f}%)")
    else:
        L.append("  EMA 10 (A)   : N/A (10 aydan az veri)")

    yonler = [d["gunluk_yon"], d["haftalik_yon"], d["aylik_yon"]]
    mevcut = [y for y in yonler if y is not None]
    L.append(f"\nTREND UYUMU ({tarih_str})")
    L.append(f"  Günlük  (fiyat > EMA21)  : {_yon(d['gunluk_yon'])}")
    L.append(f"  Haftalık(fiyat > EMA21 H): {_yon(d['haftalik_yon'])}")
    L.append(f"  Aylık   (fiyat > EMA10 A): {_yon(d['aylik_yon'])}")
    L.append(f"  Uyum         : {sum(mevcut)}/{len(mevcut)} zaman diliminde YUKARI")
    return L

def bolum_goreceli(r, endeks_seri, ad, tarih_str):
    L = [f"\nGÖRECELİ PERFORMANS - {ad} KARŞISINDA ({tarih_str})"]
    if endeks_seri is None:
        return L + [f"  {ad} verisi alınamadı."]
    if r is None:
        return L + ["  Yeterli ortak veri yok."]
    L.append(f"  {'Periyot':<9}{'Hisse':>9}{ad:>9}{'Fark(puan)':>12}")
    for n, hg, eg, fark in r["getiri"]:
        L.append(f"  {str(n) + 'g':<9}{hg:>+8.2f}%{eg:>+8.2f}%{fark:>+12.2f}")
    rs20 = r["rs_degisim20"]
    L.append(f"  RS 20g değ.  : {fmt(rs20, '%') if pd.notna(rs20) else 'N/A'}")
    L.append(f"  RS trendi    : {'YUKARI (RS > RS EMA21)' if r['rs_trend_yukari'] else 'AŞAĞI (RS < RS EMA21)'}")
    return L

def bolum_destek_direnc(df, seviyeler, tarih_str):
    L = []
    for pencere, sd in seviyeler.items():
        L.append(f"\nDESTEK / DİRENÇ - SON {pencere} GÜN ({tarih_str})")
        if sd is None:
            L.append("  Veri yetersiz.")
            continue
        L.append(f"  {pencere}g Yüksek  : {_p(sd['yuksek'])}")
        L.append(f"  {pencere}g Düşük   : {_p(sd['dusuk'])}")
        for i, (s, t, u) in enumerate(sd["direnc"], 1):
            L.append(f"  Direnç {i}    : {_p(s)}  ({t} temas, {u:+.2f}%)")
        if not sd["direnc"]:
            uzaklik = (sd["yuksek"] / df["Close"].iloc[-1] - 1) * 100
            L.append(f"  Direnç       : pivot direnç yok; {pencere}g zirve {_p(sd['yuksek'])} ({uzaklik:+.2f}%)")
        for i, (s, t, u) in enumerate(sd["destek"], 1):
            L.append(f"  Destek {i}    : {_p(s)}  ({t} temas, {u:+.2f}%)")
        if not sd["destek"]:
            uzaklik = (sd["dusuk"] / df["Close"].iloc[-1] - 1) * 100
            L.append(f"  Destek       : pivot destek yok; {pencere}g dip {_p(sd['dusuk'])} ({uzaklik:+.2f}%)")
    return L

def bolum_hacim_profili(df, hp, tarih_str, pencere=60):
    L = [f"\nHACİM PROFİLİ - SON {pencere} GÜN ({tarih_str})"]
    if hp is None:
        return L + ["  Hesaplanamadı (veri yok veya fiyat sabit)."]
    kapanis = df["Close"].iloc[-1]
    konum = "değer alanı içinde" if hp["val"] <= kapanis <= hp["vah"] else (
        "değer alanının ÜSTÜNDE" if kapanis > hp["vah"] else "değer alanının ALTINDA")
    poc_i = int(np.argmax(hp["yuzde"]))
    L.append(f"  POC (en yoğun): {_p(hp['poc_alt'])} - {_p(hp['poc_ust'])}  (%{hp['yuzde'][poc_i]:.1f} hacim)")
    L.append(f"  Değer alanı %70: {_p(hp['val'])} - {_p(hp['vah'])}")
    L.append(f"  Fiyat konumu : {konum}")
    L.append("  En yoğun 5 bant (fiyata göre yüksekten düşüğe):")
    en_yogun = sorted(np.argsort(hp["yuzde"])[-5:], reverse=True)
    for i in en_yogun:
        bar = "█" * max(1, int(round(hp["yuzde"][i])))
        L.append(f"    {_p(hp['kenar'][i]):>10} - {_p(hp['kenar'][i+1]):<10} %{hp['yuzde'][i]:>5.1f} {bar}")
    return L

# ==================== VERİ NOTU ====================
TEMEL_ALANLAR = {
    "trailingPE": "F/K", "forwardPE": "İleri F/K", "priceToBook": "PD/DD", "enterpriseToEbitda": "FD/FAVÖK",
    "returnOnEquity": "ROE", "returnOnAssets": "ROA", "debtToEquity": "Borç/Özkaynak",
    "currentRatio": "Cari Oran", "dividendYield": "Temettü Verimi",
}


def bolum_veri_notu(a):
    son_mum = a.df.index[-1].strftime("%d.%m.%Y")
    # BIST kapanışı ~18:10; aynı gün 18:15 öncesi çekilen son mum eksik olabilir
    gun, saat = a.zaman[:10], a.zaman[11:16]
    eksik_mum = gun == son_mum and saat < "18:15"
    eksik = [ad for k, ad in TEMEL_ALANLAR.items() if a.info.get(k) is None]
    eksik += [ad for ad in ("XU100", "USDTRY") + (("XBANK",) if a.banka_mi else ()) if a.endeksler.get(ad) is None]
    return ["\nVERİ NOTU",
            "  Kaynak       : Yahoo Finance (gecikmeli olabilir)",
            f"  Son mum      : {son_mum}" + ("  (gün tamamlanmamış olabilir)" if eksik_mum else ""),
            f"  Gün sayısı   : {len(a.df)}",
            f"  Eksik alanlar: {', '.join(eksik) if eksik else 'yok'}",
            "  Yöntem       : RSI, ATR, ADX = Wilder (14); MFI 14; CMF 20"]


# ==================== TAM METİN ====================
def metin(a):
    df, info, sembol = a.df, a.info, a.sembol
    son, onceki = df.iloc[-1], df.iloc[-2]
    tarih_str = df.index[-1].strftime("%d.%m.%Y")

    xu100_seri, xbank_seri = a.endeksler.get("XU100"), a.endeksler.get("XBANK")
    usdtry_seri = a.endeksler.get("USDTRY")
    xu100_deger = xu100_degisim = usdtry_deger = None
    if xu100_seri is not None and len(xu100_seri) >= 2:
        xu100_degisim = (xu100_seri.iloc[-1] / xu100_seri.iloc[-2] - 1) * 100
        xu100_deger = xu100_seri.iloc[-1]
    if usdtry_seri is not None and len(usdtry_seri) >= 1:
        usdtry_deger = usdtry_seri.iloc[-1]

    L = []
    L.append("=" * 50)
    L.append(f"  {sembol} - TEKNİK + TEMEL VERİ")
    L.append(f"  Tarih: {tarih_str}")
    L.append("=" * 50)

    L.append(f"\nFİYAT ({tarih_str})")
    L.append(f"  Kapanış      : {son['Close']:.2f}")
    L.append(f"  Açılış       : {son['Open']:.2f}")
    L.append(f"  Yüksek       : {son['High']:.2f}")
    L.append(f"  Düşük        : {son['Low']:.2f}")
    L.append(f"  Değişim      : {((son['Close']-onceki['Close'])/onceki['Close']*100):+.2f}%")

    L.append(f"\nEMA / SMA DEĞERLERİ ({tarih_str})")
    for span in [9, 21, 50, 100, 200]:
        L.append(f"  EMA {span:<4}     : {fmt(son[f'EMA{span}'])}")
    for span in [20, 50, 200]:
        L.append(f"  SMA {span:<4}     : {fmt(son[f'SMA{span}'])}")

    L.append(f"\nFİYATIN EMA'LARA UZAKLIĞI ({tarih_str})")
    for span in [21, 50, 100, 200]:
        ema = son[f'EMA{span}']
        uzaklik = f"{(son['Close']/ema-1)*100:+.2f}%" if pd.notna(ema) else "N/A"
        L.append(f"  EMA {span:<4}     : {uzaklik}")

    L.append(f"\nMOMENTUM ({tarih_str})")
    L.append(f"  RSI (14)     : {fmt(son['RSI'])}")
    L.append(f"  MACD         : {son['MACD']:.3f}")
    L.append(f"  MACD Sinyal  : {son['MACD_Sig']:.3f}")
    L.append(f"  MACD Hist    : {son['MACD_Hist']:.3f}")
    L.append(f"  Stoch %K     : {son['Stoch_K']:.2f}")
    L.append(f"  Stoch %D     : {son['Stoch_D']:.2f}")

    L.append(f"\nTREND GÜCÜ ({tarih_str})")
    L.append(f"  ADX (14)     : {fmt(son['ADX'])}")
    L.append(f"  +DI          : {fmt(son['PLUS_DI'])}")
    L.append(f"  -DI          : {fmt(son['MINUS_DI'])}")

    L.append(f"\nVOLATİLİTE ({tarih_str})")
    L.append(f"  ATR (14)     : {fmt(son['ATR'])}")
    L.append(f"  ATR %        : {fmt(son['ATR_Pct'], '%')}")
    L.append(f"  BB Üst       : {son['BB_Upper']:.2f}")
    L.append(f"  BB Orta      : {son['BB_Mid']:.2f}")
    L.append(f"  BB Alt       : {son['BB_Lower']:.2f}")
    L.append(f"  BB Genişlik  : {son['BB_Width']:.2f}%")

    L.append(f"\nHACİM ({tarih_str})")
    L.append(f"  Bugünkü      : {int(son['Volume']):,}")
    L.append(f"  20g Ortalama : {int(son['Vol_MA20']):,}")
    L.append(f"  Oran         : {(son['Volume']/son['Vol_MA20']):.2f}x")
    L.append(f"  VWAP (20g)   : {son['VWAP20']:.2f}")
    L.append(f"  OBV (bugün)  : {int(son['OBV']):,}")
    L += bolum_para_akisi(df, info, tarih_str)

    L.append(f"\nTEMEL VERİLER ({tarih_str})")
    L.append(f"  Şirket       : {info.get('longName', 'N/A')}")
    L.append(f"  Sektör       : {info.get('sector', 'N/A')}")
    L.append(f"  Endüstri     : {info.get('industry', 'N/A')}")
    L.append(f"  Piyasa Değ.  : {fmt_buyuk(info.get('marketCap'))} TL")
    L.append(f"  F/K (TTM)    : {fmt(info.get('trailingPE'))}")
    L.append(f"  İleri F/K    : {fmt(info.get('forwardPE'))}")
    L.append(f"  PD/DD        : {fmt(info.get('priceToBook'))}")
    L.append(f"  FD/FAVÖK     : {fmt(info.get('enterpriseToEbitda'))}")
    L.append(f"  Kâr Marjı    : {fmt_yuzde(info.get('profitMargins'))}")
    L.append(f"  Faaliyet Marjı: {fmt_yuzde(info.get('operatingMargins'))}")
    L.append(f"  ROE          : {fmt_yuzde(info.get('returnOnEquity'))}")
    L.append(f"  ROA          : {fmt_yuzde(info.get('returnOnAssets'))}")
    L.append(f"  Gelir Büyüme : {fmt_yuzde(info.get('revenueGrowth'))}")
    L.append(f"  Kâr Büyüme   : {fmt_yuzde(info.get('earningsGrowth'))}")
    L.append(f"  EPS (TTM)    : {fmt(info.get('trailingEps'))}")
    L.append(f"  İleri EPS    : {fmt(info.get('forwardEps'))}")
    L.append(f"  Borç/Özkaynak: {fmt(info.get('debtToEquity'))}")
    L.append(f"  Cari Oran    : {fmt(info.get('currentRatio'))}")
    L.append(f"  Temettü Ver. : {fmt(info.get('dividendYield'), '%')}")
    L.append(f"  Dağıtım Oranı: {fmt_yuzde(info.get('payoutRatio'))}")

    L.append(f"\nSON 10 GÜN (OHLC + Hacim)")
    L.append(f"  {'Tarih':<12}{'Açılış':>9}{'Yüksek':>9}{'Düşük':>9}{'Kapanış':>9}{'Hacim':>14}")
    for i in range(-10, 0):
        r = df.iloc[i]
        L.append(f"  {df.index[i].strftime('%d.%m.%Y'):<12}"
                 f"{r['Open']:>9.2f}{r['High']:>9.2f}{r['Low']:>9.2f}"
                 f"{r['Close']:>9.2f}{int(r['Volume']):>14,}")

    L.append(f"\n52 HAFTALIK ({tarih_str})")
    L.append(f"  52h Yüksek   : {a.yuksek52:.2f}")
    L.append(f"  52h Düşük    : {a.dusuk52:.2f}")
    L.append(f"  52h Konum    : {fmt(a.konum52, '%')}")

    L += bolum_haftalik_aylik(df, a.donem, tarih_str)
    L += bolum_destek_direnc(df, a.seviyeler, tarih_str)
    L += bolum_hacim_profili(df, a.profil, tarih_str)

    L.append(f"\nKARŞILAŞTIRMA ({tarih_str})")
    if xu100_deger:
        L.append(f"  XU100        : {xu100_deger:.2f} ({xu100_degisim:+.2f}%)")
    if usdtry_deger:
        L.append(f"  USD/TRY      : {usdtry_deger:.4f}")
    L += bolum_goreceli(a.xu100, xu100_seri, "XU100", tarih_str)
    if a.banka_mi:
        L += bolum_goreceli(a.xbank, xbank_seri, "XBANK", tarih_str)
    else:
        L.append("\n  Not          : XBANK kıyası yalnızca banka hisselerinde yapılır.")

    L += bolum_veri_notu(a)
    L.append("\n" + "=" * 50)
    L.append(f"  VERİ ÇEKİM ZAMANI: {a.zaman}")
    L.append("=" * 50)
    return "\n".join(L)


# ==================== KOPYALAMA METNİ ====================
YORUM_SORUSU = """Yalnız yukarıdaki verilere dayan. Veride olmayan bir şeyi tahmin etme.
1) Trend, momentum, hacim ve temel verileri ayrı ayrı özetle.
2) Birbiriyle çelişen göstergeleri belirt.
3) Yukarı ve aşağı senaryo için izlenecek seviyeleri yaz.
4) Eksik veriyi söyle."""


def kopya_metni(veri_metni):
    """Yapay zekaya yapıştırılacak metin: veri + sabit yorum sorusu."""
    return f"{veri_metni}\n\n{YORUM_SORUSU}"


def md_metni(baslik, veri_metni, zaman):
    """İndirilen .md dosyası: başlık, veri bloğu ve altında yorum sorusu."""
    return (f"# {baslik}\n\n_Veri çekim zamanı: {zaman}_\n\n"
            f"```text\n{veri_metni}\n```\n\n{YORUM_SORUSU}\n")
