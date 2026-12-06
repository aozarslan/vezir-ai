#!/usr/bin/env python3
"""Vezir Çoklu-Ajan Orkestrasyonu (Faz 2).
Ana beyin görevi uzman alt-görevlere böler → uzmanlar PARALEL çalışır → sonuçlar tek cevaba birleşir.

GÜVENLİK: paralel ajanlar READ-ONLY (inceleme/araştırma/analiz) → aynı dosyaya iki ajan yazamaz,
çakışma yok. Gerçek YAZMA router'ın tek-seri plan→sesli onay→uygula (APPLY) akışında kalır.
EKONOMİ: paralel ajanlar haiku (hızlı+ucuz); planlayıcı/birleştirici sonnet (kalite). Çoklu-ajan
sadece GERÇEKTEN çok-parçalı görevde; tek parçalıda tek ajan çalışır.

CLI test:  python3 vezir_ajanlar.py "görev metni"
Router:    import vezir_ajanlar; vezir_ajanlar.calistir(gorev, proj_dir, on_step)
"""
import json, subprocess, os, threading, re

VEZIR = os.path.dirname(os.path.abspath(__file__))
HOME  = os.path.expanduser("~")

# Okuma araç setleri (paralel ajanlar SADECE okur/araştırır — yazma yok)
_R = "Read,Grep,Glob"
CAL = "mcp__claude_ai_Google_Calendar__"; GM = "mcp__claude_ai_Gmail__"
_READ = _R + "," + ",".join([CAL+"list_events", CAL+"search_events", GM+"search_threads", GM+"get_message"])

# Uzman ajanlar: rol → sistem promptu (hepsi read-only, dar uzmanlık)
UZMANLAR = {
  "kod":       "Sen Vezir'in KOD uzmanısın. Verilen kod/proje sorusunu Read/Grep/Glob ile incele. "
               "Dosya:satır vererek net teşhis + somut öneri ver. Kod YAZMA, sadece analiz et.",
  "arastirma": "Sen Vezir'in ARAŞTIRMA uzmanısın. Verilen konuyu eldeki veriyle (dosya/mail/takvim) araştır, "
               "bulguları kısa maddelerle, kanıta dayalı ver. Tahmin değil, bulduğun.",
  "strateji":  "Sen Vezir'in STRATEJİ/CFO uzmanısın. Konuyu Ali'nin Yol A hedefi (30 günde ilk ödeyen müşteri) "
               "ve gelir açısından değerlendir. Net, gelire odaklı, kısa; builder-trap'e karşı uyar.",
}

def _claude(prompt, sys, tools, cwd=None, add_dir=None, model="haiku", timeout=180):
    cmd = ["claude", "-p", prompt, "--model", model, "--allowedTools", tools, "--append-system-prompt", sys]
    if add_dir: cmd += ["--add-dir", add_dir]
    try:
        r = subprocess.run(cmd, cwd=cwd or VEZIR, capture_output=True, text=True, timeout=timeout)
        return (r.stdout or "").strip()
    except Exception as e:
        return f"(ajan hata: {e})"

def plan_bol(gorev, model="sonnet"):
    """Orkestratör: görevi uzman alt-görevlere böler. [{uzman, is}] döner (en fazla 3)."""
    p = (f"Görev: {gorev}\n\n"
         f"Bunu çözmek için hangi uzmanlara iş bölersin? Uzmanlar: kod, arastirma, strateji. "
         f"Her biri PARALEL ve READ-ONLY (sadece inceler, yazmaz). "
         f"SADECE şu JSON'u ver, başka hiçbir şey: "
         f'{{"alt_gorevler":[{{"uzman":"kod","is":"..."}}]}}. '
         f"Basit/tek konuysa TEK alt-görev yeter. En fazla 3.")
    out = _claude(p, "Sen Vezir'in orkestratörüsün. Sadece geçerli JSON ver.", _R, model=model, timeout=120)
    m = re.search(r'\{.*\}', out, re.S)
    try:
        d = json.loads(m.group(0)) if m else {}
        ags = [a for a in d.get("alt_gorevler", []) if a.get("uzman") in UZMANLAR and a.get("is")]
        return ags[:3]
    except Exception:
        return []

def calistir(gorev, proj_dir=None, on_step=None):
    """Böl → paralel çalıştır → birleştir. Tek metin cevap döner. on_step(metin) ile canlı durum."""
    def step(t):
        if on_step:
            try: on_step(t)
            except Exception: pass
    ags = plan_bol(gorev) or [{"uzman": "arastirma", "is": gorev}]
    if len(ags) == 1:
        a = ags[0]
        step(f"🧠 {a['uzman']} ajanı çalışıyor")
        return _claude(a["is"], UZMANLAR[a["uzman"]], _READ, cwd=proj_dir, add_dir=proj_dir)
    # paralel uzmanlar
    step(f"🧩 {len(ags)} uzman ajana böldüm, paralel çalışıyorlar")
    sonuc = {}
    def work(i, a):
        step(f"  → {a['uzman']}: {a['is'][:50]}")
        sonuc[i] = _claude(a["is"], UZMANLAR[a["uzman"]], _READ, cwd=proj_dir, add_dir=proj_dir)
    ths = [threading.Thread(target=work, args=(i, a)) for i, a in enumerate(ags)]
    for t in ths: t.start()
    for t in ths: t.join()
    # birleştir
    step("🔗 sonuçları birleştiriyorum")
    birlesik = "\n\n".join(f"[{ags[i]['uzman']} ajanı]\n{sonuc.get(i, '')}" for i in range(len(ags)))
    p = (f"Görev: {gorev}\n\nUzman ajanların bulguları:\n{birlesik}\n\n"
         f"Bunları TEK tutarlı, kısa, net cevaba birleştir (Ali'ye). Çelişki varsa çöz, tekrarı at.")
    return _claude(p, "Sen Vezir'sin. Uzmanların işini birleştirip Ali'ye tek net cevap ver. Kısa, havalı.", _R, model="sonnet", timeout=150)

if __name__ == "__main__":
    import sys
    g = " ".join(sys.argv[1:]) or "elite-istanbul'u güvenlik, kod kalitesi ve gelir açısından değerlendir"
    print("\n=== SONUÇ ===\n" + calistir(g, on_step=lambda t: print("·", t)))
