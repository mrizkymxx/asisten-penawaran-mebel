// Asisten Penawaran Mebel — Cloudflare Worker (purwarupa tugas P16 Kecerdasan Buatan, Muhammad Rizky 231250000522)
// RAG: TF-IDF n-gram karakter (3-5, setara scikit-learn char_wb) + DeepSeek V4.1 Flash via Sandbase (API kompatibel OpenAI).
// Jawaban dikirim sebagai stream (Server-Sent Events) agar teks muncul bertahap.
import K from "./katalog.json";
import PAGE from "./page.html";

const ANTREAN = 4;
const MODEL = "deepseek/deepseek-v4.1-flash:free";
const rp = (x) => "Rp" + Math.round(x).toLocaleString("de-DE");
const docProduk = (p) =>
  `[${p.kode}] ${p.nama} | kategori ${p.kategori} | ukuran ${p.ukuran} | bahan ${p.bahan} | finishing ${p.finishing} | harga ${rp(p.harga)} per unit | lama produksi ${p.lama_produksi_hari} hari kerja`;
const DOCS = K.produk.map(docProduk);
const POL = K.kebijakan.map((k) => `- ${k.topik}: ${k.isi}`).join("\n");

// ---------- TF-IDF char_wb 3-5 ----------
function grams(text) {
  const out = new Map();
  for (const w of text.toLowerCase().split(/\s+/).filter(Boolean)) {
    const s = ` ${w} `;
    for (let n = 3; n <= 5; n++) {
      if (s.length < n) continue;
      for (let i = 0; i + n <= s.length; i++) { const g = s.slice(i, i + n); out.set(g, (out.get(g) || 0) + 1); }
    }
  }
  return out;
}
const DG = DOCS.map(grams);
const DF = new Map();
DG.forEach((g) => g.forEach((_, k) => DF.set(k, (DF.get(k) || 0) + 1)));
const N = DOCS.length;
const idf = (k) => (DF.has(k) ? Math.log((1 + N) / (1 + DF.get(k))) + 1 : 0);
function vec(g) {
  const v = new Map(); let s = 0;
  g.forEach((c, k) => { const x = c * idf(k); if (x) { v.set(k, x); s += x * x; } });
  s = Math.sqrt(s) || 1; v.forEach((x, k) => v.set(k, x / s)); return v;
}
const DV = DG.map(vec);
function retrieve(q, k = 4) {
  const qv = vec(grams(q));
  const sc = DV.map((dv, i) => { let s = 0; qv.forEach((x, g) => { if (dv.has(g)) s += x * dv.get(g); }); return [s, i]; });
  return sc.sort((a, b) => b[0] - a[0]).slice(0, k).map(([, i]) => i);
}

const SYS = `Anda adalah asisten WhatsApp sebuah workshop mebel jati di Tahunan, Jepara.
Jawab dalam bahasa Indonesia yang sopan, singkat (maks 4 kalimat). Boleh memakai daftar bila membandingkan beberapa produk.
Gunakan HANYA informasi pada KONTEKS. Tulis harga lengkap seperti Rp1.150.000.
Jika informasi yang ditanyakan tidak ada di KONTEKS (produk tidak ada, diskon, cicilan, ekspor, jasa lain, bahan lain),
jangan menebak: katakan akan diteruskan ke pemilik dan akhiri jawaban dengan tag [TERUSKAN].`;

const enc = new TextEncoder();
const sse = (o) => enc.encode(`data: ${JSON.stringify(o)}\n\n`);

// Panggil LLM dengan stream, teruskan potongan teks sebagai SSE sederhana {t:"..."}; meta dikirim di awal.
function streamLLM(env, messages, meta) {
  const { readable, writable } = new TransformStream();
  const w = writable.getWriter();
  (async () => {
    const t0 = Date.now();
    try {
      await w.write(sse({ meta }));
      const r = await fetch(env.SANDBASE_BASE_URL + "/chat/completions", {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: "Bearer " + env.SANDBASE_API_KEY },
        body: JSON.stringify({ model: MODEL, temperature: 0.2, stream: true, messages }),
      });
      if (!r.ok || !r.body) throw new Error("LLM " + r.status);
      const reader = r.body.getReader(); const dec = new TextDecoder(); let buf = "", first = true, thought = false;
      for (;;) {
        const { value, done } = await reader.read(); if (done) break;
        buf += dec.decode(value, { stream: true });
        let i;
        while ((i = buf.indexOf("\n")) >= 0) {
          const line = buf.slice(0, i).trim(); buf = buf.slice(i + 1);
          if (!line.startsWith("data:")) continue;
          const data = line.slice(5).trim(); if (data === "[DONE]") continue;
          try {
            const d = JSON.parse(data).choices?.[0]?.delta || {};
            if (d.content) {
              if (first) { first = false; await w.write(sse({ ttft: (Date.now() - t0) / 1000 })); }
              await w.write(sse({ t: d.content }));
            } else if (d.reasoning_content && first && !thought) {
              thought = true; await w.write(sse({ thinking: true }));
            }
          } catch {}
        }
      }
      await w.write(sse({ done: true, sec: (Date.now() - t0) / 1000 }));
    } catch (e) {
      await w.write(sse({ error: "Maaf, asisten sedang gangguan. Pesan Anda akan diteruskan ke pemilik. [TERUSKAN]" }));
    } finally {
      await w.close();
    }
  })();
  return new Response(readable, { headers: { "Content-Type": "text/event-stream; charset=utf-8", "Cache-Control": "no-cache" } });
}

function hitung(item) {
  const by = Object.fromEntries(K.produk.map((p) => [p.kode, p]));
  let total = 0, lama = 0; const rows = [];
  for (const [kode, qty, fin] of item) {
    const p = by[kode]; const sub = p.harga * qty; total += sub; lama = Math.max(lama, p.lama_produksi_hari);
    rows.push({ kode, nama: p.nama, qty, finishing: fin, harga: p.harga, subtotal: sub });
  }
  let d = new Date(), n = 0;
  while (n < lama + ANTREAN) { d.setDate(d.getDate() + 1); if (d.getDay() !== 0) n++; }
  const tgl = d.toLocaleDateString("id-ID", { day: "numeric", month: "long", year: "numeric", timeZone: "Asia/Jakarta" });
  const fakta = rows.map((r) => `${r.nama} (${r.kode}), ${r.qty} unit, finishing ${r.finishing}, ${rp(r.harga)}/unit, subtotal ${rp(r.subtotal)}`).join("\n") +
    `\nTOTAL ${rp(total)}\nDP 50% = ${rp(total / 2)}\nPerkiraan selesai: ${tgl} (${lama} hari produksi + ${ANTREAN} hari antrean)`;
  return { rows, total, dp: total / 2, selesai: tgl, lama, antrean: ANTREAN, fakta };
}

const HIT = new Map(); // batas sederhana per IP per isolate
function limited(ip) {
  const now = Date.now(), w = (HIT.get(ip) || []).filter((t) => now - t < 60000);
  w.push(now); HIT.set(ip, w); return w.length > 12;
}
const json = (o, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { "Content-Type": "application/json; charset=utf-8" } });

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    if (req.method === "GET" && url.pathname === "/") return new Response(PAGE, { headers: { "Content-Type": "text/html; charset=utf-8" } });
    if (req.method === "GET" && url.pathname === "/katalog") return json(K);
    if (req.method !== "POST") return new Response("Not found", { status: 404 });
    if (limited(req.headers.get("cf-connecting-ip") || "x")) return json({ error: "Terlalu banyak pesan dalam satu menit. Tunggu sebentar lalu coba lagi." }, 429);
    let body = {}; try { body = await req.json(); } catch {}

    if (url.pathname === "/ask") {
      const q = String(body.q || "").slice(0, 400).trim();
      if (!q) return json({ error: "Pesan kosong." }, 400);
      const hist = (Array.isArray(body.history) ? body.history : []).slice(-6)
        .filter((m) => m && (m.role === "user" || m.role === "assistant"))
        .map((m) => ({ role: m.role, content: String(m.content || "").slice(0, 800) }));
      const lastUser = hist.filter((m) => m.role === "user").slice(-1)[0]?.content || "";
      const idx = retrieve(q + " " + lastUser);
      const ctx = `KONTEKS PRODUK:\n${idx.map((i) => DOCS[i]).join("\n")}\n\nKEBIJAKAN TOKO:\n${POL}`;
      const messages = [{ role: "system", content: SYS + "\n\n" + ctx }, ...hist, { role: "user", content: q }];
      return streamLLM(env, messages, { src: idx.map((i) => ({ kode: K.produk[i].kode, nama: K.produk[i].nama })) });
    }

    if (url.pathname === "/quote") {
      const item = (Array.isArray(body.item) ? body.item : []).slice(0, 8)
        .filter((x) => Array.isArray(x) && K.produk.some((p) => p.kode === x[0]))
        .map(([k, q, f]) => [k, Math.max(1, Math.min(50, parseInt(q) || 1)), String(f || "natural doff").slice(0, 30)]);
      if (!item.length) return json({ error: "Pilih minimal satu produk." }, 400);
      const nama = String(body.nama || "Bapak/Ibu").slice(0, 60), tujuan = String(body.tujuan || "-").slice(0, 60);
      const h = hitung(item);
      const sys = SYS + "\nTugas: susun draf pesan WhatsApp penawaran resmi dari FAKTA untuk dikirim pemilik. Jangan mengubah angka. 8-12 baris, tanpa tag.";
      const messages = [{ role: "system", content: sys }, { role: "user", content: `KEBIJAKAN TOKO:\n${POL}\n\nFAKTA PENAWARAN untuk ${nama}:\n${h.fakta}\nTujuan kirim: ${tujuan}` }];
      return streamLLM(env, messages, { quote: { ...h, nama, tujuan } });
    }
    return new Response("Not found", { status: 404 });
  },
};
