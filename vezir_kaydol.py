#!/usr/bin/env python3
"""Vezir ses kaydı (Faz 2 enrollment) — Vezir'in SADECE senin sesini tanıması için ses parmak izi çıkarır.
Çalıştır:  python3 vezir_kaydol.py      → ekrandaki cümleleri sırayla, NET oku.
İpucu:     Sessiz ortamda ol, mikrofona yakın, normal ton. Kalite burada belirlenir.
Sonuç:     .vezir_voiceprint  (ses parmak izin, local, 600 izin) + önerilen eşik.
"""
import sounddevice as sd, vosk, json, queue, os, sys, numpy as np

VEZIR = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.join(VEZIR, "models", "vosk-model-small-tr-0.3")
SPK   = os.path.join(VEZIR, "models", "vosk-model-spk-0.4")
OUT   = os.path.join(VEZIR, ".vezir_voiceprint")

for p in (MODEL, SPK):
    if not os.path.isdir(p):
        print("⚠️  model bulunamadı:", p); sys.exit(1)

model = vosk.Model(MODEL); spk = vosk.SpkModel(SPK)

# Uzun cümleler = daha çok ses karesi = kararlı parmak izi
CUMLELER = [
    "Merhaba Vezir, ben Ali, bu benim sesim ve seninle her gün birlikte çalışacağız.",
    "Bugün Yol A için ilk ödeyen müşteriye odaklanacağız, yeni bir proje açmayacağız.",
    "Elite istanbul ve kristal emlak referanslarımı göster, en iyi işlerimi öne çıkar.",
    "Takvimimde bugün hangi toplantılar var, bana hepsini kısaca özetle lütfen.",
    "Stratejimi hatırlat ve otuz gün içinde ilk gelirimi nasıl yapacağımı anlat.",
    "Projelerimi tara, en kârlı olanı öner, builder trap tuzağına düşmeme izin verme.",
    "Vezir artık yalnızca benim sesimi tanıyor, başkası konuşunca cevap vermiyor.",
]

q = queue.Queue()
def cb(indata, frames, t, status): q.put(bytes(indata))

print("\n🎙️  Ses kaydı başlıyor. Her cümleyi NET, normal tonunda ve tek nefeste oku.")
print("    Sessiz ortam + mikrofona yakınlık = iyi tanıma.\n")
vecs, frames_list = [], []
with sd.RawInputStream(samplerate=16000, blocksize=8000, dtype='int16', channels=1, callback=cb):
    for i, c in enumerate(CUMLELER, 1):
        print(f"  [{i}/{len(CUMLELER)}]  Oku:  «{c}»")
        rec = vosk.KaldiRecognizer(model, 16000); rec.SetSpkModel(spk)
        while True:
            d = q.get()
            if rec.AcceptWaveform(d):
                r = json.loads(rec.Result())
                if r.get("spk") and r.get("text", "").strip():
                    fr = r.get("spk_frames", 0)
                    vecs.append(r["spk"]); frames_list.append(fr)
                    tag = "✓" if fr >= 40 else "~ (kısa, yine de alındı)"
                    print(f"       {tag}  [{fr} kare]\n"); break

if len(vecs) < 3:
    print("⚠️  Yeterli ses alınamadı. Daha sessiz ortamda, daha net ve uzun oku, tekrar dene."); sys.exit(1)

# Normalize + outlier (gürültülü) örnekleri ele
V = np.array(vecs, dtype=float)
V = V / (np.linalg.norm(V, axis=1, keepdims=True) + 1e-9)
centroid = V.mean(0); centroid = centroid / (np.linalg.norm(centroid) + 1e-9)
sims_to_c = V.dot(centroid)
keep_mask = sims_to_c >= np.percentile(sims_to_c, 25)   # en uyumsuz %25'i at
if keep_mask.sum() < 3: keep_mask = np.ones(len(V), bool)
Vk = V[keep_mask]
ref = Vk.mean(0); ref = ref / (np.linalg.norm(ref) + 1e-9)

# Kayıt-içi tutarlılık → eşik önerisi
self_sims = Vk.dot(ref)
mean_self = float(self_sims.mean()); min_self = float(self_sims.min())
suggested = round(max(0.35, min(0.60, min_self - 0.08)), 2)

json.dump({"voiceprint": ref.tolist(), "n": int(keep_mask.sum()),
           "mean_self": mean_self, "suggested_threshold": suggested}, open(OUT, "w"))
os.chmod(OUT, 0o600)
print("—" * 52)
print(f"✅ Ses parmak izin kaydedildi ({int(keep_mask.sum())}/{len(vecs)} örnek) → {OUT}")
print(f"   Kayıt tutarlılığı: ortalama {mean_self:.2f} · en düşük {min_self:.2f}")
print(f"   💡 Önerilen eşik: {suggested}  (vezir_ses.py içindeki SPK_THRESHOLD)")
if mean_self < 0.55:
    print("   ⚠️ Tutarlılık düşük — daha sessiz ortamda tekrar kaydetmen tanımayı çok iyileştirir.")
print("   Şimdi Vezir-Ses.command'ı yeniden başlat.")
