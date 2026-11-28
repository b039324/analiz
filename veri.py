# -*- coding: utf-8 -*-
"""Yahoo Finance'ten veri çekme. Hesap veya ekran kodu içermez."""
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta

import pandas as pd
import yfinance as yf

import gostergeler as gst

# Türkiye kalıcı olarak UTC+3 (yaz saati yok)
TR_TZ = timezone(timedelta(hours=3))
EN_AZ_GUN = 60
ENDEKSLER = {"XU100": "XU100.IS", "XBANK": "XBANK.IS", "USDTRY": "USDTRY=X"}


class VeriHatasi(Exception):
    """Analiz yapılamadı; mesaj kullanıcıya gösterilecek nedeni içerir."""


@dataclass
class HisseVerisi:
    sembol: str
    df: pd.DataFrame      # göstergeleri hesaplanmış günlük veri
    info: dict
    endeksler: dict
    zaman: str            # verinin gerçekten çekildiği an


def cekim_zamani():
    return datetime.now(TR_TZ).strftime("%d.%m.%Y %H:%M:%S") + " (İstanbul)"


def _gunluk(sembol, periyot):
    d = yf.Ticker(sembol).history(period=periyot, interval="1d")
    if isinstance(d.columns, pd.MultiIndex):
        d.columns = d.columns.get_level_values(0)
    return d


def endeksleri_cek(periyot="2y"):
    """XU100, XBANK ve USDTRY kapanış serileri. Alınamayan None olur."""
    sonuc = {}
    for ad, sembol in ENDEKSLER.items():
        try:
            d = _gunluk(sembol, periyot)
            sonuc[ad] = d["Close"].dropna() if not d.empty else None
        except Exception:
            sonuc[ad] = None
    return sonuc


def hisse_cek(sembol_ham, periyot="2y", endeksler=None):
    """HisseVerisi döndürür; yapılamazsa nedeniyle VeriHatasi fırlatır."""
    sembol = sembol_ham.strip().upper()
    if "." not in sembol:
        sembol += ".IS"
    try:
        df = _gunluk(sembol, periyot)
        if df.empty:
            raise VeriHatasi("Yahoo veri döndürmedi (sembolü kontrol et)")
        df = df.dropna(subset=["Close"])  # Yahoo bazen boş son satır döndürür
        if len(df) < EN_AZ_GUN:
            raise VeriHatasi(f"Yetersiz veri: {len(df)} gün (en az {EN_AZ_GUN} gerekli)")
        try:
            info = yf.Ticker(sembol).info or {}
        except Exception:
            info = {}
        if endeksler is None:
            endeksler = endeksleri_cek(periyot)
        return HisseVerisi(sembol, gst.teknik_gostergeler(df), info, endeksler, cekim_zamani())
    except VeriHatasi:
        raise
    except Exception as e:
        raise VeriHatasi(f"{type(e).__name__}: {e}") from e
