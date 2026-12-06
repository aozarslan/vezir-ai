#!/usr/bin/env python3
"""Vezir Dış Servis Takibi — Supabase (+ ileride Railway/Vercel) durum & fatura.
GÜVENLİK: SADECE OKUMA (GET). İşlem/silme/ödeme/deploy YOK. Token'lar .vezir_*_token (600 izin).
Amaç: "sistemlerim açık mı, faturam ne durumda" — Ali'nin para beyni + proaktif uyarı.
CLI: python3 vezir_finans_api.py durum
"""
import os, requests

VEZIR = os.path.dirname(os.path.abspath(__file__))
def _tok(f):
    try: return open(os.path.join(VEZIR, f)).read().strip()
    except Exception: return ""

def supabase_durum():
    t = _tok(".vezir_supabase_token")
    if not t: return None
    try:
        r = requests.get("https://api.supabase.com/v1/projects", headers={"Authorization": "Bearer " + t}, timeout=20)
        if r.status_code != 200: return f"🗄️ Supabase okunamadı ({r.status_code})"
        ps = r.json()
        aktif = [p for p in ps if p.get("status") == "ACTIVE_HEALTHY"]
        pasif = [p for p in ps if p.get("status") != "ACTIVE_HEALTHY"]
        L = [f"🗄️ Supabase: {len(aktif)} aktif · {len(pasif)} duraklatılmış ({len(ps)} toplam)"]
        if aktif: L.append("  ✅ Aktif: " + ", ".join(p.get("name", "?") for p in aktif))
        if pasif: L.append("  ⏸️ Duraklatılmış (site down olabilir): " + ", ".join(p.get("name", "?") for p in pasif[:10]))
        return "\n".join(L)
    except Exception as e:
        return f"🗄️ Supabase hata: {e}"

def duraklatilmis_projeler():
    """Proaktif: ACTIVE olmayan Supabase projeleri (site down riski)."""
    t = _tok(".vezir_supabase_token")
    if not t: return []
    try:
        r = requests.get("https://api.supabase.com/v1/projects", headers={"Authorization": "Bearer " + t}, timeout=20)
        if r.status_code != 200: return []
        pasif = [p.get("name", "?") for p in r.json() if p.get("status") != "ACTIVE_HEALTHY"]
        if pasif:
            return [{"tip": "risk", "onem": "orta", "proje": "",
                     "metin": f"{len(pasif)} Supabase projesi duraklatılmış (site down olabilir): " + ", ".join(pasif[:6])}]
        return []
    except Exception:
        return []

def railway_durum():
    t = _tok(".vezir_railway_token")
    if not t or ("wksp" not in t and "team" not in t): return None   # workspace/team token gerekli
    try:
        r = requests.post("https://backboard.railway.app/graphql/v2",
            headers={"Authorization": "Bearer " + t, "content-type": "application/json"},
            json={"query": "{ projects { edges { node { name } } } }"}, timeout=20)
        d = r.json()
        if d.get("data") and d["data"].get("projects"):
            ps = [e["node"]["name"] for e in d["data"]["projects"]["edges"]]
            return f"🚂 Railway: {len(ps)} proje → " + ", ".join(ps)
        return "🚂 Railway okunamadı"
    except Exception as e:
        return f"🚂 Railway hata: {e}"

def vercel_durum():
    t = _tok(".vezir_vercel_token")
    if not t: return None
    try:
        r = requests.get("https://api.vercel.com/v9/projects?limit=40", headers={"Authorization": "Bearer " + t}, timeout=20)
        if r.status_code != 200: return f"▲ Vercel okunamadı ({r.status_code})"
        ps = r.json().get("projects", [])
        return f"▲ Vercel: {len(ps)} proje → " + ", ".join(p.get("name", "?") for p in ps[:12]) + (" …" if len(ps) > 12 else "")
    except Exception as e:
        return f"▲ Vercel hata: {e}"

def servis_durum():
    parts = [x for x in [supabase_durum(), railway_durum(), vercel_durum()] if x]
    rw = _tok(".vezir_railway_token"); vc = _tok(".vezir_vercel_token")
    notlar = []
    if not rw or ("wksp" not in rw and "team" not in rw): notlar.append("Railway: workspace token bekliyor")
    if not vc: notlar.append("Vercel: token bekliyor")
    if notlar: parts.append("⏳ " + " · ".join(notlar))
    return "\n".join(parts) if parts else "Bağlı servis yok."

if __name__ == "__main__":
    print(servis_durum())
