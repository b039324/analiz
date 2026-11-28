# -*- coding: utf-8 -*-
"""Bir hissenin tüm türetilmiş değerlerini BİR KEZ hesaplar; metin ve tablo buradan beslenir."""
from dataclasses import dataclass

import pandas as pd

import gostergeler as gst


@dataclass
class Analiz:
    sembol: str
    df: pd.DataFrame
    info: dict
    endeksler: dict
    zaman: str
    donem: dict              # haftalık / aylık kapanışlar ve trend yönleri
    seviyeler: dict          # {60: destek_direnc, 20: destek_direnc}
    profil: dict             # hacim profili (60 gün)
    xu100: dict              # göreceli performans
    xbank: dict              # yalnız banka hisselerinde
    banka_mi: bool
    yuksek52: float
    dusuk52: float
    konum52: float


def hesapla(sembol, df, info, endeksler, zaman):
    endeksler = endeksler or {}
    banka = sembol.replace(".IS", "") in gst.BANKA_HISSELERI

    def goreceli(ad):
        seri = endeksler.get(ad)
        return None if seri is None else gst.goreceli_performans(df["Close"], seri)

    yuksek, dusuk = df["High"].tail(252).max(), df["Low"].tail(252).min()
    konum = (df["Close"].iloc[-1] - dusuk) / (yuksek - dusuk) * 100 if yuksek > dusuk else None
    return Analiz(
        sembol=sembol, df=df, info=info or {}, endeksler=endeksler, zaman=zaman,
        donem=gst.donem_kapanislari(df),
        seviyeler={p: gst.destek_direnc(df, pencere=p, fraktal=f) for p, f in ((60, 3), (20, 2))},
        profil=gst.hacim_profili(df, pencere=60),
        xu100=goreceli("XU100"), xbank=goreceli("XBANK") if banka else None, banka_mi=banka,
        yuksek52=yuksek, dusuk52=dusuk, konum52=konum,
    )
