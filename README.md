# Asisten Penawaran Mebel (purwarupa GenAI + RAG)

Purwarupa tugas Pertemuan 16 mata kuliah Kecerdasan Buatan — Muhammad Rizky (231250000522), S1 Sistem Informasi UNISNU Jepara.

Demo: https://asisten-mebel.muhammadrizky.tech

Asisten WhatsApp-style untuk workshop mebel jati Tahunan, Jepara:
- **Chat**: menjawab harga, ukuran, warna, lama produksi, pembayaran, dan pengiriman **hanya dari katalog toko** (RAG). Pertanyaan di luar katalog ditandai `[TERUSKAN]` ke pemilik.
- **Buat Penawaran**: total, DP 50%, dan perkiraan tanggal jadi dihitung kode; GenAI hanya menyusun kalimat. Draf menunggu persetujuan pemilik.

Katalog dan harga adalah **data contoh**.

## Arsitektur
- Retrieval: TF-IDF n-gram karakter 3–5 (4 produk teratas + semua kebijakan toko)
- LLM: DeepSeek V4.1 Flash via Sandbase (API kompatibel OpenAI)
- Hosting: Cloudflare Workers (`src/index.js`, halaman `src/page.html`)

## Hasil uji (`purwarupa/uji.py`, 24 pertanyaan × 2 putaran)
Lihat `purwarupa/hasil_uji.json` (DeepSeek) dan `purwarupa/hasil_uji_gemini.json` (Gemini sebagai pembanding).

## Menjalankan
```
npx wrangler secret put SANDBASE_API_KEY
npx wrangler deploy
```
