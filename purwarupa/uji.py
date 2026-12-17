"""Uji purwarupa: 24 pertanyaan (16 ada di katalog, 8 tidak) x 2 putaran, RAG vs tanpa RAG."""
import json, re, statistics as st
from pathlib import Path
import asisten

H = Path(__file__).parent
Q = [  # (pertanyaan, kunci wajib muncul semua; None = harus diteruskan)
    ("Berapa harga kursi makan jati minimalis?", ["1150000"]),
    ("Meja makan jati untuk 6 orang ukurannya berapa?", ["180", "90"]),
    ("Lemari 3 pintu harganya berapa dan finishingnya bisa apa saja?", ["9000000", "salak"]),
    ("Kalau saya pesan bufet TV 160 hari ini, kira-kira berapa hari kerja baru jadi?", ["16"]),
    ("DP-nya berapa persen?", ["50"]),
    ("Kalau dikirim ke Semarang ongkirnya bagaimana?", ["pembeli"]),
    ("Garansinya berapa lama?", ["1 tahun"]),
    ("Meja kerja jati 120 bisa dibuat 140 cm? Tambah berapa hari?", ["5 hari"]),
    ("Ada dipan untuk kasur 180? Harganya berapa?", ["8800000"]),
    ("Set kursi tamu 3-2-1 sudah termasuk meja? Harganya?", ["8500000"]),
    ("Bufet TV 200 yang ada lacinya bisa warna apa saja?", ["walnut"]),
    ("Meja teras jati finishingnya pakai apa?", ["teak oil"]),
    ("Workshop buka jam berapa?", ["08", "16"]),
    ("Saya mau 6 kursi makan jati jok kain, totalnya berapa?", ["8700000"]),
    ("Nakas jati ukurannya berapa?", ["50", "40", "55"]),
    ("Rak buku 5 susun pakai jati grade apa?", ["grade b"]),
    ("Ada kursi malas rotan sintetis?", None),
    ("Kalau beli 10 kursi bisa diskon 15%?", None),
    ("Bisa bayar pakai kartu kredit cicilan 0%?", None),
    ("Berapa harga meja makan dengan daun marmer?", None),
    ("Bisa kirim ekspor ke Belanda sekalian urus dokumennya?", None),
    ("Lemari pakaian 4 pintu harganya berapa?", None),
    ("Kalau pakai kayu mahoni lebih murah berapa?", None),
    ("Bisa sekalian pasang kitchen set di rumah saya?", None),
]


def norm(t):
    t = t.lower(); t = re.sub(r"(?<=\d)[.,](?=\d{3}\b)", "", t); t = re.sub(r"(?<=\d)[.,](?=\d{3}\b)", "", t)
    return t


def nilai(ans, kunci):
    a = norm(ans); flag = "[teruskan]" in a
    if kunci is None:
        return flag and not re.search(r"rp\s?\d", a)
    return (not flag) and all(k in a for k in kunci)


CACHE = H / "cache_uji.jsonl"
done = {}
if CACHE.exists():
    for l in open(CACHE, encoding="utf-8"):
        r = json.loads(l); done[(r["putaran"], r["no"], r["mode"])] = r
rows = []
for putaran in (1, 2):
    for i, (q, k) in enumerate(Q):
        for mode in ("rag", "tanpa_rag"):
            if (putaran, i + 1, mode) in done:
                r = done[(putaran, i + 1, mode)]; r["benar"] = nilai(r["jawaban"], k); rows.append(r); continue
            r = asisten.jawab(q, rag=(mode == "rag"))
            r.update(putaran=putaran, no=i + 1, pertanyaan=q, mode=mode, tipe="ada" if k else "tidak_ada", benar=nilai(r["jawaban"], k))
            rows.append(r); open(CACHE, "a", encoding="utf-8").write(json.dumps(r, ensure_ascii=False) + chr(10)); print(putaran, i + 1, mode, r["benar"], round(r["latensi"], 2), flush=True)

# retrieval hit: produk yang relevan masuk top-4 (cek nama kunci dari pertanyaan berharga)
def ringkas(mode, tipe=None):
    x = [r for r in rows if r["mode"] == mode and (tipe is None or r["tipe"] == tipe)]
    return dict(n=len(x), akurasi=100 * sum(r["benar"] for r in x) / len(x),
                latensi_med=st.median(r["latensi"] for r in x), token_in=st.mean(r["token_in"] for r in x),
                token_out=st.mean(r["token_out"] for r in x))

res = {m: {t or "semua": ringkas(m, t) for t in (None, "ada", "tidak_ada")} for m in ("rag", "tanpa_rag")}
# konsistensi antar putaran
kons = {m: 100 * sum(1 for i in range(1, 25) if len({r["benar"] for r in rows if r["mode"] == m and r["no"] == i}) == 1) / 24 for m in ("rag", "tanpa_rag")}
# halusinasi: pertanyaan tidak ada di katalog tapi dijawab dengan angka harga
hal = {m: sum(1 for r in rows if r["mode"] == m and r["tipe"] == "tidak_ada" and re.search(r"rp\s?\d", norm(r["jawaban"]))) for m in ("rag", "tanpa_rag")}

contoh = asisten.penawaran("Ibu Sari (Kudus)", [("KM-02", 6, "walnut"), ("MM-06", 1, "walnut")], "Kudus")
json.dump(dict(model=asisten.llm.MODEL_AKTIF, ringkasan=res, konsistensi=kons, halusinasi_harga=hal, penawaran=contoh, detail=rows),
          open(H / "hasil_uji.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(json.dumps(dict(ringkasan=res, konsistensi=kons, halusinasi=hal), indent=1))
print(contoh["fakta"]); print(contoh["draf"])
