#!/usr/bin/env python3
"""Vezir RAG — semantik hafıza (Faz 1a).
Tüm veriyi (hafıza, projeler, konuşma) vektör DB'ye indeksler; sorguda ilgili parçaları çeker.
İndeksle:  python3 vezir_rag.py index
Ara:       python3 vezir_rag.py search "sorgu"
Router bunu import edip search() ile bağlam zenginleştirir.
"""
import os, sys, glob, json

VEZIR = os.path.dirname(os.path.abspath(__file__))
HOME  = os.path.expanduser("~")
DB    = os.path.join(VEZIR, ".vezir_rag_db")

def _client():
    import chromadb
    return chromadb.PersistentClient(path=DB)

def _chunks(text, size=800):
    text = (text or "").strip()
    return [text[i:i+size] for i in range(0, len(text), size)] if text else []

def index():
    c = _client()
    try: c.delete_collection("vezir")
    except Exception: pass
    col = c.create_collection("vezir")
    docs, ids, metas = [], [], []
    def add(text, src, key):
        for i, ch in enumerate(_chunks(text)):
            docs.append(ch); ids.append(f"{key}_{i}"); metas.append({"src": src})
    # 1) hafıza (profil, notlar, sabah)
    for f in glob.glob(os.path.join(VEZIR, "hafiza", "*.md")):
        try: add(open(f, errors="ignore").read(), "hafiza/"+os.path.basename(f), "haf_"+os.path.basename(f))
        except Exception: pass
    # 2) projeler: README + ilk birkaç .md (her Desktop projesi)
    desk = os.path.join(HOME, "Desktop")
    try: entries = sorted(os.listdir(desk))
    except Exception: entries = []
    for d in entries:
        pdir = os.path.join(desk, d)
        if not os.path.isdir(pdir) or d.startswith(".") or d == "Vezir": continue
        files, seen = [], set()
        for f in (glob.glob(os.path.join(pdir, "README*"))[:1] + sorted(glob.glob(os.path.join(pdir, "*.md")))[:3]):
            if f not in seen: seen.add(f); files.append(f)
        for f in files:
            try: add(open(f, errors="ignore").read()[:4000], d+"/"+os.path.basename(f), f"prj_{d}_{os.path.basename(f)}")
            except Exception: pass
    # 3) yaşam/CRM katmanı (Faz 4a): kişiler, fırsatlar, takipler, günlük
    try:
        import vezir_crm
        add(vezir_crm.rag_metin(), "yasam/crm", "yasam")
    except Exception:
        pass
    # 4) konuşma geçmişi
    hf = os.path.join(VEZIR, ".vezir_history.json")
    if os.path.exists(hf):
        try:
            for i, h in enumerate(json.load(open(hf))):
                docs.append(f"Ali: {h.get('u','')}\nVezir: {h.get('v','')}"); ids.append(f"konu_{i}"); metas.append({"src": "konuşma"})
        except Exception: pass
    for i in range(0, len(docs), 200):
        col.add(documents=docs[i:i+200], ids=ids[i:i+200], metadatas=metas[i:i+200])
    print(f"✅ {len(docs)} parça indekslendi → {DB}")
    return len(docs)

def search(q, k=5):
    try:
        col = _client().get_collection("vezir")
        r = col.query(query_texts=[q], n_results=k)
        out = []
        for doc, meta in zip(r["documents"][0], r["metadatas"][0]):
            out.append(f"[{meta.get('src','?')}] {doc[:320]}")
        return out
    except Exception:
        return []

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "index":
        index()
    elif len(sys.argv) > 2 and sys.argv[1] == "search":
        for r in search(" ".join(sys.argv[2:])): print("•", r, "\n")
    else:
        print("kullanım: python3 vezir_rag.py index  |  search <sorgu>")
