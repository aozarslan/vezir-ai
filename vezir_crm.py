#!/usr/bin/env python3
"""Vezir Yaşam/CRM katmanı (Faz 4a) — kişiler, fırsatlar/müşteriler, takipler, günlük: yerel JSON.
Vezir biriktirdikçe seni daha iyi tanır (RAG indeksler) + geciken takipleri proaktif hatırlatır.
Tamamen yerel, dış bağımlılık yok, geri alınabilir.

CLI:  python3 vezir_crm.py add-kisi "Ad | firma | ilişki | not"
      python3 vezir_crm.py add-firsat "Başlık | kişi | durum | değer | sonraki adım | 2026-11-05"
      python3 vezir_crm.py add-takip "Ne yapılacak | kim | 2026-11-03"
      python3 vezir_crm.py add-gunluk "serbest metin"
      python3 vezir_crm.py list [kisiler|firsatlar|takipler|gunluk]
      python3 vezir_crm.py geciken        # tarihi geçmiş, yapılmamış takip/fırsat
"""
import json, os, sys, datetime, re

VEZIR = os.path.dirname(os.path.abspath(__file__))
CRM   = os.path.join(VEZIR, "hafiza", "yasam.json")
BUGUN = lambda: datetime.date.today().isoformat()
_BOS  = {"kisiler": [], "firsatlar": [], "takipler": [], "gunluk": [],
         "gelir": [], "gider": [], "abonelikler": [], "bakiye": [], "kararlar": [], "hedefler": []}

def _load():
    try:
        d = json.load(open(CRM));
        for k in _BOS: d.setdefault(k, [])
        return d
    except Exception:
        return {k: [] for k in _BOS}

def _save(d):
    os.makedirs(os.path.dirname(CRM), exist_ok=True)
    json.dump(d, open(CRM, "w"), ensure_ascii=False, indent=1)

def _parcala(s, n):
    p = [x.strip() for x in s.split("|")]
    return (p + [""] * n)[:n]

def add_kisi(s):
    ad, firma, iliski, not_ = _parcala(s, 4)
    d = _load(); d["kisiler"].append({"ad": ad, "firma": firma, "iliski": iliski, "not": not_,
                                       "son_temas": BUGUN(), "t": BUGUN()}); _save(d)
    return f"👤 kişi eklendi: {ad}" + (f" ({firma})" if firma else "")

def add_firsat(s):
    baslik, kisi, durum, deger, adim, tarih = _parcala(s, 6)
    d = _load(); d["firsatlar"].append({"baslik": baslik, "kisi": kisi, "durum": durum or "yeni",
        "deger": deger, "sonraki_adim": adim, "sonraki_tarih": tarih, "t": BUGUN()}); _save(d)
    return f"💼 fırsat eklendi: {baslik}" + (f" — {durum or 'yeni'}" if durum else "")

def add_takip(s):
    ne, kim, tarih = _parcala(s, 3)
    d = _load(); d["takipler"].append({"ne": ne, "kim": kim, "tarih": tarih, "yapildi": False, "t": BUGUN()}); _save(d)
    return f"⏰ takip eklendi: {ne}" + (f" → {tarih}" if tarih else "")

def add_gunluk(s):
    d = _load(); d["gunluk"].append({"metin": s.strip(), "t": datetime.datetime.now().strftime("%Y-%m-%d %H:%M")}); _save(d)
    return "📓 günlüğe işlendi"

# --- Karar Günlüğü (özgün eklenti 1): karar + gerekçe + beklenti → sonuç takibi → ikiz öğrenir ---
def add_karar(s):
    karar, gerekce, beklenti = _parcala(s, 3)
    gerekce = re.sub(r"^\s*çünkü\s+", "", gerekce, flags=re.I) if gerekce else gerekce
    d = _load(); d["kararlar"].append({"karar": karar, "gerekce": gerekce, "beklenti": beklenti,
        "sonuc": "", "t": BUGUN()}); _save(d)
    return f"🧭 karar kaydedildi: {karar}" + (f" — çünkü {gerekce}" if gerekce else "") + "\n(birkaç gün sonra sonucunu sorarım)"

def karar_sonuc(karar_metni, sonuc):
    """Bir kararın sonucunu işaretle (ikiz için en değerli veri)."""
    d = _load(); km = karar_metni.strip().lower()
    for k in d["kararlar"]:
        if km in k.get("karar", "").lower() and not k.get("sonuc"):
            k["sonuc"] = sonuc.strip(); k["sonuc_t"] = BUGUN(); _save(d)
            return f"✓ '{k['karar']}' kararının sonucu kaydedildi. Bundan öğreniyorum."
    return "O karar bulunamadı (ya da sonucu zaten var). 'kararlarım' ile listele."

# --- Hedef geri-sayım + hesap sorma (özgün eklenti 2) ---
def add_hedef(s):
    ad, tarih = _parcala(s, 2)
    d = _load(); d["hedefler"].append({"ad": ad, "tarih": tarih, "t": BUGUN(), "durum": "açık"}); _save(d)
    return f"🎯 ana hedef: {ad}" + (f" → {tarih}" if tarih else "")

def hedef_durum():
    import datetime as _dt
    d = _load(); acik = [h for h in d.get("hedefler", []) if h.get("durum") != "kapandı"]
    if not acik: return "Henüz ana hedef yok. 'hedef koy: ilk ödeyen müşteri, 2026-11-29' de."
    L = []
    for h in acik:
        s = f"🎯 {h['ad']}"
        if h.get("tarih"):
            try:
                kalan = (_dt.date.fromisoformat(h["tarih"]) - _dt.date.fromisoformat(BUGUN())).days
                s += f" → {kalan} gün kaldı" if kalan >= 0 else f" → {-kalan} gün GECİKTİ"
            except Exception: pass
        L.append(s)
    L.append("👉 Bugünkü TEK hamlen ne? (dağılma, en çok yaklaştıranı yap)")
    return "\n".join(L)

def bekleyen_hedefler():
    """Yaklaşan/geçmiş hedef deadline → proaktif hesap sorma."""
    import datetime as _dt; bugun = BUGUN(); out = []
    for h in _load().get("hedefler", []):
        if h.get("durum") == "kapandı" or not h.get("tarih"): continue
        try: kalan = (_dt.date.fromisoformat(h["tarih"]) - _dt.date.fromisoformat(bugun)).days
        except Exception: continue
        if kalan <= 7:
            out.append({"tip": "risk" if kalan <= 2 else "firsat",
                        "metin": f"Hedef '{h['ad']}': {kalan} gün kaldı — bugün ne yapacaksın?" if kalan >= 0 else f"Hedef '{h['ad']}' {-kalan} gün gecikti — yeni tarih/aksiyon?",
                        "proje": "", "onem": "yuksek" if kalan <= 2 else "orta", "t": bugun})
    return out

def bekleyen_kararlar(gun=4):
    """Sonucu girilmemiş + üzerinden 'gun' geçmiş kararlar → 'nasıl gitti?' diye sor (proaktif)."""
    import datetime as _dt; bugun = BUGUN(); out = []
    for k in _load().get("kararlar", []):
        if k.get("sonuc"): continue
        try: kalan = (_dt.date.fromisoformat(bugun) - _dt.date.fromisoformat(k.get("t", bugun))).days
        except Exception: kalan = 0
        if kalan >= gun:
            out.append({"tip": "firsat", "metin": f"'{k['karar']}' kararı {kalan} gün önceydi — nasıl gitti? ('karar sonuç: ... = ...' ile yaz)",
                        "proje": "", "onem": "orta", "t": bugun})
    return out

# --- Finans (Faz 4c): manuel gelir-gider + abonelik, yerel ---
def _sayi(s):
    """Serbest metinden ilk sayıyı çek (TL varsayılan). '1500', '1.500', '500 TL' → float."""
    import re
    s = (s or "").replace(".", "").replace(",", ".")
    m = re.search(r"\d+(?:\.\d+)?", s)
    try: return float(m.group(0)) if m else 0.0
    except Exception: return 0.0

def add_gelir(s):
    miktar, kaynak, not_ = _parcala(s, 3)
    d = _load(); d["gelir"].append({"miktar": _sayi(miktar), "ham": miktar, "kaynak": kaynak, "not": not_, "t": BUGUN()}); _save(d)
    return f"🟢 gelir: {miktar}" + (f" ({kaynak})" if kaynak else "")

def add_gider(s):
    miktar, kategori, not_ = _parcala(s, 3)
    d = _load(); d["gider"].append({"miktar": _sayi(miktar), "ham": miktar, "kategori": kategori, "not": not_, "t": BUGUN()}); _save(d)
    return f"🔴 gider: {miktar}" + (f" ({kategori})" if kategori else "")

def add_abonelik(s):
    ad, miktar, periyot, sonraki = _parcala(s, 4)
    d = _load(); d["abonelikler"].append({"ad": ad, "miktar": _sayi(miktar), "ham": miktar,
        "periyot": periyot or "aylık", "sonraki_odeme": sonraki, "t": BUGUN()}); _save(d)
    return f"🔁 abonelik: {ad} {miktar}" + (f" → {sonraki}" if sonraki else "")

def _bu_ay(items):
    ay = BUGUN()[:7]
    return [x for x in items if str(x.get("t", "")).startswith(ay)]

def finans_ozet():
    d = _load()
    g_ay = sum(x.get("miktar", 0) for x in _bu_ay(d["gelir"]))
    h_ay = sum(x.get("miktar", 0) for x in _bu_ay(d["gider"]))
    abo_aylik = sum(x.get("miktar", 0) for x in d["abonelikler"] if (x.get("periyot") or "").startswith("ay"))
    net = g_ay - h_ay
    satir = [f"📊 Bu ay: 🟢 gelir {g_ay:.0f} · 🔴 gider {h_ay:.0f} · net {net:+.0f} TL"]
    if d["abonelikler"]:
        satir.append(f"🔁 Aktif abonelik yükü: ~{abo_aylik:.0f} TL/ay")
    return "\n".join(satir)

# --- Para Beyni (Faz 4c+): banka bakiyesi (manuel), hedef, zengin rapor, israf ---
def add_bakiye(s):
    hesap, tutar = _parcala(s, 2)
    d = _load(); d["bakiye"].append({"hesap": hesap or "ana", "tutar": _sayi(tutar), "ham": tutar, "t": BUGUN()}); _save(d)
    return f"🏦 bakiye güncellendi: {hesap or 'ana'} = {tutar}"

def _son_bakiyeler(d):
    """Her hesabın EN SON kaydı → {hesap: tutar}."""
    son = {}
    for b in d.get("bakiye", []):
        son[b.get("hesap", "ana")] = b.get("tutar", 0)
    return son

def set_hedef(s):
    d = _load(); d["gelir_hedefi"] = _sayi(s); _save(d)
    return f"🎯 aylık gelir hedefi: {d['gelir_hedefi']:.0f} TL"

def _kategori_toplam(items):
    k = {}
    for x in items:
        key = (x.get("kategori") or "diğer").strip() or "diğer"
        k[key] = k.get(key, 0) + x.get("miktar", 0)
    return sorted(k.items(), key=lambda kv: -kv[1])

def para_raporu():
    d = _load()
    g_ay = sum(x.get("miktar", 0) for x in _bu_ay(d["gelir"]))
    h_ay = sum(x.get("miktar", 0) for x in _bu_ay(d["gider"]))
    net = g_ay - h_ay
    abo = [a for a in d["abonelikler"]]
    abo_aylik = sum(a.get("miktar", 0) for a in abo if (a.get("periyot") or "").startswith("ay"))
    bak = _son_bakiyeler(d); toplam_bak = sum(bak.values())
    hedef = d.get("gelir_hedefi", 0)
    ay = BUGUN()[:7]
    L = [f"💰 PARA RAPORU — {ay}"]
    if bak: L.append("🏦 Bakiye: " + " · ".join(f"{h}: {t:.0f}" for h, t in bak.items()) + f"  (toplam {toplam_bak:.0f} TL)")
    L.append(f"📊 Bu ay: 🟢 {g_ay:.0f} gelir · 🔴 {h_ay:.0f} gider · net {net:+.0f} TL")
    if hedef:
        oran = (g_ay / hedef * 100) if hedef else 0
        L.append(f"🎯 Hedef {hedef:.0f} TL → %{oran:.0f} (kalan {max(hedef-g_ay,0):.0f} TL)")
    kt = _kategori_toplam(_bu_ay(d["gider"]))
    if kt: L.append("🔎 En büyük gider: " + " · ".join(f"{k} {v:.0f}" for k, v in kt[:3]))
    if abo:
        L.append(f"🔁 {len(abo)} abonelik ~{abo_aylik:.0f} TL/ay → yılda {abo_aylik*12:.0f} TL")
        L.append("💡 İsraf avcısı: aşağıdakileri gözden geçir, kullanmadığını kes:")
        for a in sorted(abo, key=lambda x: -x.get("miktar", 0))[:4]:
            L.append(f"   • {a.get('ad','')} {a.get('ham','')}/{a.get('periyot','ay')}")
    if net < 0: L.append("⚠️ Bu ay gider geliri aştı — önce israfı kes, sonra satışa yüklen.")
    return "\n".join(L)

def geciken(bugun=None):
    """Tarihi geçmiş, yapılmamış takipler + sonraki_tarih'i geçmiş açık fırsatlar."""
    bugun = bugun or BUGUN(); d = _load(); out = []
    for t in d["takipler"]:
        if not t.get("yapildi") and t.get("tarih") and t["tarih"] < bugun:
            out.append({"tip": "risk", "metin": f"Geciken takip: {t['ne']}" + (f" ({t['kim']})" if t.get("kim") else ""),
                        "proje": "", "onem": "yuksek", "t": bugun})
    for f in d["firsatlar"]:
        if f.get("durum") not in ("kazanıldı", "kaybedildi") and f.get("sonraki_tarih") and f["sonraki_tarih"] < bugun:
            out.append({"tip": "firsat", "metin": f"'{f['baslik']}' fırsatında adım gecikti: {f.get('sonraki_adim','ilerlet')}",
                        "proje": "", "onem": "orta", "t": bugun})
    # yaklaşan/geçmiş abonelik ödemeleri (7 gün içinde) → finansal risk
    import datetime as _dt
    for a in d.get("abonelikler", []):
        so = a.get("sonraki_odeme")
        if not so: continue
        try: kalan = (_dt.date.fromisoformat(so) - _dt.date.fromisoformat(bugun)).days
        except Exception: continue
        if kalan <= 7:
            durum = "GECİKTİ" if kalan < 0 else f"{kalan} gün kaldı"
            out.append({"tip": "risk", "metin": f"Abonelik ödemesi: {a.get('ad','')} {a.get('ham','')} ({durum})",
                        "proje": "", "onem": "yuksek" if kalan < 0 else "orta", "t": bugun})
    out += bekleyen_kararlar()   # Karar Günlüğü: sonucu beklenen kararları da gündeme getir
    out += bekleyen_hedefler()   # Hedef: yaklaşan deadline → hesap sorma
    return out

def ozet():
    d = _load(); g = geciken()
    acik = [f for f in d["firsatlar"] if f.get("durum") not in ("kazanıldı", "kaybedildi")]
    return (f"👤 {len(d['kisiler'])} kişi · 💼 {len(acik)} açık fırsat · "
            f"⏰ {sum(1 for t in d['takipler'] if not t.get('yapildi'))} bekleyen takip"
            + (f" · 🔴 {len(g)} geciken!" if g else ""))

def rag_metin():
    """RAG'in indeksleyeceği düz metin (vezir_rag bunu çağırır)."""
    d = _load(); satir = []
    for k in d["kisiler"]:
        satir.append(f"Kişi: {k['ad']} {k.get('firma','')} — {k.get('iliski','')} {k.get('not','')}".strip())
    for f in d["firsatlar"]:
        satir.append(f"Fırsat: {f['baslik']} ({f.get('durum','')}) kişi:{f.get('kisi','')} değer:{f.get('deger','')} sonraki:{f.get('sonraki_adim','')} {f.get('sonraki_tarih','')}".strip())
    for t in d["takipler"]:
        satir.append(f"Takip: {t['ne']} {t.get('kim','')} {t.get('tarih','')} {'✓' if t.get('yapildi') else 'bekliyor'}".strip())
    for g in d["gunluk"][-30:]:
        satir.append(f"Günlük ({g.get('t','')}): {g.get('metin','')}")
    for x in d.get("gelir", [])[-20:]:
        satir.append(f"Gelir: {x.get('ham','')} {x.get('kaynak','')} {x.get('not','')} ({x.get('t','')})".strip())
    for x in d.get("gider", [])[-20:]:
        satir.append(f"Gider: {x.get('ham','')} {x.get('kategori','')} {x.get('not','')} ({x.get('t','')})".strip())
    for a in d.get("abonelikler", []):
        satir.append(f"Abonelik: {a.get('ad','')} {a.get('ham','')} {a.get('periyot','')} sonraki:{a.get('sonraki_odeme','')}".strip())
    _b = _son_bakiyeler(d)
    if _b: satir.append("Bakiye: " + ", ".join(f"{h}={t:.0f}" for h, t in _b.items()))
    if d.get("gelir_hedefi"): satir.append(f"Aylık gelir hedefi: {d['gelir_hedefi']:.0f} TL")
    for k in d.get("kararlar", []):
        satir.append(f"Karar ({k.get('t','')}): {k.get('karar','')} — gerekçe: {k.get('gerekce','')} — sonuç: {k.get('sonuc','') or 'bekliyor'}")
    return "\n".join(satir)

if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else ""
    arg = " ".join(sys.argv[2:])
    if a == "add-kisi":     print(add_kisi(arg))
    elif a == "add-firsat": print(add_firsat(arg))
    elif a == "add-takip":  print(add_takip(arg))
    elif a == "add-gunluk": print(add_gunluk(arg))
    elif a == "add-gelir":  print(add_gelir(arg))
    elif a == "add-gider":  print(add_gider(arg))
    elif a == "add-abonelik": print(add_abonelik(arg))
    elif a == "finans":     print(finans_ozet())
    elif a == "add-bakiye": print(add_bakiye(arg))
    elif a == "set-hedef":  print(set_hedef(arg))
    elif a == "rapor":      print(para_raporu())
    elif a == "add-karar":  print(add_karar(arg))
    elif a == "add-hedef":  print(add_hedef(arg))
    elif a == "hedef":      print(hedef_durum())
    elif a == "geciken":    print(json.dumps(geciken(), ensure_ascii=False, indent=1))
    elif a == "list":       print(json.dumps(_load().get(arg) if arg else _load(), ensure_ascii=False, indent=1))
    elif a == "ozet":       print(ozet())
    else: print(__doc__)
