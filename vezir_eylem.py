#!/usr/bin/env python3
"""Vezir eylem motoru (Faz 3) — SADECE whitelist, geri alınabilir AÇMA eylemleri.
Bash yok · silme yok · gönderme yok · para yok. Uygulama/URL açma, arama, müzik.
handle(cmd) → eşleşen eylem yapılır ve sesli onay metni döner; eşleşmezse None (router'a gider).
Test:  VEZIR_DRYRUN=1 python3 -c "import vezir_eylem as v; print(v.handle('youtube real madrid maçını aç'))"
"""
import subprocess, urllib.parse, re, os

DRY = os.environ.get("VEZIR_DRYRUN") == "1"
def _open(*args):
    if DRY: print("   [dry] open", args); return
    subprocess.Popen(["open", *args])

# Türkçe/İngilizce isim → macOS uygulama adı (whitelist; listede olmayan açılmaz)
APPS = {
    "safari":"Safari","chrome":"Google Chrome","krom":"Google Chrome",
    "spotify":"Spotify","müzik":"Music","music":"Music","itunes":"Music",
    "notlar":"Notes","not":"Notes","notes":"Notes","mail":"Mail","maili":"Mail",
    "takvim":"Calendar","calendar":"Calendar","finder":"Finder","dosyalar":"Finder",
    "mesajlar":"Messages","mesaj":"Messages","whatsapp":"WhatsApp","telegram":"Telegram",
    "hesap makinesi":"Calculator","hesap makinası":"Calculator","fotoğraflar":"Photos",
    "fotograflar":"Photos","ayarlar":"System Settings","sistem ayarları":"System Settings",
    "vscode":"Visual Studio Code","kod":"Visual Studio Code","terminal":"Terminal",
}

def youtube(q):   _open(f"https://www.youtube.com/results?search_query={urllib.parse.quote(q)}"); return f"YouTube'da {q} aranıyor."
def google(q):    _open(f"https://www.google.com/search?q={urllib.parse.quote(q)}"); return f"Google'da {q} aranıyor."
def spotify(q):   _open(f"spotify:search:{urllib.parse.quote(q)}"); return f"Spotify'da {q} aranıyor."
def open_url(u):
    if not u.startswith("http"): u = "https://" + u
    _open(u); return f"{u} açılıyor."
def open_app(name):
    n = (name or "").lower().strip()
    app = APPS.get(n)
    if not app:  # Türkçe ekini soy: notları→notlar, maili→mail, safariyi→safari
        n2 = re.sub(r"(['’]?[yn]?[ıiuü])$", "", n)
        app = APPS.get(n2)
    if not app: return None
    _open("-a", app); return f"{app} açılıyor."

# platform kelimesi + Türkçe ekleri + emir fiillerini çıkar → geriye arama sorgusu kalır
def _q(c, platforms):
    s = c
    for p in platforms:
        s = re.sub(p + r"(?:['’]?(?:dan|den|da|de|tan|ten|ta|te))?", " ", s)
    s = re.sub(r"\b(aç(?:ar)?(?:\s*m[ıi]s[ıi]n)?|göster|izle(?:yeyim)?|oynat|bul|ara(?:t|tır)?|"
               r"başlat|çal|dinle(?:yeyim)?|lütfen|bana|hadi|bir|şunu|şu|nin|nın|yi|yı)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip(" ,.?!")

def handle(cmd):
    c = (cmd or "").lower().strip()
    if not c: return None
    # Eylemler KISA ve net komutlardır ("youtube X aç"). Uzun/cümleli mesaj = sohbet/görev, eylem DEĞİL.
    if len(c) > 60 or c.count(" ") > 9: return None
    # 1) YouTube
    if "youtube" in c or "yutub" in c:
        q = _q(c, ["youtube", r"yutub\w*"]);  return youtube(q) if q else open_url("youtube.com")
    # 2) Spotify / müzik çal — "çal" KELİME sınırıyla ("çalışacak/çalışıyor" eşleşmesin)
    if "spotify" in c:
        q = _q(c, ["spotify"]);  return spotify(q) if q else open_app("spotify")
    if re.search(r"\bçal\b", c) and any(w in c for w in ("şarkı", "müzik", "parça", "albüm", "sanatçı")):
        q = _q(c, ["şarkı", "müzik", "parça", "albüm", "sanatçı"]);  return spotify(q) if q else open_app("spotify")
    # 3) Google / internette ara
    if "google" in c or "internette" in c or re.search(r"\barat", c):
        q = _q(c, ["google", "internette", "internet"]);  return google(q) if q else open_url("google.com")
    # 4) "X aç" → whitelist uygulama (listede yoksa None → router karar verir)
    m = re.match(r"(.+?)\s+(?:uygulamas[ıi]n[ıi]\s+)?aç(?:ar\s*m[ıi]s[ıi]n)?\s*$", c)
    if m: return open_app(m.group(1).strip())
    return None
