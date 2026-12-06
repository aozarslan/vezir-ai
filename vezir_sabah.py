#!/usr/bin/env python3
"""Vezir sabah rutini — her sabah otomatik (launchd) ya da manuel.
Profil günceller + BUGÜNÜN brifingini (riskler/fırsatlar/öncelikler) hazırlar + çözülebilir işler için TASLAK/öneri üretir.
Hiçbir şeyi göndermez/uygulamaz — sadece hazırlar; Ali onaylayınca görev moduyla uygular.
Manuel çalıştır: python3 vezir_sabah.py
"""
import subprocess, os

VEZIR = os.path.dirname(os.path.abspath(__file__))
HOME  = os.path.expanduser("~")
# launchd minimal PATH → claude'u bulabilmek için genişlet
os.environ["PATH"] = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:" + os.environ.get("PATH", "")
DIRS = [os.path.join(HOME, d) for d in ("Desktop", "Documents", "Downloads") if os.path.isdir(os.path.join(HOME, d))]

CAL = "mcp__claude_ai_Google_Calendar__"; GM = "mcp__claude_ai_Gmail__"; DR = "mcp__claude_ai_Google_Drive__"
TOOLS = ",".join(["Read", "Grep", "Glob", "Write", "Edit",
    CAL+"list_events", CAL+"search_events", GM+"search_threads", GM+"get_message",
    DR+"search_files", DR+"read_file_content"])

PROMPT = (
    "Sabah rutini. SIRAYLA yap:\n"
    "1) Ali'nin Desktop/Documents/Downloads projelerini, Gmail'ini (son 2 gün), bugünkü takvimini ve hafiza/notlar.md'yi tara.\n"
    "2) hafiza/profil.md'yi güncelle (yeni bilgi varsa, tekrarlama).\n"
    "3) hafiza/sabah.md dosyasına BUGÜNÜN brifingini Türkçe yaz:\n"
    "   - 🔴 ACİL riskler (ödenmemiş fatura, offline site, bugünkü deadline/toplantı)\n"
    "   - 🟢 Fırsatlar\n"
    "   - ✅ Öncelik sırasıyla en fazla 5 iş (net, aksiyon odaklı)\n"
    "4) Senin hazırlayabileceğin işler için 'HAZIR: ...' diye TASLAK/öneri ekle (örn. taslak mail metni, kod değişiklik planı, "
    "kontrol listesi). Ama HİÇBİR ŞEYİ gönderme/uygulama/commit etme — sadece hazırla, Ali onaylayınca yapılır.\n"
    "5) ÖZ-GELİŞİM: Vezir'in kendi kodunu (vezir_router.py, vezir_ajanlar.py, vezir_rag.py) kısaca gözden geçir; "
    "net ve somut 1 iyileştirme fırsatı görürsen (performans, güvenlik, sağlamlık) not et. Uygulama YOK, sadece öneri.\n"
    "6) PROAKTİF KUYRUK: En önemli bulguları .vezir_proaktif.json dosyasına JSON listesi olarak yaz (eskisini oku, "
    "çözülmüşleri çıkar, yeni olanları ekle, en fazla 8): her madde "
    '{\"tip\":\"risk|firsat|gelisim\",\"metin\":\"tek cümle, aksiyon odaklı\",\"proje\":\"ad ya da \",\"onem\":\"yuksek|orta|dusuk\",\"t\":\"YYYY-MM-DD\"}. '
    "Bu kuyruğu Vezir, Ali bağlanınca 👉 ile proaktif olarak gündeme getirir.\n"
    "GÜVENLİK: şifre/API-key/.env/SSH-anahtarı gibi secret görürsen içeriğini ASLA yazma, sadece 'şurada secret var, dikkat' uyar."
)
SYS = "Sen Vezir, Ali'nin sabah asistanısın. Kısa, net, aksiyon odaklı Türkçe. Ali'yi gelire ve işe odakla; dürüst CFO tonu."

cmd = ["claude", "-p", PROMPT, "--model", "sonnet", "--allowedTools", TOOLS,
       "--append-system-prompt", SYS, "--permission-mode", "acceptEdits", "--add-dir", VEZIR]
for d in DIRS:
    cmd += ["--add-dir", d]

print("🌅 Vezir sabah rutini başladı...")
try:
    subprocess.run(cmd, cwd=VEZIR, timeout=600)
    print("✅ hafiza/sabah.md + profil güncellendi")
except Exception as e:
    print("⚠️ sabah rutini hatası:", e)
