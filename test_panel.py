# -*- coding: utf-8 -*-
"""panel.py testleri: ağ yerine sahte Yahoo verisi kullanılır."""
import numpy as np
import pandas as pd
import pytest

import panel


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

    monkeypatch.setattr(panel.yf, "Ticker", Sahte)


def test_temettu_verimi_yuzde_olarak_yazilir(monkeypatch):
    _sahte_yahoo(monkeypatch, _ohlcv(300), info={"dividendYield": 3.44})
    metin, _ = panel.analiz_et_detay("AKBNK", endeksler={})
    assert "Temettü Ver. : 3.44%" in metin


def test_yetersiz_veride_ema200_na(monkeypatch):
    _sahte_yahoo(monkeypatch, _ohlcv(70))
    metin, satir = panel.analiz_et_detay("AKBNK", endeksler={})
    assert "EMA 200      : N/A" in metin and "nan" not in metin
    assert satir["EMA200 Uzaklık %"] is None


def test_ag_hatasinin_nedeni_bildirilir(monkeypatch):
    _sahte_yahoo(monkeypatch, None, hata=ConnectionError("baglanti koptu"))
    with pytest.raises(panel.VeriHatasi, match="baglanti koptu"):
        panel.analiz_et_detay("AKBNK", endeksler={})


def test_kisa_veride_neden_bildirilir(monkeypatch):
    _sahte_yahoo(monkeypatch, _ohlcv(30))
    with pytest.raises(panel.VeriHatasi, match="30 gün"):
        panel.analiz_et_detay("AKBNK", endeksler={})


def test_kapanisi_bos_son_satir_atlanir(monkeypatch):
    df = _ohlcv(300)
    df.iloc[-1, :4] = np.nan
    _sahte_yahoo(monkeypatch, df)
    _, satir = panel.analiz_et_detay("AKBNK", endeksler={})
    assert satir["Tarih"] == "26.11.2026" and satir["Kapanış"] is not None


def test_trend_veri_sayisi(monkeypatch):
    _sahte_yahoo(monkeypatch, _ohlcv(70))
    _, satir = panel.analiz_et_detay("AKBNK", endeksler={})
    assert satir["Trend Veri Sayısı"] == 1 and satir["Trend Skoru"] == 1


def test_kripto_kaldirildi():
    assert not hasattr(panel, "COIN_LISTESI")


def test_wilder_rsi_bilinen_ornek():
    # Wilder yönteminin yaygın referans serisi: ilk iki değer 70.46 ve 66.25
    c = pd.Series([44.34, 44.09, 44.15, 43.61, 44.33, 44.83, 45.10, 45.42, 45.84,
                   46.08, 45.89, 46.03, 45.61, 46.28, 46.28, 46.00])
    r = panel.gst.rsi_wilder(c)
    assert r.iloc[:14].isna().all()
    assert r.iloc[14] == pytest.approx(70.46, abs=0.01)
    assert r.iloc[15] == pytest.approx(66.25, abs=0.01)


def test_wilder_rsi_metinde_ve_tabloda(monkeypatch):
    _sahte_yahoo(monkeypatch, _ohlcv(300))
    metin, satir = panel.analiz_et_detay("AKBNK", endeksler={})
    assert "RSI (14)     : 100.00" in metin and "RSI Wilder   : 100.00" in metin
    assert satir["RSI 14 (Wilder)"] == 100


def test_pivot_destek_yoksa_dip_gosterilir():
    # sürekli düşüş, son gün dipten toparlanıyor: fiyatın altında pivot yok
    df = _ohlcv(80)
    c = np.r_[np.linspace(150, 100, 79), 104.0]
    df["Close"], df["High"], df["Low"] = c, c + 1, c - 1
    df.iloc[-1, df.columns.get_loc("Low")] = 99.0
    metin = "\n".join(panel.bolum_destek_direnc(df, "27.11.2026"))
    assert "fiyat pencere dibinde" not in metin
    assert "pivot destek yok; 60g dip 99.00 (-4.81%)" in metin


def test_pivot_direnc_yoksa_zirve_gosterilir():
    df = _ohlcv(80)
    c = np.r_[np.linspace(100, 150, 79), 146.0]
    df["Close"], df["High"], df["Low"] = c, c + 1, c - 1
    df.iloc[-1, df.columns.get_loc("High")] = 151.0
    metin = "\n".join(panel.bolum_destek_direnc(df, "27.11.2026"))
    assert "fiyat pencere zirvesinde" not in metin
    assert "pivot direnç yok; 60g zirve 151.00 (+3.42%)" in metin
