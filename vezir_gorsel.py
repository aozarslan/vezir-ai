#!/usr/bin/env python3
"""Vezir Görsel Yakalama — Chrome headless ile bir URL'nin ekran görüntüsü.
Vezir UI öz-doğrulamasında kullanır: screenshot al → Read ile GÖR → bozuksa düzelt.
Ekstra kütüphane yok (Chrome zaten kurulu).
Kullanım: python3 vezir_gorsel.py <url> [çıktı.png]
"""
import subprocess, sys, os

CHROME_PATHS = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
]
def _chrome():
    for p in CHROME_PATHS:
        if os.path.exists(p): return p
    return None

def shot(url, out, w=1366, h=1024):
    c = _chrome()
    if not c: return False, "Chrome bulunamadı"
    try:
        subprocess.run([c, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-sandbox",
                        "--virtual-time-budget=3000", f"--screenshot={out}", f"--window-size={w},{h}", url],
                       capture_output=True, timeout=45)
    except Exception as e:
        return False, f"hata: {e}"
    ok = os.path.exists(out) and os.path.getsize(out) > 2000
    return ok, (out if ok else "boş/alınamadı (sayfa açılmıyor olabilir)")

if __name__ == "__main__":
    url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:3000"
    out = sys.argv[2] if len(sys.argv) > 2 else "/tmp/vz_gorsel.png"
    ok, msg = shot(url, out)
    print(("✅ " if ok else "❌ ") + msg)
    sys.exit(0 if ok else 1)
