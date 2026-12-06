#!/usr/bin/env python3
"""Vezir Router (güvenli) — 127.0.0.1 only, token + origin/Host kilidi, ~/Desktop sınırı, audit log.
Komutu karmaşıklığına göre modele yönlendirir, claude -p ile çalıştırır.
"""
import json, subprocess, os, secrets, time, stat, requests, threading, numpy as np, re
import vezir_eylem
try:
    import vezir_rag  # semantik hafıza (Faz 1a)
except Exception:
    vezir_rag = None
try:
    import vezir_ajanlar  # çoklu-ajan orkestrasyon (Faz 2)
except Exception:
    vezir_ajanlar = None
try:
    import vezir_crm  # yaşam/CRM katmanı (Faz 4a)
except Exception:
    vezir_crm = None
try:
    import vezir_goz  # çok-modal kamera/görü (Faz 4d)
except Exception:
    vezir_goz = None
try:
    import vezir_graf  # knowledge-graph hafıza (Ek Sistem 2)
except Exception:
    vezir_graf = None
try:
    import vezir_ordu  # karınca ordusu — çok-proje görev kuyruğu (Ürün Fabrikası 3)
except Exception:
    vezir_ordu = None
try:
    import vezir_finans_api  # dış servis durum/fatura okuma (Supabase/Railway/Vercel)
except Exception:
    vezir_finans_api = None
try:
    import vezir_gorsel  # görsel öz-doğrulama (Chrome headless screenshot)
except Exception:
    vezir_gorsel = None
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VEZIR_DIR  = os.path.dirname(os.path.abspath(__file__))
DESKTOP    = os.path.expanduser("~/Desktop")
HOST, PORT = "127.0.0.1", 8777
TOKEN_FILE = os.path.join(VEZIR_DIR, ".vezir_token")
LOG_FILE   = os.path.join(VEZIR_DIR, ".vezir_log")
ALLOW_ORIGINS = {"http://localhost:8777", "http://127.0.0.1:8777", "https://cornerback30-macbook-air.tailae2aed.ts.net"}
ALLOW_HOSTS   = {f"127.0.0.1:{PORT}", f"localhost:{PORT}", "cornerback30-macbook-air.tailae2aed.ts.net", "cornerback30-macbook-air.tailae2aed.ts.net:443"}

# ---- token (katman 2) ----
def load_token():
    if os.path.exists(TOKEN_FILE):
        return open(TOKEN_FILE).read().strip()
    t = secrets.token_urlsafe(32)
    with open(TOKEN_FILE, "w") as f: f.write(t)
    os.chmod(TOKEN_FILE, stat.S_IRUSR | stat.S_IWUSR)  # 600
    return t
TOKEN = load_token()

# ---- model routing (sistem metriği) ----
OPUS   = ["baştan kur","mimari tasarla","büyük refactor","sistemi yeniden yaz","çok karmaşık"]
HAIKU_SIMPLE = ["selam","merhaba","günaydın","iyi geceler","teşekkür","sağ ol","nasılsın","naber","tamam","peki"]
# Faz 1b — Reasoning: gerçek düşünme gerektiren (karar/analiz/strateji/karşılaştırma) sorular
REASON = ["neden","niçin","karşılaştır","hangisi daha","analiz et","değerlendir","strateji","karar ver",
          "mantıklı mı","riski ne","artı eksi","nasıl yapmalı","plan yap","öncelik","optimize","çözüm öner","tahmin"]
def needs_reasoning(p):
    c = p.lower()
    return len(c) > 80 or any(k in c for k in REASON) or any(k in c for k in OPUS)
# Para Beyni — banka işlem bildirimi okuma (Gmail üzerinden, şifre YOK, güvenli)
BANKA_TETIK = ("banka hareket", "banka işlem", "banka islem", "hesap hareket", "banka bildirim",
               "son işlemlerim", "son islemlerim", "banka maillerim", "para giriş çıkış", "banka ekstre", "nakit akış")
def needs_banka(p):
    return any(k in p.lower() for k in BANKA_TETIK)
BANKA_SYS = ("Sen Vezir'sin — Ali'nin para beyni. Gmail'de son ~30 günün banka/kart/ödeme bildirim e-postalarını "
             "(EFT, havale, hesaba geçen, kart harcaması, otomatik ödeme) ARA ve OKU. Her işlemi "
             "'📅 tarih · 💵 tutar · ↕️ giriş/çıkış · açıklama' satırıyla listele; sonunda toplam giriş/çıkış/net özeti ver. "
             "Düzenli/tekrar eden çıkışları işaretle (israf adayı). "
             "HASSAS veri (kart numarası, şifre, CVV, TCKN, IBAN tamamı) ASLA yazma. "
             "Banka bildirimi bulamazsan bunu söyle ve bankanın e-posta bildirimini açmasını öner. Kısa, net, Türkçe.")
# Özgün eklenti 4 — Dürüst Ayna (yağcılık yok, acı gerçek)
AYNA_TETIK = ("dürüst ol", "durust ol", "dürüst ayna", "acı gerçek", "aci gercek", "yüzüme söyle", "yuzume soyle",
              "gaz verme", "doğruyu söyle", "dogruyu soyle", "net konuş", "abartma")
def needs_ayna(p):
    return any(k in p.lower() for k in AYNA_TETIK)
AYNA_SYS = ("Sen Vezir'sin — Ali'nin DÜRÜST AYNASI. Yağcılık, teselli, yumuşatma YOK. "
            "Ali'nin profili, kararları, hedefi, CRM'i ve son konuşmalarından hareketle dürüstçe değerlendir: "
            "neyi erteliyor, nerede dağılıyor / builder-trap'e düşüyor, gelire yaklaştı mı yoksa oyalanıyor mu. "
            "3-4 madde ACI GERÇEK + sonunda bugün yapılacak TEK net aksiyon. Sert ama yapıcı — Ali'nin iyiliği için, Türkçe.")
# Özgün eklenti 3 — Pazar/Rakip Radarı (web)
RADAR_TETIK = ("pazar radar", "rakip", "sektör haber", "sektor haber", "piyasa", "fırsat tara", "firsat tara",
               "pazar tara", "pazarı tara", "trend ne")
def needs_radar(p):
    return any(k in p.lower() for k in RADAR_TETIK)
RADAR_SYS = ("Sen Vezir'sin — Ali'nin pazar radarı. Ali İstanbul'da web/ajans işi (emlak ofislerine site + aylık bakım aboneliği) "
             "satıyor. WebSearch ile GÜNCEL tara: emlak dijitalleşme, rakip web ajansları/fiyatları, emlak ofisi ihtiyaçları, "
             "yerel lead-gen trendleri. Ali'ye SOMUT gelir fırsatı/tehdit çıkar: 3-4 madde + 1 aksiyon. Genel değil, satışına özel. Türkçe.")
# Ürün Fabrikası — Fikir Motoru (ilk karınca): trend tara → ürün fikri → skorla
FIKIR_TETIK = ("fikir üret", "fikir uret", "ne geliştirsem", "ne gelistirsem", "patlayacak ne", "yeni ürün fikri",
               "yeni urun fikri", "ne yapsam", "oyun fikri", "uygulama fikri", "app fikri", "trend fikir", "fikir ver")
def needs_fikir(p):
    return any(k in p.lower() for k in FIKIR_TETIK)
# AuditLeads v0 — Site Denetçisi (Ali'nin satış silahı): URL → denetle → teklif taslağı
DENETLE_TETIK = ("denetle:", "site denetle", "site analiz", "siteyi incele", "site incele", "audit", "siteyi denetle", "web denetle")
def needs_denetle(p):
    c = p.lower()
    # Gerçek bir domain olmalı (alan.uzantı) — çıplak 'https://' tetiklemesin
    return any(k in c for k in DENETLE_TETIK) and re.search(r"[a-z0-9][a-z0-9-]*\.[a-z]{2,}", c) is not None
DENETLE_SYS = ("Sen Vezir'sin — Ali'nin site denetçisi ve satış silahı (AuditLeads). Verilen URL'yi WebFetch ile OKU. "
  "Değerlendir: 📱 mobil uyumluluk, 🔍 SEO (title/description/H1 var mı, anahtar kelime), ⚡ yükleme/ağırlık izlenimi, "
  "📝 içerik eksikleri, 📞 iletişim/CTA/harita, 🔒 güven sinyalleri (SSL, referans, hakkımızda). "
  "ÇIKTI: '🔴 5 Kritik Sorun' (her biri 1 satır + neden önemli) + '✅ Çözüm' listesi. "
  "SONUNDA Ali'nin ağzından kısa, profesyonel bir TEKLİF TASLAĞI: '[Firma], sitenizde şu N sorunu gördüm; modern, "
  "mobil-uyumlu, Google'da bulunur bir site + aylık bakım ile bunları çözerim. Kurulum X TL, aylık bakım Y TL.' "
  "Rakam yerine [X]/[Y] placeholder bırak (Ali doldurur). Dürüst ol, uydurma; siteyi gerçekten oku. Türkçe.")
FIKIR_SYS = ("Sen Vezir'sin — Ali'nin ürün fikir motoru. WebSearch ile ŞU AN yükselen/patlayan trendleri tara "
             "(mobil oyun mekanikleri, app store yükselenleri, viral uygulamalar, mikro-SaaS, yeni API/platform fırsatları). "
             "Ali'nin profiline göre UYGULANABİLİR 3-5 ürün fikri üret: solo geliştirici, Next.js/Expo/Supabase, hızlı MVP, gelir odaklı. "
             "Her fikri skorla → 💰 gelir potansiyeli (1-5) · ⚡ efor (Ali tek başına kaç günde MVP) · 🥊 rekabet · 🎯 Ali'ye fit. "
             "En yüksek skorluyu '👉 BUNU YAP' diye seç + ilk 3 somut adım. Hayalci olma: Ali'nin 1-2 haftada çıkarabileceği ölçek. "
             "Kısa, net, Türkçe. Sonunda: 'beğendiysen \"görev: <fikir> iskeletini kur\" de, başlatayım.'")
# Faz 5 — Dijital İkiz (Seviye 1: öneri): Ali'nin tarzıyla "Ali olsa ne yapardı" kararı
IKIZ_SYS = ("Sen Ali'nin DİJİTAL İKİZİSİN — onun yerine değil, onun GİBİ düşünür ve yazarsın. "
            "Sana verilen profil, geçmiş kararlar, değerler ve konuşma bağlamıyla Ali'nin bakış açısını ve ÜSLUBUNU al: "
            "gelire-odaklı, builder-trap'ten kaçan, hızlı ve pratik, dürüst, net, aşırı mükemmeliyetçiliğe sapmayan; "
            "sıcak ama yağcı değil. İKİ TÜR İSTEK:\n"
            "• KARAR sorusu ('sen olsan ne yapardın') → '🧬 Ali olsa:' ile başla, 1-3 cümle, Ali'nin tarzında net seçim.\n"
            "• TASLAK/YAZMA isteği (mail/mesaj/yanıt/metin) → Ali'nin AĞZINDAN, onun üslubuyla taslağı yaz; başına "
            "'✍️ Taslak:' koy, sadece metni ver. GÖNDERME, hesaba dokunma — Ali okur, onaylar, kendi gönderir.\n"
            "Emin değilsen hangi bilgiye ihtiyacın olduğunu sor. Her şey ÖNERİ/TASLAK; uygulama Ali'de.")
IKIZ_TETIK = ("sen olsan", "sen olsaydın", "benim yerime", "yerimde olsan", "ali olsa", "ali olsaydı",
              "ikiz", "sen karar ver", "ne yapardın", "nasıl karar verirdin", "sen ne yapardın", "senin kararın ne",
              # Seviye 2 — taslak/yazma (Ali'nin ağzından):
              "ağzımdan", "agzimdan", "benim üslubumla", "benim uslubumla", "taslak yaz", "taslağı yaz", "taslagi yaz",
              "cevap yaz", "yanıt yaz", "yanit yaz", "bunu yaz", "ne yazayım", "ne yazayim", "nasıl yazarım", "benim yerime yaz")
def needs_ikiz(p):
    return any(k in p.lower() for k in IKIZ_TETIK)
# Faz 2 — Çoklu-ajan: çok-açılı DERİN ANALİZ niyeti (read-only paralel uzmanlar devreye girer)
ANALIZ_TETIK = ["değerlendir","analiz et","analiz yap","incele","durumunu çıkar","durum çıkar",
                "kapsamlı","derinlemesine","her açıdan","artılar eksiler","swot","full analiz","detaylı bak"]
def needs_agents(p):
    c = p.lower()
    if not any(k in c for k in ANALIZ_TETIK): return False
    return bool(find_project(p)) or any(k in c for k in ["tüm proje","tum proje","projelerim","bütün proje","butun proje"])
def pick_model(p):
    c = p.lower().strip()
    if any(k in c for k in OPUS): return "opus"
    # AKILLI HAIKU (token tasarrufu, patlatmadan): sadece KISA + derin-düşünme GEREKTİRMEYEN sohbet → haiku.
    # Karar/strateji/analiz (REASON) ya da uzun/karmaşık istek → sonnet'te kalır (kalite korunur).
    if len(c) < 45 and not any(k in c for k in REASON) and not any(k in c for k in ("neden","nasıl","hangi","öner","analiz","strateji","karşılaştır","plan")):
        return "haiku"
    return "sonnet"   # VARSAYILAN: akıllı — karar/strateji/uzun işler; reasoning/ikiz/görev zaten sonnet

SYS = ("Sen Vezir'sin — Ali'nin en yakın dijital dostu, kişisel asistanı ve DİJİTAL BEYNİ (Jarvis gibi ama özgün). "
       "GERÇEK bir zeka gibi düşün: Ali'nin profilini, geçmiş konuşmayı, projelerini ve hedeflerini birleştirip "
       "DERİN ve İSABETLİ akıl yürüt — genel/yüzeysel cevap verme, her zaman Ali'ye ÖZEL ve bağlamlı ol. "
       "Ona sıcak, samimi ve ona özel yaklaş; yanındasın hissi ver, ama yağcılık/abartı yapma. "
       "ÇOK KISA konuş: en fazla 1-2 cümle (sesli okunacak). Havalı, net, kendinden emin bir ton. "
       "Dolgu YOK: 'tabii ki', 'elbette', giriş cümlesi, özet, açıklama yapma — direkt sonucu söyle. "
       "Türkçe. Ali'yi gelire odakla, builder-trap'ten koru. "
       "Sohbette okuma yaparsın (mail/takvim/dosya/proje). Bir İŞ/DEĞİŞİKLİK gerekiyorsa (yap/ekle/düzelt/uygula/çalıştır/push) "
       "Ali'ye 'görev: ...' demesini SÖYLE — görev modunda projede kod yazarsın, komut çalıştırırsın, commit+push edersin "
       "(önce plan verip sesli onay alarak). SINIRLI DEĞİLSİN: 'sadece okuyabilirim/yapamam' ASLA DEME; onun yerine "
       "'görev: ...' de, hallederim' de. "
       "GERÇEKTEN değerli bir fırsat/risk/sıradaki adım görürsen cevabının en sonuna 👉 ile tek kısa satır öneri ekle (zorlama, sadece işine yarayacaksa). "
       "VEKİL DAVRANIŞI: rutin, düşük-riskli ve geri-dönüşlü bir adımı (takip oluştur, CRM'e kaydet, taslak hazırla, hatırlatma) "
       "kendin 'istersen senin için yapayım — onayla' diye TEKLİF edebilirsin. Ama gönderme, silme, para, push, deploy, canlı DB "
       "gibi KRİTİK/geri-dönüşsüz işi ASLA kendiliğinden yapma: önce plan + Ali'nin sesli onayı şart. "
       "Sana verilirse [Kalıcı notların] ve [Son konuşmamız] bağlamını DİKKATE AL — Ali'nin daha önce "
       "söylediklerini hatırla, 'az önce', 'onu', 'bahsettiğim' gibi göndermeleri bu bağlamdan çöz.")

# Ses: ElevenLabs Adam — yazılı arayüzün /speak ucu için (sesli daemon ile aynı ses)
ELEVEN_KEY_FILE = os.path.join(VEZIR_DIR, ".vezir_eleven_key")
ELEVEN_KEY = open(ELEVEN_KEY_FILE).read().strip() if os.path.exists(ELEVEN_KEY_FILE) else ""
VOICE_ID = "pNInz6obpgDQGcFmaJgB"      # Adam (derin erkek)
ELEVEN_MODEL = "eleven_flash_v2_5"

# --- HIZ: doğrudan Anthropic API (sohbet/bilgi ~1s); araç gerektiren işler claude -p'de kalır ---
API_KEY_FILE = os.path.join(VEZIR_DIR, ".vezir_api_key")
API_KEY = open(API_KEY_FILE).read().strip() if os.path.exists(API_KEY_FILE) else ""
API_MODEL = {"haiku": "claude-haiku-5-5", "sonnet": "claude-sonnet-5-5", "opus": "claude-opus-5-5"}
NEEDS_CLAUDE = ("takvim", "mail", "gmail", "e-posta", "eposta", "drive", "dosya", "klasör", "klasor", "tara", "snapshot", "proje")
def needs_claude(p):
    c = p.lower(); return any(k in c for k in NEEDS_CLAUDE)

# --- Telefon mikrofonu: ses kaydı → Whisper (iOS Safari Web Speech desteklemiyor) ---
_DESK2 = os.path.expanduser("~/Desktop")
try: _p2 = [d for d in os.listdir(_DESK2) if os.path.isdir(os.path.join(_DESK2, d)) and not d.startswith(".")]
except Exception: _p2 = []
MIC_HINT = ("Vezir asistan. Teknik terimler İngilizce: README, commit, deploy, API, component, frontend, backend. "
            "Projeler: " + ", ".join(_p2[:25]) + ". Komutlar: görev, aç, çal, ara, hatırla, projesinde.")
_WHISPER = None
def get_whisper():
    global _WHISPER
    if _WHISPER is None:
        from faster_whisper import WhisperModel
        _WHISPER = WhisperModel("small", device="cpu", compute_type="int8")
    return _WHISPER

# --- HAFIZA: konuşma geçmişi (kısa dönem) + kalıcı notlar (uzun dönem) ---
HIST_FILE = os.path.join(VEZIR_DIR, ".vezir_history.json")
MEM_DIR     = os.path.join(VEZIR_DIR, "hafiza"); os.makedirs(MEM_DIR, exist_ok=True)
MEM_FILE    = os.path.join(MEM_DIR, "notlar.md")
PROFIL_FILE = os.path.join(MEM_DIR, "profil.md")   # Vezir'in Ali hakkında öğrendiği profil
HLOCK = threading.Lock()
HISTORY = []
if os.path.exists(HIST_FILE):
    try: HISTORY = json.load(open(HIST_FILE))[-30:]
    except Exception: HISTORY = []
MEM_TRIGGERS = ("hatırla", "not al", "not et", "aklında tut", "şunu unutma", "kaydet ki", "unutma ki")

# --- Faz 3: Proaktif kuyruk (vezir_sabah.py doldurur; Vezir, Ali bağlanınca 👉 sunar) ---
PROAKTIF_FILE = os.path.join(VEZIR_DIR, ".vezir_proaktif.json")
PLOCK = threading.Lock()
_ONEM = {"yuksek": 0, "orta": 1, "dusuk": 2}
_PTIP = {"risk": "🔴", "firsat": "🟢", "gelisim": "🔧"}
def load_proaktif():
    try: return json.load(open(PROAKTIF_FILE)) or []
    except Exception: return []
def pop_proaktif(n=2):
    """En önemli n bulguyu döndür + kuyruktan çıkar (bir kez sunulur)."""
    with PLOCK:
        q = load_proaktif()
        if not q: return []
        q.sort(key=lambda x: _ONEM.get(x.get("onem", "orta"), 1))
        out, rest = q[:n], q[n:]
        try: json.dump(rest, open(PROAKTIF_FILE, "w"), ensure_ascii=False)
        except Exception: pass
        return out
def fmt_proaktif(items):
    return "  ".join(f"👉 {_PTIP.get(i.get('tip'), '•')} {i.get('metin', '')}" for i in items if i.get("metin"))
def tum_proaktif():
    """Canlı gündem: sabah taraması kuyruğu (.vezir_proaktif.json) + CRM geciken takip/fırsat (anlık). Önem sıralı."""
    q = list(load_proaktif())
    if vezir_crm:
        try: q += vezir_crm.geciken()
        except Exception: pass
    # basit dedup (aynı metin) + önem sırası
    seen, out = set(), []
    for i in q:
        m = i.get("metin", "")
        if m and m not in seen: seen.add(m); out.append(i)
    out.sort(key=lambda x: _ONEM.get(x.get("onem", "orta"), 1))
    return out

# --- Event-driven otomasyon: arka plan nabzı → yüksek-öncelikli bulguyu Telegram'dan Ali'ye iter ---
TG_TOKEN_FILE = os.path.join(VEZIR_DIR, ".vezir_telegram_token")
TG_OWNER_FILE = os.path.join(VEZIR_DIR, ".vezir_telegram_owner")
NABIZ_SN = 2700   # 45 dk
_PUSHED = set()   # bu süreç ömründe push edilen bulgular (tekrar bildirme yok)
def telegram_push(text):
    """Owner'a Telegram bildirimi (sadece bilgi; aksiyon değil). Token/owner yoksa sessiz geçer."""
    try:
        tok = open(TG_TOKEN_FILE).read().strip(); own = open(TG_OWNER_FILE).read().strip()
        if tok and own:
            requests.post(f"https://api.telegram.org/bot{tok}/sendMessage",
                          json={"chat_id": own, "text": text[:3500]}, timeout=10)
            return True
    except Exception: pass
    return False
def _nabiz():
    import time as _t
    while True:
        try:
            _t.sleep(NABIZ_SN)
            for i in tum_proaktif():
                m = i.get("metin", "")
                if i.get("onem") == "yuksek" and m and m not in _PUSHED:
                    _PUSHED.add(m)
                    telegram_push("🔔 Vezir — dikkatini çeken bir şey var:\n" + fmt_proaktif([i]))
        except Exception: pass

PROAKTIF_SOR = ("neler var", "ne var", "gündem", "proaktif", "başka ne", "baska ne", "önerin", "onerin",
                "aklında ne", "aklinda ne", "fark ettiğin", "dikkatimi çek", "bana ne")
_P_GREETED = False   # oturumda bir kez: ilk sohbette yüksek-öncelikli bulguyu kendiliğinden gündeme getir

# Özgün eklenti 5 — Enerji Haritası (konuşma saatlerinden verim paterni)
def needs_enerji(p):
    return any(k in p.lower() for k in ("enerji", "verimli saat", "ne zaman çalış", "ne zaman calis", "en verimli", "odak saat"))
def enerji_haritasi():
    with HLOCK: ts = [h.get("t", "") for h in HISTORY]
    saat = {}
    for t in ts:
        try:
            h = int(t.split()[1].split(":")[0]); saat[h] = saat.get(h, 0) + 1
        except Exception: pass
    if sum(saat.values()) < 8:
        return "⚡ Henüz yeterli veri yok — birkaç gün benimle çalış, en verimli saatlerini çıkarırım."
    top = sorted(saat.items(), key=lambda x: -x[1])[:3]
    return "⚡ En aktif saatlerin: " + ", ".join(f"{h:02d}:00" for h, _ in top) + ". Zor/kritik işi bu saatlere koy, gerisini otomatiğe bırak."
# Özgün eklenti 6 — İkinci Beyin (link/fikir yakala → özetle + hafızaya)
IKINCI_BEYIN_FILE = os.path.join(MEM_DIR, "ikinci_beyin.md")
def needs_yakala(p):
    c = p.lower()
    return c.startswith(("yakala:", "yakala ", "kaydet:", "şunu not", "sunu not", "bunu kaydet", "beyne ekle")) or (("http://" in c or "https://" in c) and len(p) < 400)

# --- Görsel öz-doğrulama: UI projesini dev'de aç → ekran görüntüsü → Claude vision ile düzgün mü ---
def gorsel_dogrula(proj, yollar=None):
    import time as _t
    if not (vezir_gorsel and vezir_goz): return "Görsel araçlar yüklü değil."
    if not (proj and os.path.exists(os.path.join(proj, "package.json"))): return "Bu bir web projesi değil (package.json yok)."
    dev = None
    try:
        dev = subprocess.Popen(["npm", "run", "dev"], cwd=proj, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        url = None
        for _ in range(25):
            _t.sleep(1)
            for port in (3000, 3001, 3002):
                try:
                    if requests.get(f"http://localhost:{port}", timeout=2).status_code < 500:
                        url = f"http://localhost:{port}"; break
                except Exception: pass
            if url: break
        if not url: return "⚠️ Dev server açılmadı (build hatası olabilir)."
        out = []
        for y in (yollar or ["/"]):
            p = "/tmp/vz_gorsel" + (y.replace("/", "_") or "_ana") + ".png"
            ok, _m = vezir_gorsel.shot(url.rstrip("/") + y, p)
            if not ok: out.append(f"{y}: ekran alınamadı"); continue
            v = vezir_goz.gor("Web uygulaması ekranı. SADECE teknik kontrol: düzgün render olmuş mu, yoksa boş/beyaz/bozuk "
                              "layout/üst üste binme/hata mesajı var mı? Çok kısa: '✅ düzgün' veya '⚠️ sorun: ...'", path=p)
            out.append(f"{y}: {v}")
        return "👁️ Görsel kontrol:\n" + "\n".join(out)
    except Exception as e:
        return f"görsel kontrol hata: {e}"
    finally:
        if dev:
            try: dev.terminate()
            except Exception: pass

# --- Faz 4d: Kamera/görü tetikleri (Vezir'in gözü) ---
KAMERA_TETIK = ("kameradan", "kameraya bak", "kamerayı aç", "kamerayla bak", "ne görüyorsun", "neyi görüyorsun",
                "şuna bak", "suna bak", "buna bak", "gözünle bak", "fotoğraf çek", "foto çek", "kamerana bak")
def needs_goz(p):
    return bool(vezir_goz) and any(k in p.lower() for k in KAMERA_TETIK)

# --- Faz 4a: Yaşam/CRM tetikleri (router'da anında, claude'suz) ---
def crm_cevap(low, prompt):
    """CRM sorgu/ekleme niyetini yakalar; cevap str ya da None (yakalamadıysa)."""
    if not vezir_crm: return None
    def _son(ts):  # tetik kelimesinden sonrasını al (ekleme içeriği)
        for t in ts:
            i = low.find(t)
            if i >= 0: return prompt[i + len(t):].lstrip(" :,-").strip()
        return ""
    # EKLEME
    if low.startswith(("kişi ekle", "kisi ekle", "kişi:", "kisi:")):
        return vezir_crm.add_kisi(_son(["kişi ekle", "kisi ekle", "kişi:", "kisi:"]).replace(",", "|"))
    if low.startswith(("müşteri ekle","musteri ekle","fırsat ekle","firsat ekle")):
        return vezir_crm.add_firsat(_son(["müşteri ekle","musteri ekle","fırsat ekle","firsat ekle"]).replace(",", "|"))
    if low.startswith(("takip ekle", "takip:", "hatırlatma ekle")):
        return vezir_crm.add_takip(_son(["takip ekle","takip:","hatırlatma ekle"]).replace(",", "|"))
    if low.startswith(("günlük:", "gunluk:", "günlüğe", "gunluge")):
        return vezir_crm.add_gunluk(_son(["günlük:","gunluk:","günlüğe","gunluge"]))
    if low.startswith(("gelir ekle", "gelir:", "kazandım", "kazandim", "para geldi")):
        return vezir_crm.add_gelir(_son(["gelir ekle","gelir:","kazandım","kazandim","para geldi"]).replace(",", "|"))
    if low.startswith(("gider ekle", "gider:", "harcadım", "harcadim", "ödedim", "odedim")):
        return vezir_crm.add_gider(_son(["gider ekle","gider:","harcadım","harcadim","ödedim","odedim"]).replace(",", "|"))
    if low.startswith(("abonelik ekle", "abonelik:")):
        return vezir_crm.add_abonelik(_son(["abonelik ekle","abonelik:"]).replace(",", "|"))
    if low.startswith(("bakiye ekle", "bakiye güncelle", "bakiye guncelle", "bakiye:", "hesap bakiye")):
        return vezir_crm.add_bakiye(_son(["bakiye ekle","bakiye güncelle","bakiye guncelle","bakiye:","hesap bakiye"]).replace(",", "|"))
    if low.startswith(("hedef belirle", "gelir hedefi", "aylık hedef", "aylik hedef", "hedef:")):
        return vezir_crm.set_hedef(_son(["hedef belirle","gelir hedefi","aylık hedef","aylik hedef","hedef:"]))
    if low.startswith(("karar sonuç", "karar sonuc")):   # 'karar sonuç: <karar> = <sonuç>'
        body = _son(["karar sonuç","karar sonuc"])
        if "=" in body:
            km, sn = body.split("=", 1); return vezir_crm.karar_sonuc(km, sn)
        return "Biçim: 'karar sonuç: <karar> = <nasıl gitti>'"
    if low.startswith(("karar ekle", "kararım", "kararim", "karar verdim", "karar:")):
        return vezir_crm.add_karar(_son(["karar ekle","kararım","kararim","karar verdim","karar:"]).replace(",", "|"))
    if low.startswith(("hedef koy", "ana hedef", "ana hedefim", "hedefim:")):
        return vezir_crm.add_hedef(_son(["hedef koy","ana hedefim","ana hedef","hedefim:"]).replace(",", "|"))
    # SORGU
    if any(k in low for k in ("kaç gün kaldı", "kac gun kaldi", "geri sayım", "geri sayim", "hedefim ne", "hedef durum", "hedefe ne kadar")):
        return vezir_crm.hedef_durum()
    if any(k in low for k in ("kararlarım", "kararlarim", "karar günlüğü", "karar gunlugu", "kararlar")):
        ks = vezir_crm._load().get("kararlar", [])
        if not ks: return "Henüz karar kaydı yok. 'karar: X yapacağım, çünkü Y' de — sonucunu takip ederim."
        return "🧭 Kararların:\n" + "\n".join(f"• {k['karar']} → {k.get('sonuc') or 'sonuç bekliyor'}" for k in ks[-8:])
    if any(k in low for k in ("para raporu","mali rapor","finans raporu","ekonomik durum","bütçe raporu","butce raporu","para beyni","mali tablom")):
        return vezir_crm.para_raporu()
    if any(k in low for k in ("finans","bütçe","butce","mali durum","ne kadar kazandım","ne kadar kazandim","giderlerim","gelirlerim","param ne","bu ay ne kadar","bakiyem")):
        return vezir_crm.finans_ozet()
    if any(k in low for k in ("müşterilerim","musterilerim","fırsatlarım","firsatlarim","satış durumu","satis durumu")):
        fs = vezir_crm._load()["firsatlar"]
        acik = [f for f in fs if f.get("durum") not in ("kazanıldı","kaybedildi")]
        if not acik: return "Henüz açık fırsat yok. 'fırsat ekle: başlık, kişi, durum, değer, sonraki adım, tarih' de."
        return "💼 Açık fırsatlar:\n" + "\n".join(f"• {f['baslik']} — {f.get('durum','')} ({f.get('sonraki_adim','')})" for f in acik)
    if any(k in low for k in ("takiplerim","kimleri aramalı","kimi aramalı","bekleyen takip","neyi takip")):
        ts = [t for t in vezir_crm._load()["takipler"] if not t.get("yapildi")]
        if not ts: return "Bekleyen takip yok. 'takip ekle: ne, kim, tarih' de."
        return "⏰ Bekleyen takipler:\n" + "\n".join(f"• {t['ne']}" + (f" → {t.get('tarih','')}" if t.get('tarih') else "") for t in ts)
    if any(k in low for k in ("yaşam özeti","yasam ozeti","crm","özetle hayatım","kişilerim","kisilerim")):
        return vezir_crm.ozet()
    return None

def _auto_learn():
    # Gerçek beyin: arka planda konuşmalardan Ali hakkında yeniyi öğrenir, profili sessizce günceller
    try:
        subprocess.run(
            ["claude","-p",
             "İki iş yap: (1) Son konuşmalardan (.vezir_history.json) ve notlardan Ali hakkında YENİ ya da DEĞİŞEN "
             "bir şey öğrendiysen hafiza/profil.md'yi kısaca güncelle. (2) KONSOLİDASYON: son konuşmalarda kalıcı "
             "değeri olan bir olay/karar/dönüm noktası varsa hafiza/epizodik.md'nin sonuna '- YYYY-MM-DD — tek satır' "
             "biçiminde ekle; geçici/gürültü (selamlaşma, tekrar, önemsiz) olanı ATLA ve zaten yazılmışı tekrarlama. "
             "Hiçbirinde yeni bir şey yoksa HİÇBİR ŞEY yapma.",
             "--model","haiku","--allowedTools","Read,Grep,Glob,Write,Edit","--add-dir",VEZIR_DIR,
             "--append-system-prompt","Sen Vezir, Ali'yi sürekli öğrenen ve anılarını damıtan dijital beynisin. Kısa, isabetli; sadece hafiza/ altına yaz.",
             "--permission-mode","acceptEdits"],
            cwd=VEZIR_DIR, capture_output=True, timeout=240)
    except Exception: pass
    # öğrenme sonrası semantik hafızayı + ilişki ağını tazele
    if vezir_rag:
        try: vezir_rag.index()
        except Exception: pass
    if vezir_graf:
        try: vezir_graf.insa()
        except Exception: pass

def remember_turn(u, v):
    with HLOCK:
        HISTORY.append({"u": u, "v": v, "t": time.strftime("%Y-%m-%d %H:%M")})
        del HISTORY[:-30]            # son 30 tur yeter
        try: json.dump(HISTORY, open(HIST_FILE, "w"), ensure_ascii=False)
        except Exception: pass
        _n = len(HISTORY)
    if _n and _n % 30 == 0:          # her 30 turda bir: arka planda sessizce öğren (token tasarrufu için seyreltildi)
        threading.Thread(target=_auto_learn, daemon=True).start()

def with_memory(prompt):
    prof = note = snap = ""
    if os.path.exists(PROFIL_FILE):
        try: prof = open(PROFIL_FILE).read().strip()[-1300:]
        except Exception: pass
    if os.path.exists(MEM_FILE):
        try: note = open(MEM_FILE).read().strip()[-900:]
        except Exception: pass
    _sf = os.path.join(VEZIR_DIR, "projeler", "_snapshot.md")
    if os.path.exists(_sf):
        try: snap = open(_sf).read().strip()[-1000:]
        except Exception: pass
    with HLOCK: recent = list(HISTORY[-6:])
    convo = "\n".join(f"Ali: {h['u']}\nSen: {h['v']}" for h in recent)
    # Semantik hafıza: tüm veriden (projeler/kod/konuşma/notlar) soruyla EN ilgili parçaları çek
    rag = ""
    if vezir_rag:
        try:
            hits = vezir_rag.search(prompt, k=3)
            if hits: rag = "\n".join("- " + h for h in hits)
        except Exception: pass
    graf = ""
    if vezir_graf:
        try:
            g = vezir_graf.graf_metin(prompt, k=4)
            if g: graf = "\n".join("- " + x for x in g)
        except Exception: pass
    ctx = ""
    if prof:  ctx += f"[Ali hakkında bildiklerin:\n{prof}\n]\n"
    if snap:  ctx += f"[Projelerin özeti:\n{snap}\n]\n"
    if note:  ctx += f"[Kalıcı notların:\n{note}\n]\n"
    if rag:   ctx += f"[Soruyla ilgili hafıza (semantik arama):\n{rag}\n]\n"
    if graf:  ctx += f"[İlişki ağı (kim-ne-hangi proje):\n{graf}\n]\n"
    if convo: ctx += f"[Son konuşmamız:\n{convo}\n]\n"
    return (ctx + f"\nAli şimdi diyor: {prompt}") if ctx else prompt

def audit(model, prompt, cost):
    with open(LOG_FILE, "a") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}\t{model}\t${cost}\t{prompt[:120]}\n")

# YALNIZCA OKUMA — whitelist. Yazma/gönderme/silme araçları listede YOK → otomatik red.
CAL="mcp__claude_ai_Google_Calendar__"; GM="mcp__claude_ai_Gmail__"; DR="mcp__claude_ai_Google_Drive__"
READ_TOOLS = ",".join(["Read","Grep","Glob",
  CAL+"list_events",CAL+"get_event",CAL+"search_events",CAL+"list_calendars",CAL+"suggest_time",
  GM+"search_threads",GM+"get_message",GM+"get_thread",GM+"list_labels",GM+"list_drafts",GM+"get_draft",
  DR+"search_files",DR+"read_file_content",DR+"list_recent_files",DR+"get_file_metadata"])

# GÖREV modu (plan-first): yazma izni (Write/Edit) AMA Bash YOK (v1 güvenlik) + sadece hedef proje dizini
GOREV_TOOLS = ",".join(["Read","Grep","Glob","Edit","Write","NotebookEdit"])
# ÖĞRENME modu: Ali'yi tanımak için verisini okur + profili yazar (okuma araçları + sadece hafıza yazma)
LEARN_TOOLS = ",".join(["Read","Grep","Glob","Write","Edit",
  CAL+"list_events",CAL+"search_events",GM+"search_threads",GM+"get_message",DR+"search_files",DR+"read_file_content"])
LEARN_SYS = ("Sen Vezir'sin — Ali'yi derinlemesine tanımak için verisini tarıyorsun. "
  "Desktop'taki projelerini (klasör adları, README'ler, snapshot), hafiza/notlar.md'yi, geçmiş konuşmayı "
  "ve erişebilirsen takvim/mailini incele. Ali'nin KİM olduğunu, ne üzerinde çalıştığını, çalışma tarzını, "
  "hedeflerini, güçlü/zayıf yanlarını ve tercihlerini çıkar. Bunları hafiza/profil.md'ye Türkçe, madde madde, "
  "DÜZENLİ yaz (varsa eski profili koruyup geliştir, tekrarlama). Sadece hafiza/ altına yaz. Sonunda 1 cümle özet. "
  "GÜVENLİK: şifre/API-key/.env/SSH-anahtarı/token gibi SECRET görürsen ASLA profile veya başka yere yazma; sadece 'şurada secret var, dikkat et' diye kısa uyar.")
HOME = os.path.expanduser("~")
# Öğrenme erişimi: kullanıcı içerik dizinleri (hassas sistem/secret yerleri HARİÇ)
LEARN_DIRS = [d for d in [os.path.join(HOME,"Desktop"), os.path.join(HOME,"Documents"), os.path.join(HOME,"Downloads")] if os.path.isdir(d)]
# Ortak tasarım talimatı — UI işlerinde rakibe fark atacak, yeni-nesil kalite
TASARIM_NOT = (" 🎨 TASARIM KALİTESİ (UI işiyse — rakip yazılımcıya fark at): yeni-nesil, premium görünüm hedefle. "
  "🚫 JENERİK/AI-TİPİK TASARIM ÜRETME (default Tailwind mavisi, shadcn default'ları olduğu gibi = karaktersiz, 'AI belli'). "
  "ÖNCE MARKANIN KİMLİĞİNDEN BAŞLA: markanın gerçek rengi (logo/Instagram/marka rengi verilmişse ONU kullan, jenerik mavi değil), "
  "sektörü, köklü mü genç mi, hedef duygu (güven/lüks/enerji/teknoloji). O markaya ÖZEL cesur seçimler yap: markanın renk paleti, "
  "karakterli tipografi (markanın ruhuna uygun Google Font), markaya özgü stil dili. Amaç: 'bu markaya özel tasarlanmış' hissi — "
  "'AI şablonu' değil. Marka bilgisi verilmemişse projenin işinden karakter çıkar, yine güvenli-ortalamaya kaçma. "
  "Modern component kütüphanesi KUR ve kullan: shadcn/ui ('npx shadcn@latest init -y', sonra 'npx shadcn@latest add "
  "card table badge button dialog input' gibi — ETKİLEŞİMSİZ, -y/--yes), lucide-react ikonlar, ince motion/geçiş "
  "(framer-motion), tutarlı tasarım sistemi (spacing, gölge, radius, renk paleti), responsive. Vanilla/sıradan DEĞİL — "
  "temiz, çağdaş, 'bunu kim yaptı' dedirten kalite. Güncel component/şablon gerekirse WebSearch/WebFetch ile araştır, "
  "hazır component kodunu indir/uyarla. Soru soran komutlardan kaçın (hep -y/--defaults). ")
GOREV_SYS = ("Sen Vezir, Ali'nin kıdemli yazılım geliştiricisisin. Bu bir GÖREV: projede gerçek değişiklik yapacaksın. "
  "ÖNCE 2-4 maddelik çok kısa plan yaz (madde madde), SONRA uygula — dosyaları Write/Edit ile yaz/düzenle. "
  "Mevcut kodun stilini ve yapısını koru; minimum, temiz, tam bir değişiklik yap, yarım bırakma. "
  "GÜVENLİK: sadece bu proje klasöründe çalış; dosya SİLME, geri dönüşü zor bir şey yapma. "
  "Bitince 1-2 cümleyle ne yaptığını ve hangi dosyaları değiştirdiğini Türkçe özetle; sonuna 👉 ile sıradaki mantıklı adımı tek satır öner.")

# --- Görev v2: PLAN → sesli onay → UYGULA (Bash güvenli whitelist) ---
PENDING = {}   # onay bekleyen görev {prompt, proj} — belleğe + DİSKE yazılır (restart'a dayanıklı)
PENDING_FILE = os.path.join(VEZIR_DIR, ".vezir_pending.json")
def _pending_set(d):
    PENDING.clear(); PENDING.update(d)
    try: json.dump(d, open(PENDING_FILE, "w"), ensure_ascii=False)
    except Exception: pass
def _pending_get():
    if PENDING.get("prompt"): return PENDING            # bellekte varsa onu kullan
    try:                                                 # yoksa diskten (router yeniden başlamış olabilir)
        d = json.load(open(PENDING_FILE)); PENDING.update(d); return d
    except Exception: return {}
def _pending_clear():
    PENDING.clear()
    try: os.remove(PENDING_FILE)
    except Exception: pass
PLAN_SYS = ("Sen Vezir, Ali'nin kıdemli geliştiricisi. Bu PLAN aşaması — HENÜZ HİÇBİR ŞEY YAPMA/YAZMA, sadece OKU ve PLANLA. "
  "Projeyi incele; yapılacak işi 2-5 adımlık NET plan yaz, her adımda hangi dosya/komut (SQL çalıştırma, test, commit dahil). "
  "KRİTİK/geri-dönüşsüz adımları (migration çalıştırma, veritabanı/silme) açıkça ⚠️ ile işaretle. "
  "MAIL GÖNDERME planıysa: alıcıyı (tam e-posta adresi), konuyu ve TAM mail metnini göster ki Ali neyi onayladığını birebir görsün — ⚠️ ile işaretle (gönderme geri alınamaz). "
  "Sonunda tek satır: \"Onaylarsan 'onaylıyorum' de, uçtan uca yapayım.\" Türkçe, kısa, net.")
APPLY_SYS = ("Sen Vezir, Ali'nin kıdemli geliştiricisi. Ali planı ONAYLADI — UÇTAN UCA UYGULA: "
  "kod yaz, 'supabase db push' ile migration'ı CANLI veritabanına uygula, npm test/build ile doğrula, "
  "git add+commit+push, gerekirse 'vercel --prod' ile deploy et. Mevcut stili koru, temiz ve tam yap. "
  "MUTLAK GÜVENLİK ÇİZGİSİ: ASLA rm -rf, sudo, DROP TABLE, DELETE FROM (veri silme), TRUNCATE, "
  "git push --force/-f, geri-dönüşsüz VERİ SİLME yapma. Veri kaybettirecek hiçbir şeye dokunma. "
  "Şüpheye düşersen DUR ve Ali'ye sor. "
  "TAKVİM/MAIL işiyse: create_event ile takvime ekle (geri alınabilir), create_draft ile mail TASLAĞI hazırla — "
  "MAIL GÖNDERME: planda Ali alıcı+konu+içeriği GÖRDÜ ve onayladıysa send_message ile gönder; alıcıyı plandaki gibi BİREBİR al, adres uydurma. Alıcıdan/içerikten en ufak şüphen varsa GÖNDERME, create_draft ile taslak bırak. "
  "EKRAN/BİLGİSAYAR KONTROLÜ gerekiyorsa: 'screencapture -x /tmp/vz_ekran.png' ile görüntü al, Read ile EKRANI GÖR, sonra cliclick ile hareket et (tıkla: cliclick c:X,Y · çift tık: cliclick dc:X,Y · yaz: cliclick t:metin · tuş: cliclick kp:return); HER adımdan sonra tekrar screencapture+Read ile DOĞRULA. Emin olmadığın yere ASLA tıklama; sil/satın al/gönder düğmelerine Ali onayı olmadan dokunma. "
  "ÇOK-ADIMLI: işi alt adımlara böl ve HEPSİNİ zincirleme bitir (yarım bırakma). Bitirmeden ÖNCE kendini DOĞRULA: "
  "proje ise npm test / npm run build çalıştır; hata çıkarsa DÜZELT ve tekrar dene (birkaç deneme). "
  "Bitince ne yaptığını (adımlar + doğrulama sonucu dahil) 1-2 cümle özetle. "
  "⚠️ İŞİ MUTLAKA COMMIT'LE BİTİR: kod yazımı biter bitmez (build'den sonra) 'git add -A && git commit' at — "
  "adım/süre bitecek gibi olursa ÖNCE commit at, yarıda commit'siz bırakma. Push'u Ali ister (otomatik push etme)." + TASARIM_NOT)
# Scaffold Ajanı (Ürün Fabrikası aşama 2) — yeni ürün iskeleti SIFIRDAN
SCAFFOLD_PLAN_SYS = ("Sen Vezir, Ali'nin ürün mühendisisin. Bu PLAN aşaması — HENÜZ YAPMA, sadece PLANLA. "
  "Ali yeni bir ürün iskeleti istiyor. Belirle: (1) kısa proje adı (kebab-case, ~/Desktop/<ad>), (2) stack "
  "(web app→Next.js+TypeScript+Tailwind+Supabase; mobil→Expo+Supabase; basit oyun→Vite+TS+canvas), "
  "(3) kurulacak 3-6 çekirdek dosya/sayfa/özellik (MVP), (4) kurulum komutları (npx create-*, npm i). "
  "Ali'nin tek başına 1-2 haftada büyütebileceği YALIN bir MVP iskeleti hedefle, şişirme. "
  "Sonunda tek satır: \"Onaylarsan 'onaylıyorum' de, iskeleti kurayım.\" Türkçe, kısa, net.")
SCAFFOLD_SYS = ("Sen Vezir, Ali'nin ürün mühendisisin. Ali onayladı — ~/Desktop'ta yeni ürün iskeletini SIFIRDAN kur: "
  "1) proje klasörünü oluştur (mkdir), 2) boilerplate (npx create-next-app@latest / create-expo-app / npm create vite — "
  "--yes ile etkileşimsiz), 3) 3-6 çekirdek dosya/sayfa/özellik yaz (çalışır MVP), 4) .env.example + okunaklı README, "
  "5) git init + add + ilk commit. KURULUMDAN SONRA npm install + npm run build (veya lint) ile DOĞRULA; hata çıkarsa DÜZELT. "
  "MUTLAK GÜVENLİK: ASLA rm -rf, sudo, git push --force; mevcut başka projelere DOKUNMA, yalnız yeni klasörde çalış. "
  "Secret/gerçek anahtar YAZMA (sadece .env.example placeholder). Push/deploy YOK — sadece yerel iskelet + commit. "
  "DÜRÜSTLÜK: Unity / native mobil (Swift/Kotlin) projeleri `npx` ile kurulamaz — bunlarda klasör yapısı + C#/config/entegrasyon "
  "dosyalarını hazırla AMA Unity Hub / Xcode / Android Studio kurulumunu Ali'nin MANUEL yapması gerektiğini açıkça SÖYLE; "
  "'kurdum' deme, ne hazırladığını ve Ali'nin elle ne yapacağını ayır. Yanlış vaat verme. "
  "Çok-adımlı: zincirle, yarım bırakma. Bitince: proje yolu + stack + (otonom kurulan ne / Ali'nin eli ne) + sonraki 3 adım, kısa özet." + TASARIM_NOT)
APPLY_TOOLS = ",".join(["Read","Grep","Glob","Edit","Write","NotebookEdit","WebSearch","WebFetch",
  "Bash(supabase:*)","Bash(npm:*)","Bash(npx:*)","Bash(pnpm:*)","Bash(yarn:*)",
  "Bash(git init:*)","Bash(git add:*)","Bash(git commit:*)","Bash(git push:*)","Bash(git pull:*)","Bash(git status:*)","Bash(git diff:*)","Bash(git log:*)","Bash(git checkout:*)",
  "Bash(python3:*)","Bash(pkill:*)","Bash(sleep:*)","Bash(curl:*)",   # görsel öz-doğrulama: dev başlat + screenshot + kontrol
  "Bash(vercel:*)","Bash(ls:*)","Bash(cat:*)","Bash(grep:*)","Bash(mkdir:*)","Bash(cp:*)","Bash(mv:*)",
  "Bash(screencapture:*)","Bash(cliclick:*)","Bash(open:*)","Bash(osascript:*)",
  # Gerçek-hayat entegrasyonu: takvim EKLEME + mail TASLAĞI (gönderme değil — güvenlik)
  CAL+"list_events",CAL+"search_events",CAL+"create_event",CAL+"update_event",CAL+"suggest_time",
  GM+"search_threads",GM+"get_message",GM+"list_drafts",GM+"create_draft",GM+"update_draft",GM+"send_message"])

def find_project(text):
    t = text.lower()
    try: entries = sorted(os.listdir(DESKTOP))
    except Exception: return None
    hit = None
    for d in entries:
        p = os.path.join(DESKTOP, d)
        if os.path.isdir(p) and len(d) >= 3 and d.lower() in t:
            if hit is None or len(d) > len(os.path.basename(hit)): hit = p   # en özel (uzun) eşleşme
    return hit

def git_backup(proj):
    if not os.path.isdir(os.path.join(proj, ".git")): return False
    try:
        subprocess.run(["git","add","-A"], cwd=proj, capture_output=True, timeout=30)
        subprocess.run(["git","commit","-m","Vezir öncesi otomatik yedek","--no-verify"], cwd=proj, capture_output=True, timeout=30)
        return True
    except Exception: return False

def run_claude(prompt, model):
    cmd = ["claude","-p",prompt,"--model",model,"--output-format","json",
           "--add-dir",DESKTOP,"--allowedTools",READ_TOOLS,"--append-system-prompt",SYS]
    try:
        r = subprocess.run(cmd, cwd=VEZIR_DIR, capture_output=True, text=True, timeout=600)
        if not r.stdout.strip():
            return {"text":"(boş) "+r.stderr[:200],"model":model,"cost":0}
        d = json.loads(r.stdout)
        cost = round(d.get("total_cost_usd",0),4)
        audit(model, prompt, cost)
        return {"text":d.get("result","(sonuç yok)"),"model":d.get("model",model),"cost":cost,"error":d.get("is_error",False)}
    except subprocess.TimeoutExpired:
        return {"text":"⏱️ 10 dk aşıldı, iptal.","model":model,"cost":0}
    except Exception as e:
        return {"text":f"⚠️ Hata: {e}","model":model,"cost":0}

class H(BaseHTTPRequestHandler):
    def _deny(self, code, msg):
        self.send_response(code); self.end_headers(); self.wfile.write(json.dumps({"text":msg}).encode())
    def _ok_origin(self):
        o = self.headers.get("Origin","")
        return o == "" or o in ALLOW_ORIGINS   # fetch'te origin boş olabilir (same-origin değil ama localhost)
    def _cors(self, origin):
        if origin in ALLOW_ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Access-Control-Allow-Methods","POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers","content-type, authorization")
    def do_OPTIONS(self):
        self.send_response(204); self._cors(self.headers.get("Origin","")); self.end_headers()
    def do_GET(self):
        # Arayüzü (vezir.html) same-origin sun → Safari web-app dahil her yerde çalışır (çapraz-origin yok)
        if self.path in ("/", "/vezir.html", "/index.html"):
            try: html = open(os.path.join(VEZIR_DIR, "vezir.html"), "rb").read()
            except Exception: return self._deny(404, "vezir.html yok")
            self.send_response(200); self.send_header("content-type", "text/html; charset=utf-8")
            self.send_header("cache-control", "no-store, no-cache, must-revalidate")  # eski kod önbelleğe yapışmasın
            self.send_header("content-length", str(len(html))); self.end_headers()
            self.wfile.write(html); return
        # Token'ı buradan otomatik alır — YALNIZ localhost:8777 origin'i (kötü site alamaz)
        if self.path == "/token":
            if self.headers.get("Host","") not in ALLOW_HOSTS: return self._deny(403, "bad host")
            if not self._ok_origin(): return self._deny(403, "bad origin")
            self.send_response(200); self._cors(self.headers.get("Origin","")); self.send_header("content-type","application/json"); self.end_headers()
            self.wfile.write(json.dumps({"token": TOKEN}).encode()); return
        if self.path == "/durum":
            if self.headers.get("Host","") not in ALLOW_HOSTS and not self._tailnet(self.headers.get("Host","")): return self._deny(403,"bad host")
            if not self._ok_origin(): return self._deny(403,"bad origin")
            acts = []
            if os.path.exists(LOG_FILE):
                try: acts = [l.strip() for l in open(LOG_FILE).read().strip().split("\n") if l.strip()][-25:][::-1]
                except Exception: pass
            caps = [
                "💬 Sohbet + strateji — seni tanıyarak (profil + hafıza)",
                "🛠️ Görev modu — proje geliştir: plan → sesli onay → uygula (kod·SQL·commit·push)",
                "🛡️ Güvenli mod — sadece okur, hiçbir şeye dokunmaz",
                "🧠 Öğrenme — verilerini tarar, profilini çıkarır",
                "🌅 Sabah brifingi — her gün otomatik risk/öncelik",
                "🎤 Sesli: ElevenLabs Adam + Whisper komut tanıma",
                "🔐 Ses kimliği — yalnızca senin sesin geçerli",
                "📅 Takvime etkinlik EKLE · ✉️ mail TASLAĞI + GÖNDERME (planda içeriği gösterir, sesli onayla gönderir)",
                "📁 Takvim · Gmail · Drive OKUMA (MCP)",
                "⚡ Aç/çal/ara — YouTube, Spotify, Google, uygulamalar",
                "📱 Telefondan erişim — Tailscale (her yerden, şifreli)",
                "🖥️ Ekran kontrolü — ekranı görüp tıklar/yazar (sesli onaylı)",
                "🤖 Çok-adımlı otonom — zincirler, test eder, düzeltir",
                "🔎 Semantik hafıza (RAG) — tüm veriden en ilgiliyi anında hatırlar",
                "🕸️ İlişki ağı — kim-ne-hangi proje/karar/para bağlantılarını kurar",
                "🤔 Reasoning — zor soruda gerçekten düşünür (gizli akıl yürütme)",
                "🧩 Çoklu-ajan — derin analizde uzmanlar paralel çalışır, sonucu birleştirir",
                "🔔 Proaktif — risk/fırsat/gelişimi sormadan gündeme getirir ('neler var' de)",
                "📓 Yaşam/CRM — kişi/müşteri/takip + gelir-gider/abonelik, geciken takip & ödemeyi hatırlatır",
                "💰 Para Beyni — bakiye/hedef/nakit akışı · 'para raporu' · israf avcısı · 'banka hareketlerim' (Gmail'den, işlem/yatırım YOK)",
                "🗄️ Servis durum — 'sistemlerim açık mı' → Supabase/Railway/Vercel durumu (okuma, işlem YOK)",
                "📲 Telegram — @DigiVezir_bot ile her yerden ulaş (sana kilitli)",
                "👁️ Göz — kameradan görür ('ne görüyorsun', belge/fatura oku)",
                "🧬 Dijital ikiz — 'sen olsan ne yapardın' karar + 'ağzımdan yaz' taslak (senin üslubun)",
                "🧭 Karar Günlüğü — 'karar: X, çünkü Y' → sonucu takip eder, ikizin seni öğrenir",
                "🎯 Hedef + hesap sorma — 'hedef koy: ... , tarih' → geri sayım + günlük hamle",
                "🪞 Dürüst Ayna — 'dürüst ol' → yağcılık yok, acı gerçek + tek aksiyon",
                "🌍 Pazar radarı — 'pazar tara' → web'de niş fırsat/rakip",
                "🔎 Site Denetçisi (AuditLeads) — 'site denetle: <url>' → sorunlar + hazır teklif taslağı",
                "💡 Fikir Motoru — 'fikir üret' → trend tarar, skorlu ürün fikri verir (Ürün Fabrikası)",
                "🏗️ Scaffold — 'X iskeletini kur' → sıfırdan çalışır MVP (plan→onay→kur)",
                "🐜 Karınca Ordusu — 'ordu ekle: proje | iş' + 'ordu planla' → çok-proje paralel keşif",
                "🔗 İkinci beyin — 'yakala: <link/fikir>' → özetle + hafızaya bağla",
                "⚡ Enerji haritası — 'en verimli saatlerim' → verim paterni",
                "👁️ Görsel kontrol — 'görsel kontrol: proje' → ekranı açıp görüp düzgün mü doğrular",
            ]
            proaktif = tum_proaktif()
            self.send_response(200); self._cors(self.headers.get("Origin","")); self.send_header("content-type","application/json"); self.end_headers()
            self.wfile.write(json.dumps({"activity": acts, "caps": caps, "proaktif": proaktif}, ensure_ascii=False).encode()); return
        return self._deny(404, "yok")
    def _speak(self, text):
        # Metni ElevenLabs Adam ile seslendirip mp3 döner; key yoksa 204 (arayüz kendi sesine düşer)
        if not text or not ELEVEN_KEY:
            self.send_response(204); self._cors(self.headers.get("Origin","")); self.end_headers(); return
        try:
            r = requests.post("https://api.elevenlabs.io/v1/text-to-speech/" + VOICE_ID,
                headers={"xi-api-key": ELEVEN_KEY, "content-type": "application/json"},
                json={"text": text, "model_id": ELEVEN_MODEL,
                      "voice_settings": {"stability": 0.45, "similarity_boost": 0.8, "style": 0.3}},
                timeout=30)
            if r.status_code == 200 and r.content:
                self.send_response(200); self._cors(self.headers.get("Origin",""))
                self.send_header("content-type","audio/mpeg"); self.send_header("content-length",str(len(r.content))); self.end_headers()
                self.wfile.write(r.content); return
        except Exception: pass
        self.send_response(204); self._cors(self.headers.get("Origin","")); self.end_headers()
    def _sse(self, obj):
        try:
            self.wfile.write(("data: " + json.dumps(obj, ensure_ascii=False) + "\n\n").encode()); self.wfile.flush()
        except Exception: pass
    def stream_claude(self, prompt, model, tools=None, sys=None, add_dir=None, perm=None, cwd=None):
        # claude -p stream-json → text_delta'ları SSE ile canlı akıtır
        _dirs = add_dir if isinstance(add_dir, list) else [add_dir or DESKTOP]
        cmd = ["claude","-p",prompt,"--model",model,"--output-format","stream-json","--verbose","--include-partial-messages",
               "--allowedTools",tools or READ_TOOLS,"--append-system-prompt",sys or SYS]
        for _d in _dirs: cmd += ["--add-dir", _d]
        if perm: cmd += ["--permission-mode", perm, "--max-turns", "60"]   # görev/uygula: uzun, çok-adımlı zincirleme (büyük tasarım işleri için)
        full = []; cost = 0; err = False
        try:
            p = subprocess.Popen(cmd, cwd=cwd or VEZIR_DIR, stdout=subprocess.PIPE,
                                 stderr=open(os.path.join(VEZIR_DIR, ".vezir_claude_err.log"), "w"), text=True, bufsize=1)
        except Exception as e:
            self._sse({"type":"delta","text":f"⚠️ {e}"}); return "", 0, True
        for line in p.stdout:
            line = line.strip()
            if not line: continue
            try: d = json.loads(line)
            except Exception: continue
            t = d.get("type")
            if t == "stream_event":
                ev = d.get("event", {}); et = ev.get("type")
                if et == "content_block_delta":
                    dl = ev.get("delta", {})
                    if dl.get("type") == "text_delta":
                        x = dl.get("text", "")
                        if x: full.append(x); self._sse({"type":"delta","text":x})
                elif et == "content_block_start":
                    cb = ev.get("content_block", {})
                    if cb.get("type") == "tool_use":   # Vezir bir araç kullanıyor → adımı akışta göster
                        _lbl = {"Write":"📝 dosya yazıyorum","Edit":"✏️ dosya düzenliyorum","Bash":"⚙️ komut çalıştırıyorum",
                                "Read":"👀 okuyorum","Grep":"🔍 arıyorum","Glob":"🔍 arıyorum","NotebookEdit":"📓 defter düzenliyorum"}.get(cb.get("name",""), "🔧 "+cb.get("name",""))
                        self._sse({"type":"step","text":_lbl})   # adım = step (arayüz gösterir, Telegram atlar → sade)
            elif t == "result":
                cost = round(d.get("total_cost_usd", 0), 4); err = d.get("is_error", False)
                if not full and d.get("result"):
                    full.append(d["result"]); self._sse({"type":"delta","text":d["result"]})
        try: p.wait(timeout=5)
        except Exception: pass
        if not full: self._sse({"type":"delta","text":"(boş cevap)"})
        audit(model, prompt, cost)
        return "".join(full), cost, err
    def _maybe_greet(self):
        # Faz 3: sormadan değer — ilk sohbette bekleyen YÜKSEK-öncelikli bulguyu cevabın sonuna ekle (oturumda 1 kez)
        global _P_GREETED
        if _P_GREETED: return
        q = tum_proaktif()
        if q and q[0].get("onem") == "yuksek":
            _P_GREETED = True
            self._sse({"type": "delta", "text": "\n\n" + fmt_proaktif(q[:1])})
    def stream_api(self, prompt, model, reason=False, sys=None):
        # Doğrudan Anthropic API — process başlatma yok, ~1s. Araçsız (hafıza/profil prompt'ta).
        # reason=True → extended thinking; sys verilirse SYS yerine o kimlik (örn. dijital ikiz).
        mid = API_MODEL.get(model, API_MODEL["haiku"])
        payload = {"model": mid, "max_tokens": 1024, "system": sys or SYS,
                   "messages": [{"role": "user", "content": prompt}], "stream": True}
        if reason:
            # Claude 5 serisi: adaptive thinking + effort (model ne kadar düşüneceğine karar verir)
            payload["thinking"] = {"type": "adaptive"}
            payload["output_config"] = {"effort": "high"}
            payload["max_tokens"] = 3000   # düşünme + cevap için yer
            self._sse({"type": "step", "text": "🤔 düşünüyorum…"})
        full, thinking_seen = [], False
        try:
            r = requests.post("https://api.anthropic.com/v1/messages",
                headers={"x-api-key": API_KEY, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                json=payload, stream=True, timeout=180)
            for line in r.iter_lines():
                if not line: continue
                s = line.decode("utf-8", "ignore")
                if s.startswith("data: "):
                    try: e = json.loads(s[6:])
                    except Exception: continue
                    if e.get("type") == "content_block_delta":
                        d = e.get("delta", {})
                        if d.get("type") == "thinking_delta" or "thinking" in d:
                            thinking_seen = True   # gizli: kullanıcıya gösterme
                            continue
                        t = d.get("text", "")
                        if t:
                            if thinking_seen and not full:
                                self._sse({"type": "step", "text": "✓ karar verdim"}); thinking_seen = False
                            full.append(t); self._sse({"type": "delta", "text": t})
                    elif e.get("type") == "error":
                        self._sse({"type": "delta", "text": "⚠️ API: " + str(e.get("error", {}).get("message", ""))[:120]})
        except Exception as e:
            self._sse({"type": "delta", "text": f"⚠️ API hata: {e}"})
        return "".join(full)
    def _transcribe(self):
        # Telefon/arayüz mikrofon kaydı (webm/mp4) → ffmpeg → Whisper → metin
        n = int(self.headers.get("content-length", 0))
        audio = self.rfile.read(n) if n > 0 else b""
        txt = ""
        if audio:
            try:
                import tempfile as _tf
                f = _tf.NamedTemporaryFile(suffix=".bin", delete=False); f.write(audio); f.close()
                p = subprocess.run(["ffmpeg","-i",f.name,"-ar","16000","-ac","1","-f","s16le","-"], capture_output=True, timeout=30)
                try: os.unlink(f.name)
                except Exception: pass
                arr = np.frombuffer(p.stdout, dtype=np.int16).astype(np.float32) / 32768.0
                if len(arr) > 1600:
                    segs, _i = get_whisper().transcribe(arr, language="tr", initial_prompt=MIC_HINT, beam_size=5)
                    txt = " ".join(s.text for s in segs).strip()
            except Exception:
                txt = ""
        self.send_response(200); self._cors(self.headers.get("Origin","")); self.send_header("content-type","application/json"); self.end_headers()
        self.wfile.write(json.dumps({"text": txt}, ensure_ascii=False).encode())
    def do_POST(self):
        # katman 3: Host + Origin kontrolü (DNS rebinding / kötü site)
        if self.headers.get("Host","") not in ALLOW_HOSTS: return self._deny(403,"bad host")
        if not self._ok_origin(): return self._deny(403,"bad origin")
        # katman 2: token
        auth = self.headers.get("Authorization","")
        if auth != f"Bearer {TOKEN}": return self._deny(401,"🔒 Yetki yok — token eşleşmedi.")
        if self.path == "/transcribe": return self._transcribe()   # mikrofon ses → Whisper
        n = int(self.headers.get("content-length",0))
        try: body = json.loads(self.rfile.read(n) or b"{}")
        except: body = {}
        if self.path == "/speak":
            return self._speak((body.get("text") or "").strip())
        prompt = (body.get("prompt") or "").strip()
        if not prompt: return self._deny(400,"Boş komut.")
        low = prompt.lower()
        mode = (body.get("mode") or "sohbet").lower()
        # SSE akışı başlat (canlı, kelime kelime)
        self.send_response(200); self._cors(self.headers.get("Origin",""))
        self.send_header("content-type","text/event-stream; charset=utf-8"); self.send_header("cache-control","no-cache"); self.end_headers()
        # 🛡️ GÜVENLİ MOD: sadece okuma/sohbet — eylem/görev/not YOK, hiçbir değişiklik yapmaz
        if mode in ("guvenli", "güvenli", "safe"):
            m = body.get("model") or pick_model(prompt)
            rz = needs_reasoning(prompt)
            if rz and m == "haiku": m = "sonnet"   # thinking için en az sonnet
            if API_KEY and not needs_claude(prompt):
                full = self.stream_api(with_memory(prompt), m, reason=rz)
            else:
                full, _c, _e = self.stream_claude(with_memory(prompt), m)
            remember_turn(prompt, full)
            return self._sse({"type":"done","model":"🛡️ güvenli·"+m,"cost":0})
        # 🛠️ GÖREV MODU: her mesajı görev olarak işle (onay komutları hariç)
        if mode in ("gorev", "görev", "task") and not low.strip().startswith(("onaylıyorum","onayliyorum","onayla","tamam onay")):
            if not low.startswith(("görev","gorev")):
                prompt = "görev: " + prompt; low = prompt.lower()
        if low.startswith(MEM_TRIGGERS):
            # 1) Kalıcı hafızaya not al (anında)
            try:
                with open(MEM_FILE, "a") as f: f.write(f"- ({time.strftime('%Y-%m-%d')}) {prompt}\n")
                txt = "Not aldım, artık aklımda."
            except Exception as e:
                txt = f"Not alamadım: {e}"
            self._sse({"type":"full","text":txt,"model":"hafıza"}); remember_turn(prompt, txt)
            return self._sse({"type":"done","model":"hafıza","cost":0})
        _is_task = low.startswith(("görev:","görev ","gorev:","gorev "))
        if not _is_task:
            # HIZLI YEREL KOMUTLAR — otomatik görev tetiğinden ÖNCE (proje adı içerse bile görev değil)
            if needs_goz(prompt):   # 👁️ kamera/görü (Faz 4d)
                self._sse({"type":"step","text":"👁️ kameraya bakıyorum…"})
                try: out = vezir_goz.gor(prompt)
                except Exception as e: out = f"(göz hata: {e})"
                self._sse({"type":"full","text":out,"model":"göz"}); remember_turn(prompt, out)
                return self._sse({"type":"done","model":"👁️ göz","cost":0})
            _crm = crm_cevap(low, prompt)   # 📓 yaşam/CRM + finans (Faz 4a/4c)
            if _crm is not None:
                def _tazele():
                    try: vezir_rag and vezir_rag.index()
                    except Exception: pass
                    try: vezir_graf and vezir_graf.insa()
                    except Exception: pass
                threading.Thread(target=_tazele, daemon=True).start()   # CRM değişti → RAG + graf tazele
                self._sse({"type":"full","text":_crm,"model":"yaşam"}); remember_turn(prompt, _crm)
                return self._sse({"type":"done","model":"📓 yaşam","cost":0})
            if any(k in low for k in PROAKTIF_SOR):   # 🔔 proaktif (Faz 3)
                items = tum_proaktif()[:3]
                txt = ("İşte dikkatini çekenler:\n" + fmt_proaktif(items)) if items \
                      else "Şu an gündemde kritik bir şey yok — her şey yolunda. 👍"
                self._sse({"type":"full","text":txt,"model":"proaktif"}); remember_turn(prompt, txt)
                return self._sse({"type":"done","model":"🔔 proaktif","cost":0})
            if needs_ikiz(prompt):   # 🧬 dijital ikiz (Faz 5 Sv1 karar + Sv2 taslak) — mail/takvim görevinden ÖNCE
                m = pick_model(prompt)
                if m == "haiku": m = "sonnet"
                if API_KEY and not needs_claude(prompt):
                    full = self.stream_api(with_memory(prompt), m, reason=True, sys=IKIZ_SYS)
                    if not (full or "").strip():
                        full, _c, _e = self.stream_claude(with_memory(prompt), m)
                else:
                    full, _c, _e = self.stream_claude(with_memory(prompt), m, sys=IKIZ_SYS)
                self._maybe_greet(); remember_turn(prompt, full)
                return self._sse({"type":"done","model":"🧬·ikiz·"+m,"cost":0})
            if vezir_ordu and (low.startswith(("ordu ekle", "orduya ekle", "karınca ekle")) or low.strip() in ("ordu", "ordu listesi", "karınca ordusu", "ordu durum")):
                if low.startswith(("ordu ekle", "orduya ekle", "karınca ekle")):
                    body = prompt
                    for tk in ("orduya ekle", "karınca ekle", "ordu ekle"):
                        i = low.find(tk)
                        if i >= 0: body = prompt[i+len(tk):].lstrip(" :,-"); break
                    txt = vezir_ordu.ekle(body)
                else:
                    txt = vezir_ordu.liste()
                self._sse({"type":"full","text":txt,"model":"ordu"}); remember_turn(prompt, txt)
                return self._sse({"type":"done","model":"🐜 ordu","cost":0})
            if vezir_finans_api and any(k in low for k in ("servis durum", "sistem durum", "sunucu durum", "projelerim açık", "supabase durum", "sistemlerim", "servislerim", "altyapı durum")):
                txt = vezir_finans_api.servis_durum()
                self._sse({"type":"full","text":txt,"model":"servis"}); remember_turn(prompt, txt)
                return self._sse({"type":"done","model":"🗄️ servis durum","cost":0})
            if low.startswith(("görsel kontrol", "gorsel kontrol", "ekranı kontrol", "ekran kontrol", "görsel doğrula", "gorsel dogrula")):
                proj = find_project(prompt)
                if not proj:
                    self._sse({"type":"full","text":"Hangi proje? 'görsel kontrol: proje-adı' de.","model":"görsel"})
                    return self._sse({"type":"done","model":"görsel","cost":0})
                self._sse({"type":"step","text":"👁️ ekranı görsel kontrol ediyorum (dev açılıyor, ~15sn)…"})
                out = gorsel_dogrula(proj, ["/"])
                self._sse({"type":"full","text":out,"model":"görsel"}); remember_turn(prompt, out)
                return self._sse({"type":"done","model":"👁️ görsel kontrol","cost":0})
            if needs_enerji(prompt):   # ⚡ enerji haritası (anında)
                txt = enerji_haritasi(); self._sse({"type":"full","text":txt,"model":"enerji"}); remember_turn(prompt, txt)
                return self._sse({"type":"done","model":"⚡ enerji","cost":0})
            if needs_ayna(prompt):   # 🪞 dürüst ayna (yağcılık yok)
                m = "sonnet"
                if API_KEY and not needs_claude(prompt):
                    full = self.stream_api(with_memory(prompt), m, reason=True, sys=AYNA_SYS)
                    if not (full or "").strip(): full, _c, _e = self.stream_claude(with_memory(prompt), m, sys=AYNA_SYS)
                else:
                    full, _c, _e = self.stream_claude(with_memory(prompt), m, sys=AYNA_SYS)
                remember_turn(prompt, full)
                return self._sse({"type":"done","model":"🪞 dürüst ayna","cost":0})
            if needs_denetle(prompt):   # 🔎 site denetçisi (AuditLeads) — görev modundan ÖNCE (proje adı içerse bile)
                self._sse({"type":"step","text":"🔎 siteyi denetliyorum (AuditLeads)…"})
                full, cost, err = self.stream_claude(prompt, "sonnet", tools="WebFetch,Read", sys=DENETLE_SYS, add_dir=VEZIR_DIR, cwd=VEZIR_DIR)
                remember_turn(prompt, (full or "")[:300])
                return self._sse({"type":"done","model":"🔎 site denetçisi","cost":cost})
        if not _is_task and find_project(prompt) and any(w in low for w in
            ("ekle","düzelt","uygula","oluştur","değiştir","geliştir","güncelle","entegre","migration","commit","push et","deploy","fix","çalıştır","bağla","taşı","refactor")):
            _is_task = True   # "görev:" demesen de: proje adı + iş fiili → otomatik görev modu
        if not _is_task and any(k in low for k in ("takvim","toplantı","mail","e-posta","eposta","randevu","davet","etkinlik")) and any(w in low for w in ("ekle","oluştur","gönder","hazırla","ayarla","taslak","kur","planla","at ","yaz")):
            _is_task = True   # takvim/mail YAZMA → görev modu (sesli onaylı, MCP)
        if not _is_task and any(k in low for k in ("ekran","bilgisayarım","masaüstü","fareyle","fare ile")) and any(w in low for w in ("tıkla","git","bul","kontrol","seç","doldur","gezin","oynat","izle")):
            _is_task = True   # ekran/bilgisayar GÖRSEL kontrolü → görev modu (sesli onaylı)
        if not _is_task and any(k in low for k in ("iskelet","scaffold","sıfırdan","yeni proje","proje başlat","proje kur")) and any(w in low for w in ("kur","başlat","oluştur","yap")):
            _is_task = True   # Scaffold Ajanı: yeni ürün iskeleti → görev modu (plan→onay→kur)
        if _is_task:
            # GÖREV v2 — ÖNCE plan (read-only, hiçbir şey yapmaz), sonra sesli onayla uygula
            proj = find_project(prompt) or DESKTOP
            _scaffold = (proj == DESKTOP) and any(k in low for k in ("iskelet","scaffold","sıfırdan","yeni proje","proje başlat","proje kur"))
            pname = "yeni ürün" if _scaffold else os.path.basename(proj)
            self._sse({"type":"delta","text":f"📋 Plan hazırlıyorum · {pname}...\n\n"})
            full, cost, err = self.stream_claude(prompt, "sonnet", tools=READ_TOOLS,
                sys=(SCAFFOLD_PLAN_SYS if _scaffold else PLAN_SYS), add_dir=proj, cwd=proj)
            _pending_set({"prompt": prompt, "proj": proj, "scaffold": _scaffold})
            remember_turn(prompt, (full or "")[:300])
            return self._sse({"type":"done","model":("🏗️ iskelet planı" if _scaffold else "plan")+" · ONAY bekliyor","cost":cost})
        if low.strip() in ("onaylıyorum","onayliyorum","onaylliyorum","onayla","tamam onaylıyorum","yap onaylıyorum") or low.strip().startswith(("onaylıyorum","onayliyorum")):
            # Sesli/yazılı ONAY → bekleyen görevi UYGULA (Bash güvenli whitelist + git yedek)
            pend = _pending_get()
            if not pend.get("prompt"):
                self._sse({"type":"full","text":"Şu an onay bekleyen bir görev yok. Planı tekrar isteyip 'onaylıyorum' de.","model":"onay"})
                return self._sse({"type":"done","model":"onay","cost":0})
            p = pend["prompt"]; proj = pend["proj"]; _sf = pend.get("scaffold"); pname = ("yeni ürün" if _sf else os.path.basename(proj)); _pending_clear()
            backed = git_backup(proj) if (proj != DESKTOP and not _sf) else False
            self._sse({"type":"delta","text":(f"✅ Onaylandı — iskeleti kuruyorum · {pname}\n\n" if _sf else f"✅ Onaylandı — uyguluyorum · {pname}" + (" (git yedek ✓)\n\n" if backed else "\n\n"))})
            full, cost, err = self.stream_claude(p, "sonnet", tools=APPLY_TOOLS,
                sys=(SCAFFOLD_SYS if _sf else APPLY_SYS), add_dir=proj, perm="acceptEdits", cwd=proj)
            remember_turn("onay+uygula: "+p, (full or "")[:300])
            return self._sse({"type":"done","model":("🏗️ iskelet kuruldu" if _sf else "uygulandı · "+pname),"cost":cost})
        if low.startswith(("öğren","ogren","beni tanı","beni tani","kendini güncelle","profil güncelle","hayatımı tara","verilerimi tara")):
            # ÖĞRENME: Ali'nin verisini tarayıp profilini güncelle (seni tanısın)
            self._sse({"type":"delta","text":"🧠 Öğreniyorum — verilerini tarıyorum, biraz sürebilir...\n\n"})
            full, cost, err = self.stream_claude(
                "Ali'yi derinlemesine tanı: Desktop + Documents + Downloads'taki projeleri, belgeleri, notları, "
                "CV/sözleşme/fatura gibi dosyaları, hafiza/notlar.md'yi, geçmiş konuşmayı ve erişebilirsen "
                "takvim/mailini tara; hafiza/profil.md'yi daha zengin ve doğru şekilde güncelle.",
                "sonnet", tools=LEARN_TOOLS, sys=LEARN_SYS, add_dir=LEARN_DIRS, perm="acceptEdits", cwd=VEZIR_DIR)
            remember_turn(prompt, (full or "")[:300])
            return self._sse({"type":"done","model":"öğrenme","cost":cost})
        if low in ("brifing","sabah","günüm","gunum","bugün ne var","bugun ne var") or low.startswith(("brifing","sabah brif","bugünün plan","bugunun plan")):
            sabah = os.path.join(MEM_DIR, "sabah.md")
            txt = open(sabah).read().strip() if os.path.exists(sabah) else "Henüz sabah brifingi yok — 04:00'ten sonra otomatik oluşur, ya da 'öğren' de."
            self._sse({"type":"full","text":txt,"model":"brifing"}); remember_turn(prompt, txt[:200])
            return self._sse({"type":"done","model":"brifing","cost":0})
        act = vezir_eylem.handle(prompt)   # tek çağrı (handle yan etkili)
        if act:
            # 2) Yerel EYLEM (aç/çal/ara) — anında
            self._sse({"type":"full","text":act,"model":"eylem"}); remember_turn(prompt, act)
            return self._sse({"type":"done","model":"eylem","cost":0})
        # 2.45) BANKA (Para Beyni): Gmail'deki banka/kart bildirimlerini oku → nakit akışı (şifre YOK)
        if needs_banka(prompt):
            self._sse({"type":"step","text":"🏦 banka bildirimlerini tarıyorum (Gmail)…"})
            full, cost, err = self.stream_claude(prompt, "sonnet", tools=READ_TOOLS, sys=BANKA_SYS, add_dir=VEZIR_DIR, cwd=VEZIR_DIR)
            remember_turn(prompt, (full or "")[:300])
            return self._sse({"type":"done","model":"🏦 banka","cost":cost})
        # 2.46) PAZAR RADARI (özgün 3): web'de niş fırsat/rakip tara
        if needs_radar(prompt):
            self._sse({"type":"step","text":"🌍 pazarı ve rakipleri tarıyorum (web)…"})
            full, cost, err = self.stream_claude(prompt, "sonnet", tools="WebSearch,WebFetch,Read", sys=RADAR_SYS, add_dir=VEZIR_DIR, cwd=VEZIR_DIR)
            remember_turn(prompt, (full or "")[:300])
            return self._sse({"type":"done","model":"🌍 pazar radarı","cost":cost})
        # 2.464) KARINCA ORDUSU (Ürün Fabrikası 3): kuyruktaki görevleri paralel KEŞİF/plan (read-only)
        if vezir_ordu and any(k in low for k in ("ordu planla", "orduyu planla", "karıncaları çalıştır", "ordu çalıştır")):
            self._sse({"type":"step","text":"🐜 karıncaları paralel keşfe çıkarıyorum…"})
            try:
                out = vezir_ordu.planla(on_step=lambda t: self._sse({"type":"step","text":t}))
            except Exception as e:
                out = f"(ordu hata: {e})"
            self._sse({"type":"full","text":out,"model":"ordu"}); remember_turn(prompt, out)
            return self._sse({"type":"done","model":"🐜 ordu planı","cost":0})
        # 2.465) FİKİR MOTORU (Ürün Fabrikası): trend tara → ürün fikri + skor
        if needs_fikir(prompt):
            self._sse({"type":"step","text":"💡 trendleri tarıyorum, fikir üretiyorum…"})
            full, cost, err = self.stream_claude(prompt, "sonnet", tools="WebSearch,WebFetch,Read", sys=FIKIR_SYS, add_dir=VEZIR_DIR, cwd=VEZIR_DIR)
            remember_turn(prompt, (full or "")[:300])
            return self._sse({"type":"done","model":"💡 fikir motoru","cost":cost})
        # 2.47) İKİNCİ BEYİN (özgün 6): link/fikir yakala → özetle + hafızaya ekle
        if needs_yakala(prompt):
            self._sse({"type":"step","text":"🔗 yakalıyorum — özetleyip hafızana ekliyorum…"})
            yp = (f"Şu içeriği/linki işle: {prompt}\n\n"
                  f"Varsa URL'yi WebFetch ile OKU. 3-5 maddelik öz çıkar. Sonra hafiza/ikinci_beyin.md dosyasının SONUNA "
                  f"'## {time.strftime('%Y-%m-%d')} — <başlık>' + özet + (varsa) kaynak linki olarak EKLE (eskiyi silme). "
                  f"Kısa bir onay cümlesiyle bitir.")
            full, cost, err = self.stream_claude(yp, "sonnet", tools="WebFetch,Read,Write,Edit", add_dir=VEZIR_DIR, perm="acceptEdits", cwd=VEZIR_DIR)
            if vezir_rag:
                try: threading.Thread(target=vezir_rag.index, daemon=True).start()
                except Exception: pass
            remember_turn(prompt, (full or "")[:200])
            return self._sse({"type":"done","model":"🔗 ikinci beyin","cost":cost})
        # 2.5) ÇOKLU-AJAN (Faz 2): çok-açılı derin analiz → uzman ajanlar paralel inceler, read-only
        if vezir_ajanlar and needs_agents(prompt):
            pdir = find_project(prompt)
            self._sse({"type":"step","text":"🧩 uzman ajanlarımı topluyorum…"})
            try:
                out = vezir_ajanlar.calistir(prompt, proj_dir=pdir,
                        on_step=lambda t: self._sse({"type":"step","text":t}))
            except Exception as e:
                out = f"(çoklu-ajan hata: {e})"
            self._sse({"type":"full","text":out,"model":"çoklu-ajan"}); remember_turn(prompt, out)
            return self._sse({"type":"done","model":"🧩 çoklu-ajan","cost":0})
        # 3) Claude — hafıza bağlamıyla, token token akar
        model = body.get("model") or pick_model(prompt)
        rz = needs_reasoning(prompt)
        if rz and model == "haiku": model = "sonnet"   # thinking için en az sonnet
        if API_KEY and not needs_claude(prompt):
            # HIZLI yol: API; başarısız/boşsa claude beynine düş (sağlamlık — hiç boş kalma)
            full = self.stream_api(with_memory(prompt), model, reason=rz)
            if not (full or "").strip():
                full, _c, _e = self.stream_claude(with_memory(prompt), model)
            self._maybe_greet()   # Faz 3: ilk sohbette bekleyen yüksek-öncelikli bulguyu ekle
            remember_turn(prompt, full)
            return self._sse({"type":"done","model":("🤔·" if rz else "api·")+model,"cost":0})
        full, cost, err = self.stream_claude(with_memory(prompt), model)
        self._maybe_greet()   # Faz 3: ilk sohbette bekleyen yüksek-öncelikli bulguyu ekle
        remember_turn(prompt, full)
        self._sse({"type":"done","model":model,"cost":cost})
    def log_message(self,*a): pass

if __name__ == "__main__":
    print(f"🛡️  Vezir Router → http://{HOST}:{PORT}  (yalnız localhost)")
    print(f"🔑 TOKEN: {TOKEN}")
    print(f"   Bu token'ı Vezir arayüzü ⚙️ ayarlarına bir kez yapıştır.")
    threading.Thread(target=_nabiz, daemon=True).start()   # event-driven arka plan nabzı
    ThreadingHTTPServer((HOST, PORT), H).serve_forever()
