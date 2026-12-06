#!/usr/bin/env python3
"""Vezir Knowledge-Graph hafıza (Ek Sistem 2).
RAG'in ÜSTÜNE ilişki grafiği: kişi ↔ proje ↔ karar ↔ para. Deterministik çıkarım
(CRM/yasam.json + epizodik.md + Desktop projeleri), yerel JSON, dış bağımlılık yok.
RAG'e dokunmaz (ayrı .vezir_graf.json). with_memory soruda geçen düğümün ilişkilerini çeker.

İnşa:  python3 vezir_graf.py insa
Sorgu: python3 vezir_graf.py komsu "elite-istanbul"   |   metin "elite-istanbul durumu"
"""
import json, os, re

def _gecer(kelime, metin):
    """Kelime sınırıyla eşleşme — 'base' kelimesi 'Supabase' içinde eşleşmesin."""
    if not kelime or len(kelime) < 3: return False
    return re.search(r"(?<![\wğüşıöçĞÜŞİÖÇ])" + re.escape(kelime.lower()) + r"(?![\wğüşıöçĞÜŞİÖÇ])", metin.lower()) is not None

VEZIR = os.path.dirname(os.path.abspath(__file__))
HOME  = os.path.expanduser("~")
GRAF  = os.path.join(VEZIR, ".vezir_graf.json")
CRM   = os.path.join(VEZIR, "hafiza", "yasam.json")
EPIZ  = os.path.join(VEZIR, "hafiza", "epizodik.md")

def _proje_adlari():
    desk = os.path.join(HOME, "Desktop"); out = []
    try:
        for d in sorted(os.listdir(desk)):
            if os.path.isdir(os.path.join(desk, d)) and len(d) >= 3 and not d.startswith(".") and d != "Vezir":
                out.append(d)
    except Exception: pass
    return out

def insa():
    dugum, kenar = {}, []
    def nd(ad, tip):
        if ad and str(ad).strip(): dugum[str(ad).strip()] = tip
    def ke(a, r, b):
        if a and b and str(a).strip() and str(b).strip(): kenar.append([str(a).strip(), r, str(b).strip()])
    projeler = _proje_adlari()
    for p in projeler: nd(p, "proje")
    try: d = json.load(open(CRM))
    except Exception: d = {}
    for k in d.get("kisiler", []):
        nd(k.get("ad"), "kisi")
        if k.get("firma"): nd(k["firma"], "firma"); ke(k["ad"], "çalışır", k["firma"])
    for f in d.get("firsatlar", []):
        nd(f.get("baslik"), "fırsat")
        if f.get("kisi"): ke(f.get("kisi"), "fırsatı", f.get("baslik"))
        blob = (str(f.get("baslik", "")) + " " + str(f.get("kisi", ""))).lower()
        for p in projeler:
            if _gecer(p, blob): ke(f.get("baslik"), "ilgili", p)
        if f.get("deger"): ke(f.get("baslik"), "değer", str(f["deger"]))
    for t in d.get("takipler", []):
        if t.get("kim"): ke(t["kim"], "takip", t.get("ne", ""))
    for g in d.get("gelir", []):
        src = "gelir:" + str(g.get("kaynak") or "?"); nd(src, "gelir")
        blob = (str(g.get("kaynak", "")) + " " + str(g.get("not", ""))).lower()
        for p in projeler:
            if _gecer(p, blob): ke(src, "kaynak", p)
    try:
        for line in open(EPIZ, errors="ignore"):
            line = line.strip()
            if line.startswith("- 20"):
                etiket = line[2:48].strip()
                nd(etiket, "karar")
                for p in projeler:
                    if _gecer(p, line): ke(etiket, "ilgili", p)
    except Exception: pass
    json.dump({"dugum": dugum, "kenar": kenar}, open(GRAF, "w"), ensure_ascii=False)
    return len(dugum), len(kenar)

def _load():
    try: return json.load(open(GRAF))
    except Exception: return {"dugum": {}, "kenar": []}

def komsular(ad):
    g = _load(); ad = ad.strip().lower(); out = []
    for a, r, b in g["kenar"]:
        if ad in a.lower(): out.append(f"{a} —{r}→ {b}")
        elif ad in b.lower(): out.append(f"{b} ←{r}— {a}")
    return out

def graf_metin(sorgu, k=8):
    """Soruda geçen bilinen düğümlerin ilişkilerini metin olarak döndür (with_memory için)."""
    g = _load(); s = (sorgu or "").lower(); hit = []
    for ad in g["dugum"]:
        if len(ad) >= 3 and _gecer(ad, s):
            hit += komsular(ad)
    seen = []
    for x in hit:
        if x not in seen: seen.append(x)
    return seen[:k]

if __name__ == "__main__":
    import sys
    a = sys.argv[1] if len(sys.argv) > 1 else ""
    if a == "insa": print("✅ graf:", insa(), "(düğüm, kenar)")
    elif a == "komsu": print("\n".join(komsular(" ".join(sys.argv[2:]))) or "(bağ yok)")
    elif a == "metin": print("\n".join(graf_metin(" ".join(sys.argv[2:]))) or "(ilgili bağ yok)")
    else: print("kullanım: insa | komsu <ad> | metin <sorgu>")
