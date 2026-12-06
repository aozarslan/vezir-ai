#!/usr/bin/env python3
"""Vezir yerel sesli çekirdek (Faz 1).
Dinle → 'Vezir' wake word → router'a sor → Yelda sesiyle cevapla.
Yerel STT (Vosk, offline/bedava) + macOS 'say' TTS. Beyin = Vezir router (8788).
Çalıştır: python3 vezir_ses.py    (ilk seferde macOS mikrofon izni sorar)
Mute:  touch .vezir_mute   (aç: rm .vezir_mute)    Çıkış: Ctrl+C
"""
import sounddevice as sd, vosk, json, queue, subprocess, requests, os, sys, tempfile, numpy as np, threading, re
import vezir_eylem

VEZIR = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.join(VEZIR, "models", "vosk-model-small-tr-0.3")
TOKEN = open(os.path.join(VEZIR, ".vezir_token")).read().strip()
ROUTER = "http://127.0.0.1:8777/ask"
MUTE_FLAG = os.path.join(VEZIR, ".vezir_mute")
WAKE = "vezir"
# --- Komut tanıma: Whisper (varsa) Vosk'tan çok daha net anlar; yoksa Vosk'a düşer ---
from collections import deque
AUDIO_BUF = deque(maxlen=20)   # son ~10 sn ham ses (8000 örnek/blok @16kHz ≈ 0.5s/blok)
_DESK = os.path.expanduser("~/Desktop")
try: _projs = [d for d in os.listdir(_DESK) if os.path.isdir(os.path.join(_DESK, d)) and not d.startswith(".")]
except Exception: _projs = []
PROJ_HINT = ("Vezir asistan. Teknik terimler İngilizce yazılır: README, commit, deploy, push, merge, branch, "
             "component, API, frontend, backend, button, dark mode, login, dashboard, bug, feature, endpoint, "
             "database, responsive, CSS, JavaScript, Python, Next.js, Supabase. "
             "Projeler: " + ", ".join(_projs[:25]) + ". Komutlar: görev, aç, çal, ara, hatırla, projesinde.")
try:
    from faster_whisper import WhisperModel
    _WMODEL = WhisperModel("small", device="cpu", compute_type="int8")
except Exception:
    _WMODEL = None
# --- Ses: ElevenLabs (doğal/insan) varsa onu kullan, yoksa Yelda'ya düş ---
ELEVEN_KEY_FILE = os.path.join(VEZIR, ".vezir_eleven_key")
ELEVEN_KEY = open(ELEVEN_KEY_FILE).read().strip() if os.path.exists(ELEVEN_KEY_FILE) else ""
VOICE_ID    = "pNInz6obpgDQGcFmaJgB"   # ElevenLabs "Adam" (derin, otoriter erkek). Değiştirmek için voice_id yapıştır.
ELEVEN_MODEL = "eleven_flash_v2_5"     # hızlı + ucuz + 32 dil (Türkçe dahil)
# --- Ses kimliği (Faz 2): sadece Ali'nin sesini tanı ---
SPK_MODEL_DIR   = os.path.join(VEZIR, "models", "vosk-model-spk-0.4")
VOICEPRINT_FILE = os.path.join(VEZIR, ".vezir_voiceprint")
SPK_THRESHOLD   = 0.45   # bu benzerliğin altı = başka/tanınmayan ses → yoksayılır (kayıt önerisiyle güncellenir)
VOICEPRINT = None
if os.path.exists(VOICEPRINT_FILE):
    try:
        _vp = json.load(open(VOICEPRINT_FILE))
        VOICEPRINT = np.array(_vp["voiceprint"], dtype=float)
        if _vp.get("suggested_threshold"): SPK_THRESHOLD = float(_vp["suggested_threshold"])
    except Exception: VOICEPRINT = None
def cosine(a, b):
    a = np.array(a, dtype=float); b = np.array(b, dtype=float)
    return float(a.dot(b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))

q = queue.Queue()
def cb(indata, frames, t, status):
    b = bytes(indata); q.put(b); AUDIO_BUF.append(b)
def muted(): return os.path.exists(MUTE_FLAG)
def _tts_bytes(text):
    """ElevenLabs'ten mp3 bytes (çalmadan). optimize_streaming_latency=3 → daha erken başlar."""
    if ELEVEN_KEY:
        try:
            r = requests.post("https://api.elevenlabs.io/v1/text-to-speech/" + VOICE_ID + "?optimize_streaming_latency=3",
                headers={"xi-api-key": ELEVEN_KEY, "content-type": "application/json"},
                json={"text": text, "model_id": ELEVEN_MODEL,
                      "voice_settings": {"stability": 0.45, "similarity_boost": 0.8, "style": 0.3}},
                timeout=30)
            if r.status_code == 200 and r.content: return r.content
            print("⚠️ ElevenLabs:", r.status_code, r.text[:120], "— Yelda'ya düşülüyor")
        except Exception as e:
            print("⚠️ ElevenLabs hata:", e, "— Yelda'ya düşülüyor")
    return None

def _play(text, idx=0):
    """Tek parçayı SIRALI (blocking) çal — kuyrukta sesler üst üste binmesin."""
    b = _tts_bytes(text)
    if b:
        p = os.path.join(tempfile.gettempdir(), f"vezir_tts_{idx}.mp3")
        with open(p, "wb") as f: f.write(b)
        subprocess.run(["afplay", p])
    else:
        subprocess.run(["say", "-v", "Yelda", "-r", "185", text])

def speak(text):
    # tek seferlik konuşma (kısa onaylar için)
    b = _tts_bytes(text)
    if b:
        p = os.path.join(tempfile.gettempdir(), "vezir_tts.mp3")
        with open(p, "wb") as f: f.write(b)
        subprocess.Popen(["afplay", p]); return
    subprocess.Popen(["say", "-v", "Yelda", "-r", "185", text])

def ask_speak(cmd):
    """SSE'yi okurken CÜMLE tamamlanınca hemen seslendir (ilk cümle ~1sn) → akıcı, kesintisiz his.
    Oynatma ayrı thread'de sıralı; üretim akarken devam eder. Tüm metni döndürür."""
    q = queue.Queue(); done = threading.Event()
    def oynatici():
        i = 0
        while not (done.is_set() and q.empty()):
            try: parca = q.get(timeout=0.2)
            except Exception: continue
            if parca and parca.strip(): _play(parca.strip(), i); i += 1
    th = threading.Thread(target=oynatici, daemon=True); th.start()
    full, buf = "", ""
    try:
        r = requests.post(ROUTER, json={"prompt": cmd},
            headers={"authorization": "Bearer " + TOKEN, "content-type": "application/json"},
            timeout=600, stream=True)
        for line in r.iter_lines():
            if not line: continue
            s = line.decode("utf-8", "ignore")
            if s.startswith("data: "):
                try: e = json.loads(s[6:])
                except Exception: continue
                if e.get("type") in ("delta", "full"):
                    t = e.get("text", ""); full += t; buf += t
                    while True:
                        m = re.search(r"[.!?…:]\s|\n", buf)
                        if not m: break
                        q.put(buf[:m.end()]); buf = buf[m.end():]
    except Exception as e:
        q.put("Router'a ulaşamadım."); full = full or ("hata: " + str(e))
    if buf.strip(): q.put(buf)
    done.set(); th.join(timeout=60)
    return full.strip() or "(boş cevap)"
def stop_speaking():
    subprocess.run(["killall", "afplay"], stderr=subprocess.DEVNULL)
    subprocess.run(["killall", "say"], stderr=subprocess.DEVNULL)

def ask(cmd):
    # Router artık SSE (text/event-stream) döndürür — delta/full parçalarını birleştir
    try:
        r = requests.post(ROUTER, json={"prompt": cmd},
            headers={"authorization": "Bearer " + TOKEN, "content-type": "application/json"},
            timeout=600, stream=True)
        full = ""
        for line in r.iter_lines():
            if not line: continue
            s = line.decode("utf-8", "ignore")
            if s.startswith("data: "):
                try: e = json.loads(s[6:])
                except Exception: continue
                if e.get("type") in ("delta", "full"): full += e.get("text", "")
        return full.strip() or "(boş cevap)"
    except Exception as e:
        return "Router'a ulaşamadım. Vezir.command çalışıyor mu? " + str(e)

if not os.path.isdir(MODEL):
    print("⚠️  Vosk TR modeli bulunamadı:", MODEL, "\n    (kurulum bitmemiş olabilir)"); sys.exit(1)

model = vosk.Model(MODEL)
spk_model = vosk.SpkModel(SPK_MODEL_DIR) if os.path.isdir(SPK_MODEL_DIR) else None
rec = vosk.KaldiRecognizer(model, 16000)
if spk_model: rec.SetSpkModel(spk_model)

print("🎙️  Vezir dinliyor.  '" + WAKE.capitalize() + " ...' diye başla.")
print("🔊 Ses: " + ("ElevenLabs — Adam (doğal erkek)" if ELEVEN_KEY else "⚠️ Yelda (ElevenLabs key YOK → .vezir_eleven_key kontrol et)"))
print("🎧 Komut tanıma: " + ("Whisper (çok daha net) ✓" if _WMODEL else "Vosk (Whisper yüklenemedi)"))
if VOICEPRINT is not None and spk_model:
    print("🔐 Ses kimliği AÇIK — yalnızca senin sesine cevap verir (eşik %.2f)." % SPK_THRESHOLD)
elif spk_model:
    print("⚠️ Ses kaydın yok — şu an herkese açık. 'python3 vezir_kaydol.py' ile sesini tanıt.")
print("    Mute: touch .vezir_mute · Aç: rm .vezir_mute · Çıkış: Ctrl+C\n")
try:
    with sd.RawInputStream(samplerate=16000, blocksize=8000, dtype='int16', channels=1, callback=cb):
        while True:
            data = q.get()
            if muted():
                continue
            if rec.AcceptWaveform(data):
                r = json.loads(rec.Result())
                text = r.get("text", "").strip().lower()
                if not text:
                    continue
                if VOICEPRINT is not None:
                    sv = r.get("spk")
                    if not sv:
                        print("… ses çok kısa, kimlik okunamadı — biraz daha uzun/net söyle")
                        continue
                    sim = cosine(sv, VOICEPRINT)
                    if sim < SPK_THRESHOLD:
                        print(f"🚫 tanınmayan ses (benzerlik {sim:.2f}) — yoksayıldı")
                        continue
                if WAKE in text:
                    stop_speaking()  # barge-in: önceki cevabı kes
                    cmd = text.split(WAKE, 1)[1].strip()   # Vosk ham komut (fallback)
                    if _WMODEL is not None:
                        try:
                            audio = np.frombuffer(b"".join(AUDIO_BUF), dtype=np.int16).astype(np.float32) / 32768.0
                            segs, _i = _WMODEL.transcribe(audio, language="tr", initial_prompt=PROJ_HINT, beam_size=5)
                            wt = " ".join(s.text for s in segs).strip(); wl = wt.lower()
                            if WAKE in wl:  cmd = wl.split(WAKE, 1)[1].strip(" ,.?!")
                            elif wt:        cmd = wt.strip(" ,.?!")
                        except Exception: pass   # Whisper hata → Vosk komutu kalır
                    if not cmd:
                        speak("Efendim?"); continue
                    print("🗣️  ", cmd)
                    act = vezir_eylem.handle(cmd)   # önce eylem dene (aç/çal/ara) — güvenli whitelist
                    if act:
                        print("⚡ ", act)
                        speak(act); continue
                    if cmd.lower().startswith(("görev", "gorev")):
                        speak("Tamam, başlıyorum.")   # görev uzun sürer, önce hızlı onay
                    # Cevabı AYRI THREAD'de üret → ana döngü dinlemeye devam eder (akıcı, kesintisiz)
                    def _reply(c):
                        a = ask_speak(c)           # SSE akarken cümle cümle seslendir (ilk cümle ~1sn)
                        print("🤖  ", a[:140], "\n")
                    threading.Thread(target=_reply, args=(cmd,), daemon=True).start()
except KeyboardInterrupt:
    print("\n👋 Vezir sesli mod kapandı.")
