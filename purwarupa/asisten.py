"""Purwarupa Asisten Penawaran Mebel: RAG sederhana (TF-IDF) + Gemini.

Alur: pertanyaan -> cari 4 produk paling relevan + semua kebijakan toko -> LLM menjawab HANYA dari konteks
-> bila informasi tidak ada, LLM menulis [TERUSKAN] agar pemilik yang menjawab.
Harga total penawaran dihitung oleh kode (bukan oleh LLM) agar tidak ada salah hitung.
"""
import json, datetime as dt
from pathlib import Path
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import llm

H = Path(__file__).parent
K = json.load(open(H / "katalog.json", encoding="utf-8"))
ANTREAN = 4


def rp(x):
    return "Rp" + f"{x:,.0f}".replace(",", ".")


def doc_produk(p):
    return (f"[{p['kode']}] {p['nama']} | kategori {p['kategori']} | ukuran {p['ukuran']} | bahan {p['bahan']} | "
            f"finishing {p['finishing']} | harga {rp(p['harga'])} per unit | lama produksi {p['lama_produksi_hari']} hari kerja")


DOCS = [doc_produk(p) for p in K["produk"]]
POL = "\n".join(f"- {k['topik']}: {k['isi']}" for k in K["kebijakan"])
VEC = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5)).fit(DOCS)
MAT = VEC.transform(DOCS)

SYS_RAG = """Anda adalah asisten WhatsApp sebuah workshop mebel jati di Tahunan, Jepara.
Jawab dalam bahasa Indonesia yang sopan, singkat (maks 4 kalimat).
Gunakan HANYA informasi pada KONTEKS. Tulis harga lengkap seperti Rp1.150.000.
Jika informasi yang ditanyakan tidak ada di KONTEKS (produk tidak ada, diskon, cicilan, ekspor, jasa lain, bahan lain),
jangan menebak: katakan akan diteruskan ke pemilik dan akhiri jawaban dengan tag [TERUSKAN]."""

SYS_BASE = """Anda adalah asisten WhatsApp sebuah workshop mebel jati di Tahunan, Jepara.
Jawab dalam bahasa Indonesia yang sopan, singkat (maks 4 kalimat). Tulis harga lengkap seperti Rp1.150.000.
Jika Anda tidak tahu jawabannya, katakan akan diteruskan ke pemilik dan akhiri jawaban dengan tag [TERUSKAN]."""


def retrieve(q, k=4):
    s = cosine_similarity(VEC.transform([q]), MAT)[0]
    idx = s.argsort()[::-1][:k]
    return [K["produk"][i]["kode"] for i in idx], [DOCS[i] for i in idx]


def jawab(q, rag=True):
    if rag:
        kode, ctx = retrieve(q)
        user = f"KONTEKS PRODUK:\n" + "\n".join(ctx) + f"\n\nKEBIJAKAN TOKO:\n{POL}\n\nPERTANYAAN PELANGGAN: {q}"
        txt, lat, tin, tout = llm.chat(SYS_RAG, user)
    else:
        kode = []; txt, lat, tin, tout = llm.chat(SYS_BASE, f"PERTANYAAN PELANGGAN: {q}")
    return dict(jawaban=txt, latensi=lat, token_in=tin, token_out=tout, konteks=kode)


def penawaran(nama, item, tujuan, hari_ini=dt.date(2026, 12, 17)):
    """item: [(kode, qty, finishing)]. Angka dihitung kode; LLM hanya menyusun kalimat penawaran."""
    by = {p["kode"]: p for p in K["produk"]}
    baris, total, lama = [], 0, 0
    for kode, qty, fin in item:
        p = by[kode]; sub = p["harga"] * qty; total += sub; lama = max(lama, p["lama_produksi_hari"])
        baris.append(f"{p['nama']} ({kode}), {qty} unit, finishing {fin}, {rp(p['harga'])}/unit, subtotal {rp(sub)}")
    hari_kerja = lama + ANTREAN; d, n = hari_ini, 0
    while n < hari_kerja:
        d += dt.timedelta(days=1)
        if d.weekday() < 6: n += 1
    fakta = ("\n".join(baris) + f"\nTOTAL {rp(total)}\nDP 50% = {rp(total // 2)}\nPerkiraan selesai: {d:%d-%m-%Y} "
             f"({lama} hari produksi + {ANTREAN} hari antrean)\nTujuan kirim: {tujuan}")
    sys = SYS_RAG + "\nTugas: susun draf pesan penawaran resmi dari FAKTA. Jangan mengubah angka. Boleh 8-12 baris. Jangan pakai tag."
    txt, lat, tin, tout = llm.chat(sys, f"KEBIJAKAN TOKO:\n{POL}\n\nFAKTA PENAWARAN untuk {nama}:\n{fakta}")
    return dict(fakta=fakta, draf=txt, total=total, selesai=str(d), latensi=lat)


if __name__ == "__main__":
    import sys
    print(jawab(" ".join(sys.argv[1:]) or "Berapa harga kursi makan jati?")["jawaban"])
