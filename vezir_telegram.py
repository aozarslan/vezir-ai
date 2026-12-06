#!/usr/bin/env python3
"""Vezir Telegram köprüsü (Faz 4b) — her yerden Vezir'e Telegram'dan ulaş.
Gelen mesajı router'a (/ask) iletir, cevabı geri yollar; sesli/yazılı aynı beyin + hafıza.
GÜVENLİK: botu İLK açan (owner) chat_id kilitlenir; başka hesabın mesajı reddedilir.
Çalıştır: python3 vezir_telegram.py   (router 8777 açık olmalı)
"""
import requests, json, os, time

VEZIR      = os.path.dirname(os.path.abspath(__file__))
TOKEN_FILE = os.path.join(VEZIR, ".vezir_telegram_token")
OWNER_FILE = os.path.join(VEZIR, ".vezir_telegram_owner")
TOKEN  = open(TOKEN_FILE).read().strip() if os.path.exists(TOKEN_FILE) else ""
API    = f"https://api.telegram.org/bot{TOKEN}"
ROUTER = "http://127.0.0.1:8777"

def _rtoken():
    try: return requests.get(ROUTER + "/token", headers={"Origin": ROUTER}, timeout=5).json()["token"]
    except Exception: return ""

def ask_router(text):
    tok = _rtoken()
    if not tok: return "⚠️ Router kapalı — Vezir beynine ulaşamadım."
    full = []
    try:
        r = requests.post(ROUTER + "/ask", stream=True, timeout=180,
            headers={"Authorization": "Bearer " + tok, "Host": "127.0.0.1:8777",
                     "Origin": ROUTER, "content-type": "application/json"},
            json={"prompt": text, "mode": "sohbet"})
        for line in r.iter_lines():
            if not line: continue
            s = line.decode("utf-8", "ignore")
            if s.startswith("data: "):
                try: e = json.loads(s[6:])
                except Exception: continue
                if e.get("type") == "delta": full.append(e["text"])
                elif e.get("type") == "full": full = [e["text"]]
    except Exception as ex:
        return f"⚠️ Hata: {ex}"
    return "".join(full).strip() or "(boş cevap)"

def send(chat_id, text):
    try: requests.post(API + "/sendMessage", json={"chat_id": chat_id, "text": text[:4000]}, timeout=15)
    except Exception: pass

def _owner():
    try: return open(OWNER_FILE).read().strip()
    except Exception: return ""
def _set_owner(cid):
    try:
        open(OWNER_FILE, "w").write(str(cid)); os.chmod(OWNER_FILE, 0o600)
    except Exception: pass

def main():
    if not TOKEN:
        print("❌ Token yok (.vezir_telegram_token)"); return
    me = requests.get(API + "/getMe", timeout=15).json()
    if not me.get("ok"):
        print("❌ Token geçersiz:", me.get("description")); return
    print(f"🤖 Vezir Telegram köprüsü aktif → @{me['result'].get('username')}")
    off = 0
    while True:
        try:
            r = requests.get(API + "/getUpdates", params={"offset": off, "timeout": 50}, timeout=60).json()
        except Exception:
            time.sleep(3); continue
        for u in r.get("result", []):
            off = u["update_id"] + 1
            msg = u.get("message") or {}
            cid = msg.get("chat", {}).get("id")
            text = (msg.get("text") or "").strip()
            if not cid or not text: continue
            own = _owner()
            if not own:                              # ilk konuşan = sahip (botu sen açtın)
                _set_owner(cid); send(cid, "🔒 Vezir'e bağlandın. Artık yalnız bu hesap konuşabilir.")
            elif str(cid) != own:                    # yabancı → reddet
                send(cid, "Bu özel bir asistan."); continue
            if text == "/start":
                send(cid, "Selam Ali, ben Vezir. Ne lazım?"); continue
            send(cid, ask_router(text))

if __name__ == "__main__":
    main()
