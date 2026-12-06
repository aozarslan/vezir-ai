#!/usr/bin/env python3
"""Vezir Karınca Ordusu (Ürün Fabrikası aşama 3) — çok-proje görev kuyruğu + paralel keşif/plan.
Birden fazla projede iş biriktir; Vezir hepsini PARALEL (read-only) planlar, tek yerden görürsün.
GÜVENLİK: paralel aşama yalnız KEŞİF/PLAN (dosya yazmaz → çakışma yok). Uygulama, her iş için ayrı ayrı
sesli onaylı görev modunda ('görev: <proje> <iş>' + 'onaylıyorum'). Otonom paralel YAZMA yok.
EKONOMİ: paralel plan = N× claude çağrısı; ordu'yu gerçekten çok-parçalı işte kullan.

CLI: python3 vezir_ordu.py ekle "proje | iş"  |  liste  |  planla
"""
import json, os, threading, subprocess

VEZIR = os.path.dirname(os.path.abspath(__file__))
ORDU  = os.path.join(VEZIR, "hafiza", "ordu.json")
_R    = "Read,Grep,Glob"

def _load():
    try: return json.load(open(ORDU))
    except Exception: return []
def _save(q):
    os.makedirs(os.path.dirname(ORDU), exist_ok=True)
    json.dump(q, open(ORDU, "w"), ensure_ascii=False, indent=1)

def ekle(s):
    p = [x.strip() for x in s.split("|")]
    proje, isim = (p + ["", ""])[:2]
    if not isim: proje, isim = "", (proje or isim)
    q = _load(); q.append({"proje": proje, "is": isim, "durum": "bekliyor"}); _save(q)
    return f"🐜 orduya eklendi: " + (f"[{proje}] " if proje else "") + isim

def liste():
    q = _load()
    if not q: return "Ordu boş. 'ordu ekle: <proje> | <iş>' ile görev ekle."
    ik = {"bekliyor": "⏳", "planlandı": "📋", "bitti": "✅"}
    return "🐜 Karınca Ordusu:\n" + "\n".join(
        f"{i+1}. {ik.get(g.get('durum'),'•')} " + (f"[{g.get('proje')}] " if g.get('proje') else "") + g.get("is", "")
        for i, g in enumerate(q))

def _find_proj(ad):
    if not ad: return VEZIR
    desk = os.path.expanduser("~/Desktop"); t = ad.lower()
    try:
        for d in sorted(os.listdir(desk)):
            if os.path.isdir(os.path.join(desk, d)) and len(d) >= 3 and d.lower() in t:
                return os.path.join(desk, d)
    except Exception: pass
    return desk

def _plan_one(g):
    proj = _find_proj(g.get("proje", ""))
    pr = (f"Görev: {g.get('is','')}\nProje: {g.get('proje','') or '(genel)'}\n"
          f"SADECE OKUYARAK 2-4 maddelik kısa uygulama planı çıkar (hiçbir şey yazma/çalıştırma). "
          f"Riskli/geri-dönüşsüz adımı ⚠️ ile işaretle.")
    try:
        r = subprocess.run(["claude", "-p", pr, "--model", "sonnet", "--allowedTools", _R,
                            "--add-dir", proj, "--append-system-prompt",
                            "Sen Vezir, kıdemli geliştirici. Sadece plan, read-only. Kısa, net, Türkçe."],
                           cwd=proj, capture_output=True, text=True, timeout=180)
        return (r.stdout or "").strip() or "(plan boş)"
    except Exception as e:
        return f"(plan hata: {e})"

def planla(on_step=None):
    """Kuyruktaki 'bekliyor' görevleri PARALEL (read-only) planlar; her birinin planını döndürür + durumu günceller."""
    def step(t):
        if on_step:
            try: on_step(t)
            except Exception: pass
    q = _load(); bek = [g for g in q if g.get("durum") == "bekliyor"]
    if not bek: return "Planlanacak bekleyen görev yok. 'ordu ekle: ...' ile ekle."
    step(f"🐜 {len(bek)} karınca paralel keşfe çıkıyor (read-only)…")
    planlar = {}
    def work(i, g):
        step(f"  → [{g.get('proje') or 'genel'}] {g.get('is','')[:40]}")
        planlar[i] = _plan_one(g)
    ths = [threading.Thread(target=work, args=(i, g)) for i, g in enumerate(bek)]
    for t in ths: t.start()
    for t in ths: t.join()
    for g in bek: g["durum"] = "planlandı"
    _save(q)
    out = ["🐜 Ordu planları (uygulamak için her biri: 'görev: <proje> <iş>' + 'onaylıyorum'):"]
    for i, g in enumerate(bek):
        out.append(f"\n━━ [{g.get('proje') or 'genel'}] {g.get('is','')}\n{planlar.get(i,'')}")
    return "\n".join(out)

if __name__ == "__main__":
    import sys
    a = sys.argv[1] if len(sys.argv) > 1 else ""
    arg = " ".join(sys.argv[2:])
    if a == "ekle": print(ekle(arg))
    elif a == "liste": print(liste())
    elif a == "planla": print(planla(on_step=lambda t: print("·", t)))
    else: print("kullanım: ekle \"<proje> | <iş>\" | liste | planla")
