# -*- coding: utf-8 -*-
"""Streamlit ekranı. Veri: veri.py, hesap: analiz.py / gostergeler.py, çıktı: rapor.py / tablo.py."""
import time
from datetime import datetime

import streamlit as st

import analiz
import rapor
import tablo
import veri
from semboller import BIST30, BIST100

st.set_page_config(page_title="BIST Analiz", page_icon="📊", layout="wide")

st.markdown("""
<style>
    .block-container {padding-top: 2rem; max-width: 1400px;}
    h1 {color: #00d4aa; font-size: 1.8rem;}
    .stTextInput input {font-size: 1.1rem;}
</style>
""", unsafe_allow_html=True)

st.title("📊 BIST Analiz Paneli")
st.caption("Hisse kodu (AKBNK) gir → veriyi kopyala → yapay zekaya yapıştır → yorum al.")

# ==================== İNDİRME BUTONLARI ====================
def indir_butonu(**ayarlar):
    """st.download_button; Streamlit sürümüne göre desteklenmeyen parametreleri atarak dener.

    Yeni sürümlerde on_click="ignore" indirirken sayfanın yeniden çalışmasını engeller.
    """
    secenekler = [
        dict(on_click="ignore", use_container_width=True),
        dict(on_click="ignore"),
        dict(use_container_width=True),
        dict(),
    ]
    for ek in secenekler:
        try:
            return st.download_button(**ayarlar, **ek)
        except TypeError:
            continue

def md_indir_butonu(baslik, metin, dosya_adi, anahtar, zaman, damga):
    """Analiz metnini .md dosyası olarak indirten buton gösterir (zaman = verinin çekildiği an)."""
    md = (
        f"# {baslik}\n\n"
        f"_Veri çekim zamanı: {zaman}_\n\n"
        "```text\n" + metin + "\n```\n"
    )
    indir_butonu(label="⬇️ Metin (.md) indir", data=md.encode("utf-8"),
                 file_name=f"{dosya_adi}_{damga}.md", mime="text/markdown", key=anahtar)

# ==================== VERİ + ÇIKTI ====================
@st.cache_data(ttl=300, show_spinner=False)
def tek_hisse(sembol, periyot):
    """Aynı hisse 5 dakika içinde tekrar istenirse Yahoo'ya gidilmez (hatalar önbelleğe alınmaz)."""
    return veri.hisse_cek(sembol, periyot)

def analiz_et(v):
    """HisseVerisi -> (metin, tablo satırı). Hesaplama hatası da nedeniyle bildirilir."""
    try:
        a = analiz.hesapla(v.sembol, v.df, v.info, v.endeksler, v.zaman)
        return rapor.metin(a), tablo.satir(a)
    except Exception as e:
        raise veri.VeriHatasi(f"{type(e).__name__}: {e}") from e

# ==================== TARAMA FONKSİYONU ====================
def tarama_yap(liste, liste_adi, periyot, bekleme=0.5):
    """Verilen listeyi tarar; sonuç sözlüğünü (tablo + metin) döndürür, hiç veri yoksa None."""
    st.info(f"⏳ {liste_adi} taranıyor... Bekleme süreleri toplamı {len(liste) * bekleme / 60:.1f} dk; "
            "veri çekme süresiyle birlikte birkaç dakika sürebilir.")
    ilerleme = st.progress(0)
    durum = st.empty()

    tum_metinler, satirlar, basarisiz = [], [], []

    # XU100 / XBANK / USDTRY tüm tarama için bir kez çekilir (hisse başına 3 istek tasarrufu)
    endeksler = veri.endeksleri_cek(periyot)

    for i, sembol in enumerate(liste):
        durum.text(f"📊 {sembol} çekiliyor... {i+1}/{len(liste)}")
        try:
            metin, satir = analiz_et(veri.hisse_cek(sembol, periyot, endeksler))
            tum_metinler.append(metin)
            satirlar.append(satir)
        except veri.VeriHatasi as e:
            basarisiz.append(f"{sembol} ({e})")
        ilerleme.progress((i + 1) / len(liste))
        time.sleep(bekleme)

    durum.empty()
    ilerleme.empty()

    if not tum_metinler:
        st.error(f"❌ Hiçbir hisseden veri alınamadı. İlk neden: {basarisiz[0] if basarisiz else '-'}")
        return None

    zaman = veri.cekim_zamani()
    basarili = len(tum_metinler)
    baslik = (
        "=" * 50 + "\n"
        f"  {liste_adi} - TOPLU ANALİZ\n"
        f"  Veri çekim zamanı: {zaman}\n"
        f"  Başarılı: {basarili}/{len(liste)}\n"
        + "=" * 50 + "\n\n"
    )
    son_not = (
        "\n\n" + "=" * 50 + "\n"
        f"  TARAMA BİTİŞ - VERİ ÇEKİM ZAMANI: {zaman}\n"
        + "=" * 50
    )
    return {
        "baslik": f"{liste_adi} Toplu Analiz",
        "dosya": liste_adi.replace(" ", ""),
        "zaman": zaman,
        "damga": datetime.now(veri.TR_TZ).strftime("%Y%m%d_%H%M"),
        "df": tablo.tablo_olustur(satirlar),
        "metin": baslik + "\n\n".join(tum_metinler) + son_not,
        "basarisiz": basarisiz,
        "toplam": len(liste),
    }

# ==================== SONUÇ GÖSTERİMİ ====================
def sonuc_goster(s):
    """Kayıtlı sonucu gösterir: indirme seçenekleri, tablo (başlıklar üstte), sütun açıklamaları (altta), ayrıntılı metin."""
    if not s:
        return
    df = s["df"]
    st.success(f"✅ {s['baslik']} hazır! ({len(df)} satır)  |  Veri çekim zamanı: {s['zaman']}")
    if s["basarisiz"]:
        st.warning(f"⚠️ Veri alınamayan hisseler: {', '.join(s['basarisiz'])}")

    # --- indirme ---
    c1, c2, c3, c4 = st.columns([2, 2, 2, 2])
    with c1:
        bicim_ad = st.selectbox("CSV biçimi", ["Excel (Türkçe): ayırıcı ; ondalık ,",
                                               "Uluslararası: ayırıcı , ondalık ."], index=0)
    with c2:
        aciklama_ekle = st.checkbox("CSV'ye açıklamaları ekle (tablonun altına)", value=True)
    bicim = "tr" if bicim_ad.startswith("Excel") else "uluslararasi"
    csv_baytlari = tablo.csv_olustur(df, aciklamalar=aciklama_ekle, bicim=bicim, zaman=s["zaman"])
    with c3:
        indir_butonu(label="⬇️ CSV indir", data=csv_baytlari, file_name=f"{s['dosya']}_{s['damga']}.csv",
                     mime="text/csv", key="csv_indir")
    with c4:
        md_indir_butonu(s["baslik"], s["metin"], s["dosya"], "md_indir", s["zaman"], s["damga"])

    # --- tablo: başlıklar üstte, her satır bir hisse; sütun başlığına tıklayınca sıralanır ---
    st.subheader("📋 Tablo")
    st.dataframe(df.set_index("Sembol"), height=min(740, 60 + 36 * len(df)))

    # --- açıklamalar tablonun altında ---
    st.subheader("ℹ️ Sütun açıklamaları")
    st.dataframe(tablo.aciklama_tablosu(df).set_index("Sütun"), height=min(740, 60 + 36 * len(df.columns)))
    st.caption(tablo.DOGRULAMA_NOTU)

    # --- ayrıntılı metin (yapay zekaya yapıştırmak için) ---
    if st.checkbox("Ayrıntılı metin çıktısını göster (yapay zekaya yapıştırmak için)", value=len(df) == 1):
        st.info("👇 Sağ üstteki **kopyala ikonuna** tıkla, sonra yapay zekaya yapıştır.")
        st.code(rapor.kopya_metni(s["metin"]), language=None)

# ==================== GİRİŞ ====================
col1, col2 = st.columns([3, 1])
with col1:
    sembol_input = st.text_input("Hisse Sembolü", value="AKBNK",
                                 placeholder="Örn: AKBNK, KCHOL, THYAO")
with col2:
    periyot = st.selectbox("Periyot", ["1y", "2y", "5y"], index=1)

analiz_btn   = st.button("🔍 Tek Hisse Analiz Et", type="primary", use_container_width=True)
bist30_btn   = st.button("📊 BIST 30'u Tara", use_container_width=True)
bist100_btn  = st.button("📊 BIST 100'ü Tara", use_container_width=True)

# Sonuç, indirme/ayar değiştirince sayfa yeniden çalışsa da kaybolmasın diye session_state'te tutulur
if analiz_btn and sembol_input:
    ad = sembol_input.strip().upper()
    with st.spinner(f"⏳ {ad} verisi çekiliyor..."):
        try:
            metin, satir = analiz_et(tek_hisse(sembol_input.strip().upper(), periyot))
        except veri.VeriHatasi as e:
            st.session_state["sonuc"] = None
            st.error(f"❌ {ad} analiz edilemedi: {e}")
        else:
            st.session_state["sonuc"] = {
                "baslik": f"{ad} Analiz", "dosya": ad, "zaman": satir["Çekim Zamanı"],
                "damga": datetime.now(veri.TR_TZ).strftime("%Y%m%d_%H%M"),
                "df": tablo.tablo_olustur([satir]), "metin": metin, "basarisiz": [], "toplam": 1,
            }
elif bist30_btn:
    st.session_state["sonuc"] = tarama_yap(BIST30, "BIST 30", periyot, bekleme=0.3)
elif bist100_btn:
    st.session_state["sonuc"] = tarama_yap(BIST100, "BIST 100", periyot, bekleme=0.5)
elif analiz_btn:
    st.warning("⚠️ Lütfen bir hisse sembolü gir.")

sonuc_goster(st.session_state.get("sonuc"))
