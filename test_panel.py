# -*- coding: utf-8 -*-
"""Veri -> analiz -> metin/tablo akışı: ağ yerine sahte Yahoo verisi kullanılır."""
import re

import numpy as np
import pandas as pd
import pytest

import analiz
import gostergeler as gst
import panel
import rapor
import tablo
import veri


def _calistir(sembol="AKBNK", endeksler=None):
    v = veri.hisse_cek(sembol, endeksler=endeksler)
    a = analiz.hesapla(v.sembol, v.df, v.info, v.endeksler, v.zaman)
    return rapor.metin(a), tablo.satir(a)


def _seviye_metni(df):
    seviyeler = {p: gst.destek_direnc(df, pencere=p, fraktal=f) for p, f in ((60, 3), (20, 2))}
    return "\n".join(rapor.bolum_destek_direnc(df, seviyeler, "27.11.2026"))


def _ohlcv(n):
    c = np.linspace(100, 150, n)
    idx = pd.bdate_range(end="2026-11-27", periods=n, tz="Europe/Istanbul")
    return pd.DataFrame({"Open": c, "High": c + 1, "Low": c - 1, "Close": c,
                         "Volume": np.full(n, 1000.0)}, index=idx)


def _sahte_yahoo(monkeypatch, df, info=None, hata=None):
    class Sahte:
        def __init__(self, sembol):
            self.info = info or {}

        def history(self, **_):
            if hata:
                raise hata
            return df.copy()

    monkeypatch.setattr(veri.yf, "Ticker", Sahte)


def test_temettu_verimi_yuzde_olarak_yazilir(monkeypatch):
    _sahte_yahoo(monkeypatch, _ohlcv(300), info={"dividendYield": 3.44})
    metin, _ = _calistir(endeksler={})
    assert "Temettü Ver. : 3.44%" in metin


def test_yetersiz_veride_ema200_na(monkeypatch):
    _sahte_yahoo(monkeypatch, _ohlcv(70))
    metin, satir = _calistir(endeksler={})
    assert "EMA 200      : N/A" in metin and not re.search(r"\bnan\b", metin)
    assert satir["EMA200 Uzaklık %"] is None


def test_ag_hatasinin_nedeni_bildirilir(monkeypatch):
    _sahte_yahoo(monkeypatch, None, hata=ConnectionError("baglanti koptu"))
    with pytest.raises(veri.VeriHatasi, match="baglanti koptu"):
        _calistir(endeksler={})


def test_kisa_veride_neden_bildirilir(monkeypatch):
    _sahte_yahoo(monkeypatch, _ohlcv(30))
    with pytest.raises(veri.VeriHatasi, match="30 gün"):
        _calistir(endeksler={})


def test_kapanisi_bos_son_satir_atlanir(monkeypatch):
    df = _ohlcv(300)
    df.iloc[-1, :4] = np.nan
    _sahte_yahoo(monkeypatch, df)
    _, satir = _calistir(endeksler={})
    assert satir["Tarih"] == "26.11.2026" and satir["Kapanış"] is not None


def test_trend_veri_sayisi(monkeypatch):
    _sahte_yahoo(monkeypatch, _ohlcv(70))
    _, satir = _calistir(endeksler={})
    assert satir["Trend Veri Sayısı"] == 1 and satir["Trend Skoru"] == 1


def test_kripto_kaldirildi():
    assert not hasattr(panel, "COIN_LISTESI") and veri.hisse_cek.__module__ == "veri"


def test_wilder_rsi_bilinen_ornek():
    # Wilder yönteminin yaygın referans serisi: ilk iki değer 70.46 ve 66.25
    c = pd.Series([44.34, 44.09, 44.15, 43.61, 44.33, 44.83, 45.10, 45.42, 45.84,
                   46.08, 45.89, 46.03, 45.61, 46.28, 46.28, 46.00])
    r = gst.rsi(c)
    assert r.iloc[:14].isna().all()
    assert r.iloc[14] == pytest.approx(70.46, abs=0.01)
    assert r.iloc[15] == pytest.approx(66.25, abs=0.01)


def test_rsi_tek_ve_wilder(monkeypatch):
    _sahte_yahoo(monkeypatch, _ohlcv(300))
    metin, satir = _calistir(endeksler={})
    assert "RSI (14)     : 100.00" in metin and "RSI Wilder" not in metin
    assert satir["RSI 14"] == 100 and "RSI 14 (Wilder)" not in satir


def _atr_adx_referans(df, n=14):
    """Wilder'ın tanımının döngüyle yazılmış bağımsız hali."""
    H, L, C = df.High.to_numpy(), df.Low.to_numpy(), df.Close.to_numpy()
    tr, pdm, mdm = [], [], []
    for i in range(1, len(df)):
        yukari, asagi = H[i] - H[i - 1], L[i - 1] - L[i]
        tr.append(max(H[i] - L[i], abs(H[i] - C[i - 1]), abs(L[i] - C[i - 1])))
        pdm.append(yukari if yukari > asagi and yukari > 0 else 0)
        mdm.append(asagi if asagi > yukari and asagi > 0 else 0)

    def yumusat(x):
        y = [np.mean(x[:n])]
        for v in x[n:]:
            y.append((y[-1] * (n - 1) + v) / n)
        return np.array(y)

    atr, p, m = yumusat(tr), yumusat(pdm), yumusat(mdm)
    dx = 100 * np.abs(p - m) / (p + m)
    return atr[-1], yumusat(list(dx))[-1]


def test_atr_adx_wilder():
    c = 100 + np.random.default_rng(5).normal(0, 1, 200).cumsum()
    df = _ohlcv(200)
    df["Close"], df["High"], df["Low"] = c, c + 1, c - 1
    atr, adx = _atr_adx_referans(df)
    r = gst.teknik_gostergeler(df)
    assert r["ATR"].iloc[-1] == pytest.approx(atr) and r["ADX"].iloc[-1] == pytest.approx(adx)


def test_metinde_yorum_etiketi_yok_ve_veri_notu_var(monkeypatch):
    _sahte_yahoo(monkeypatch, _ohlcv(300), info={"trailingPE": 4.8})
    metin, _ = _calistir(endeksler={})
    for etiket in ("para girişi", "para çıkışı", "aşırı alım", "aşırı satım", "nötr"):
        assert etiket not in metin
    assert "VERİ NOTU" in metin and "Gün sayısı   : 300" in metin
    eksik = next(s for s in metin.splitlines() if "Eksik alanlar" in s)
    assert "PD/DD" in eksik and "XU100" in eksik and "alanlar: İleri F/K" in eksik


def test_tamamlanmamis_mum_uyarisi(monkeypatch):
    _sahte_yahoo(monkeypatch, _ohlcv(300))
    monkeypatch.setattr(veri, "cekim_zamani", lambda: "27.11.2026 14:00:00 (İstanbul)")
    assert "gün tamamlanmamış olabilir" in _calistir(endeksler={})[0]
    monkeypatch.setattr(veri, "cekim_zamani", lambda: "27.11.2026 19:00:00 (İstanbul)")
    assert "gün tamamlanmamış olabilir" not in _calistir(endeksler={})[0]


def test_pivot_destek_yoksa_dip_gosterilir():
    # sürekli düşüş, son gün dipten toparlanıyor: fiyatın altında pivot yok
    df = _ohlcv(80)
    c = np.r_[np.linspace(150, 100, 79), 104.0]
    df["Close"], df["High"], df["Low"] = c, c + 1, c - 1
    df.iloc[-1, df.columns.get_loc("Low")] = 99.0
    metin = _seviye_metni(df)
    assert "fiyat pencere dibinde" not in metin
    assert "pivot destek yok; 60g dip 99.00 (-4.81%)" in metin


def test_pivot_direnc_yoksa_zirve_gosterilir():
    df = _ohlcv(80)
    c = np.r_[np.linspace(100, 150, 79), 146.0]
    df["Close"], df["High"], df["Low"] = c, c + 1, c - 1
    df.iloc[-1, df.columns.get_loc("High")] = 151.0
    metin = _seviye_metni(df)
    assert "fiyat pencere zirvesinde" not in metin
    assert "pivot direnç yok; 60g zirve 151.00 (+3.42%)" in metin


def test_kopya_metninin_sonunda_yorum_sorusu():
    k = rapor.kopya_metni("VERI")
    assert k.startswith("VERI\n\n") and k.endswith("4) Eksik veriyi söyle.")
    assert "Yalnız yukarıdaki verilere dayan." in k


def test_md_dosyasinin_sonunda_yorum_sorusu():
    md = rapor.md_metni("AKBNK Analiz", "VERI", "28.11.2026 23:31:07 (İstanbul)")
    assert md.startswith("# AKBNK Analiz\n\n_Veri çekim zamanı: 28.11.2026 23:31:07 (İstanbul)_\n\n")
    assert "```text\nVERI\n```\n" in md
    assert md.endswith("```\n\n" + rapor.YORUM_SORUSU + "\n")
