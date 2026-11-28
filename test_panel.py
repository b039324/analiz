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
