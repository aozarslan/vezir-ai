#!/usr/bin/env python3
"""Vezir'in gözü (Faz 4d) — Mac kamerasıyla görür, Claude vision ile anlar.
Kameradan kare yakala (ffmpeg avfoundation) → Anthropic vision → kısa Türkçe cevap.
Belge/fatura okuma, tasarım kritiği, "şuna bak" gibi işler.
GİZLİLİK: görüntü yerelde çekilir, anlamak için Anthropic API'ye gönderilir, diskte saklanmaz (temp, üzerine yazılır).
CLI test:  python3 vezir_goz.py "soru"   |   python3 vezir_goz.py --dosya resim.jpg "soru"
"""
import subprocess, os, base64, requests, tempfile

VEZIR   = os.path.dirname(os.path.abspath(__file__))
API_KEY = open(os.path.join(VEZIR, ".vezir_api_key")).read().strip() if os.path.exists(os.path.join(VEZIR, ".vezir_api_key")) else ""
TMP     = os.path.join(tempfile.gettempdir(), "vezir_goz.jpg")

def cek(path=None):
    """Kameradan tek kare yakala → jpg yolu (ilk kareler koyu olabilir diye kısa ısınma)."""
    path = path or TMP
    try:
        subprocess.run(["ffmpeg", "-y", "-f", "avfoundation", "-framerate", "30", "-i", "0",
                        "-frames:v", "1", "-vf", "format=yuvj420p", path],
                       capture_output=True, timeout=25)
    except Exception:
        return None
    return path if os.path.exists(path) and os.path.getsize(path) > 1500 else None

def gor(soru=None, path=None):
    """path verilmezse kameradan çeker. soru boşsa genel betimleme."""
    soru = soru or "Bu görüntüde ne görüyorsun? Kısa, net Türkçe anlat."
    img = path or cek()
    if not img:
        return "⚠️ Kameradan görüntü alınamadı — kamera izni verildi mi, kamera başka uygulamada meşgul mü?"
    if not API_KEY:
        return "⚠️ API anahtarı yok (.vezir_api_key)."
    try:
        b64 = base64.standard_b64encode(open(img, "rb").read()).decode()
        ext = os.path.splitext(img)[1].lower().lstrip(".")
        mt = {"png": "image/png", "webp": "image/webp", "gif": "image/gif"}.get(ext, "image/jpeg")
        r = requests.post("https://api.anthropic.com/v1/messages",
            headers={"x-api-key": API_KEY, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            json={"model": "claude-sonnet-5-5", "max_tokens": 600,
                  "system": "Sen Vezir'sin — Ali'nin dijital gözü. Kameradan/görüntüden geleni ona KISA, net, havalı Türkçe anlat. Belge/fatura ise önemli bilgiyi çıkar.",
                  "messages": [{"role": "user", "content": [
                      {"type": "image", "source": {"type": "base64", "media_type": mt, "data": b64}},
                      {"type": "text", "text": soru}]}]},
            timeout=60)
        d = r.json()
        if "content" in d:
            return "".join(b.get("text", "") for b in d["content"] if b.get("type") == "text").strip() or "(boş)"
        return "⚠️ Vision: " + str(d.get("error", {}).get("message", d))[:160]
    except Exception as e:
        return f"⚠️ Vision hata: {e}"

if __name__ == "__main__":
    import sys
    args = sys.argv[1:]
    p = None
    if args and args[0] == "--dosya":
        p = args[1]; args = args[2:]
    print(gor(" ".join(args) or None, path=p))
