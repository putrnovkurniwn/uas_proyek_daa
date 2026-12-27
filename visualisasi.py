"""Animasi cara kerja algoritma. Klik Run, lalu halaman terbuka di browser.

File ini TIDAK mengubah kode lain. Ia menjalankan fungsi asli di src/proyek2
sambil "mengintip" setiap langkahnya dengan sys.settrace.
"""
import csv
import json
import linecache
import sys
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from proyek2 import data, knapsack, routing  # noqa: E402


def jalankan_sambil_direkam(fungsi, pengamat):
    """Jalankan fungsi; pengamat(nama, event, frame, arg) dipanggil tiap langkah."""
    def lacak(frame, event, arg):
        if frame.f_code.co_filename not in (routing.__file__, knapsack.__file__):
            return None
        pengamat(frame.f_code.co_name, event, frame, arg)
        return lacak

    sys.settrace(lacak)
    try:
        return fungsi()
    finally:
        sys.settrace(None)


# ---------------------------------------------------------------- RUTE
class PetaTercatat(dict):
    """adj[u] dibaca = simpul u sedang diproses."""
    def __init__(self, adj, log):
        super().__init__(adj)
        self.log = log

    def __getitem__(self, u):
        self.log.append(["p", u])
        return super().__getitem__(u)


def rekam_rute(metode, x, adj, tujuan):
    log, biaya, digabung = [], {0: 0}, set()
    peta = PetaTercatat(adj, log)

    def pengamat(nama, event, frame, arg):
        v_lokal = frame.f_locals
        if (nama == "greedy_dijkstra" and event == "line") or (nama == "relax" and event == "return"):
            v, dist = v_lokal.get("v"), v_lokal.get("dist")
            if v in (dist or {}) and dist[v] != biaya.get(v):
                biaya[v] = dist[v]
                log.append(["r", v_lokal["u"], v, dist[v]])
        elif nama == "solve":
            nodes = v_lokal["nodes"]
            if event == "call":
                log.append(["s", x[nodes[0]], x[nodes[-1]], v_lokal["depth"], len(nodes)])
            elif event == "return":
                log.append(["e"])
            elif "left_set" in v_lokal and id(frame) not in digabung:
                digabung.add(id(frame))
                log.append(["g", x[nodes[0]], x[v_lokal["right"][0]], x[nodes[-1]], v_lokal["depth"]])

    if metode == "greedy":
        fungsi = lambda: routing.greedy_dijkstra(peta, 0, tujuan)
    else:
        leaf = max(4, min(64, len(adj) // 8))  # wilayah kecil agar pembelahan terlihat
        fungsi = lambda: routing.divide_and_conquer(x, peta, 0, tujuan, leaf=leaf)
    total, rute = jalankan_sambil_direkam(fungsi, pengamat)
    assert total == routing.greedy_dijkstra(adj, 0, tujuan)[0]
    return {"log": log, "biaya": total, "rute": rute}


def peta_rute():
    with open(data.DATA_DIR / data.NODES, newline="", encoding="utf-8") as f:
        y = {int(r["node_id"]): float(r["y"]) for r in csv.DictReader(f)}
    x, adj = data.load_graph()
    hasil = {}
    for n in (50, 250, 1000, 5000):
        if n == 5000:
            sx, sadj, tujuan = x, adj, 4999
        else:
            sx, sadj, tujuan = data.subgraph(x, adj, n)
        print(f"Merekam rute {n} simpul...")
        hasil[n] = {
            "tujuan": tujuan,
            "xy": {u: [sx[u], y[u]] for u in sadj},
            "sisi": [[u, v] for u in sadj for v, _ in sadj[u]] if n <= 250 else [],
            "greedy": rekam_rute("greedy", sx, sadj, tujuan),
            "dnc": rekam_rute("dnc", sx, sadj, tujuan),
        }
    return hasil


# ---------------------------------------------------------------- MUATAN
def rekam_dp(items, W):
    baris = []

    def pengamat(nama, event, frame, arg):
        if nama == "dp_compact" and event == "line":
            taken = frame.f_locals.get("taken")
            if taken is not None and len(taken) > len(baris):
                baris.append(frame.f_locals["best"][:])

    hasil = jalankan_sambil_direkam(lambda: knapsack.dp_compact(items, W), pengamat)
    assert hasil.value == knapsack.dp_table(items, W).value
    return {"baris": [[0] * (W + 1)] + baris, "nilai": hasil.value, "pilih": hasil.ids}


def rekam_backtracking(items, W):
    pohon, tumpukan, terbaik = [], [], [0]

    def simpul(**isi):
        pohon.append(isi)
        return len(pohon) - 1

    def pengamat(nama, event, frame, arg):
        if nama != "visit":
            return
        if event == "call":
            i, w, v = (frame.f_locals[k] for k in ("i", "weight", "value"))
            induk = tumpukan[-1] if tumpukan else -1
            ambil = induk >= 0 and w > pohon[induk]["w"]
            baru = i == len(items) and v > terbaik[0]
            if baru:
                terbaik[0] = v
            no = simpul(p=induk, d=i, w=w, v=v, ambil=ambil, terbaik=terbaik[0], baru=baru)
            tumpukan.append(no)
            if i < len(items) and w + items[i].weight > W:
                simpul(p=no, d=i + 1, w=w + items[i].weight, v=v + items[i].value,
                       ambil=True, pangkas="kelebihan berat", terbaik=terbaik[0])
        elif event == "return":
            tumpukan.pop()

    hasil = jalankan_sambil_direkam(lambda: knapsack.backtracking(items, W), pengamat)
    return {"pohon": pohon, "nilai": hasil.value, "pilih": hasil.ids, "urutan": [i.id for i in items]}


def rekam_bnb(items, W):
    pohon, nomor, rantai_hidup = [], {}, []
    urutan = sorted(items, key=lambda it: it.value / it.weight, reverse=True)
    status = {"kini": None, "terbaik": 0}

    def pengamat(nama, event, frame, arg):
        v = frame.f_locals
        if nama == "bound" and event == "return":
            no = status["kini"]
            pohon[no]["batas"] = arg
            if arg <= status["terbaik"]:
                pohon[no]["pangkas"] = f"batas atas {arg} tidak mengalahkan {status['terbaik']}"
        elif nama == "branch_and_bound" and event == "line":
            # baris ini baru dicapai setelah stack.pop() selesai
            if linecache.getline(knapsack.__file__, frame.f_lineno).strip() != "if value > best_value:":
                return
            i, room, val, rantai = v["i"], v["room"], v["value"], v["chain"]
            rantai_hidup.append(rantai)
            induk, ambil = -1, False
            if i:
                ambil = bool(rantai) and rantai[0] == urutan[i - 1].id
                induk = nomor[(i - 1, id(rantai[1] if ambil else rantai))]
            baru = val > status["terbaik"]
            if baru:
                status["terbaik"] = val
            nomor[(i, id(rantai))] = status["kini"] = len(pohon)
            pohon.append(dict(p=induk, d=i, w=W - room, v=val, ambil=ambil,
                              terbaik=status["terbaik"], baru=baru))
            if i < len(urutan) and urutan[i].weight > room:
                pohon.append(dict(p=status["kini"], d=i + 1, w=W - room + urutan[i].weight,
                                  v=val + urutan[i].value, ambil=True,
                                  pangkas="kelebihan berat", terbaik=status["terbaik"]))

    hasil = jalankan_sambil_direkam(lambda: knapsack.branch_and_bound(items, W), pengamat)
    return {"pohon": pohon, "nilai": hasil.value, "pilih": hasil.ids, "urutan": [i.id for i in urutan]}


def data_muatan():
    semua = data.load_items()
    contoh = {"3 barang, 25 kg": ([semua[0], semua[2], semua[4]], 25),
              "8 barang, 60 kg": (semua[:8], 60),
              "12 barang, 100 kg": (semua[:12], 100)}
    hasil = {}
    for nama, (items, W) in contoh.items():
        print(f"Merekam muatan {nama}...")
        hasil[nama] = {"W": W, "barang": [[i.id, i.weight, i.value] for i in items],
                       "dp": rekam_dp(items, W), "bt": rekam_backtracking(items, W),
                       "bnb": rekam_bnb(items, W)}
        for algo in ("bt", "bnb"):
            assert [s["p"] < 0 for s in hasil[nama][algo]["pohon"]].count(True) == 1
        assert hasil[nama]["bt"]["nilai"] == hasil[nama]["bnb"]["nilai"] == hasil[nama]["dp"]["nilai"]
    return hasil


HALAMAN = r"""<!doctype html><html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Visualisasi Proyek 2</title>
<style>
body{margin:0;font:15px system-ui,sans-serif;background:#0f172a;color:#e2e8f0}
header{display:flex;flex-wrap:wrap;gap:8px;padding:10px 16px;align-items:center;background:#1e293b}
select,button{font:inherit;padding:6px 10px;border-radius:6px;border:1px solid #475569;background:#0f172a;color:inherit}
button{cursor:pointer}#info{padding:8px 16px;min-height:66px;line-height:1.5}
canvas{display:block;width:100%;height:calc(100vh - 175px);min-height:320px}
b{color:#fbbf24}
</style></head><body>
<header>
<select id="algo">
<option value="greedy">Rute: Greedy (Dijkstra)</option><option value="dnc">Rute: Divide and Conquer</option>
<option value="dp">Muatan: DP tabel</option><option value="hemat">Muatan: DP hemat</option>
<option value="bt">Muatan: Backtracking</option><option value="bnb">Muatan: Branch and Bound</option>
</select>
<select id="ukuran"></select>
<button id="main">▶ Putar</button><button id="satu">Selangkah</button><button id="ulang">Ulang</button><button id="akhir">Hasil akhir</button>
<label>Kecepatan <input id="cepat" type="range" min="0" max="100" value="35"></label>
</header>
<div id="info"></div><canvas id="c"></canvas>
<script>
const D = __DATA__;
const $ = id => document.getElementById(id), cv = $("c"), g = cv.getContext("2d");
let algo, key, S, t = 0, jalan = false, sisa = 0, L, H;
const rute = () => algo === "greedy" || algo === "dnc";

function ganti(baru){
  algo = $("algo").value;
  if (baru){ const k = Object.keys(rute() ? D.rute : D.muatan);
    $("ukuran").innerHTML = k.map(v => `<option value="${v}">${rute() ? v + " simpul" : v}</option>`).join("");
    if (rute()) $("ukuran").value = "250"; }
  key = $("ukuran").value; siapkan();
}
function siapkan(){
  jalan = false; $("main").textContent = "▶ Putar"; t = 0; sisa = 0;
  const d = rute() ? D.rute[key] : D.muatan[key];
  if (rute()) S = {d, r: d[algo], n: d[algo].log.length};
  else if (algo === "dp" || algo === "hemat") S = {d, r: d.dp, n: d.barang.length * (d.W + 1)};
  else { S = {d, r: d[algo], n: d[algo].pohon.length}; susunPohon(S.r.pohon); }
  maju(0); gambar();
}
function susunPohon(p){
  const anak = p.map(() => []); p.forEach((s, i) => { if (s.p >= 0) anak[s.p].push(i); });
  let daun = 0;
  (function letak(i){ const a = anak[i].slice().sort((m, n) => p[n].ambil - p[m].ambil);
    if (!a.length) p[i].x = daun++; else { a.forEach(letak); p[i].x = (p[a[0]].x + p[a[a.length-1]].x) / 2; } })(0);
  S.daun = daun;
}
function reset(){ S.lihat = new Set(); S.biaya = new Map([[0, 0]]); S.asal = new Map(); S.wil = []; S.gab = null; S.kini = null; S.sisi = null; S.proses = 0; }
function maju(ke){
  ke = Math.max(0, Math.min(S.n, ke));
  if (rute()){
    if (ke <= t) { reset(); t = 0; }
    for (; t < ke; t++){ const e = S.r.log[t];
      if (e[0] === "p"){ S.lihat.add(e[1]); S.kini = e[1]; S.proses++; }
      else if (e[0] === "r"){ S.asal.set(e[2], e[1]); S.biaya.set(e[2], e[3]); S.sisi = [e[1], e[2], e[3]]; }
      else if (e[0] === "s"){ S.wil.push(e); S.gab = null; }
      else if (e[0] === "g"){ S.gab = e; }
      else { S.wil.pop(); S.gab = null; } }
  }
  t = ke;
}
function ukurKanvas(){ const s = devicePixelRatio || 1; L = cv.clientWidth; H = cv.clientHeight;
  cv.width = L * s; cv.height = H * s; g.setTransform(s, 0, 0, s, 0, 0); }
function garis(a, b, warna, tebal){ g.strokeStyle = warna; g.lineWidth = tebal; g.beginPath(); g.moveTo(...a); g.lineTo(...b); g.stroke(); }
function titik(p, r, warna){ g.fillStyle = warna; g.beginPath(); g.arc(p[0], p[1], r, 0, 7); g.fill(); }
function teks(s, x, y, warna = "#e2e8f0", u = 12, rata = "center"){ g.fillStyle = warna; g.font = u + "px system-ui"; g.textAlign = rata; g.textBaseline = "middle"; g.fillText(s, x, y); }

function gambar(){ ukurKanvas(); g.clearRect(0, 0, L, H); rute() ? gambarRute() : (algo === "dp" || algo === "hemat") ? gambarDP() : gambarPohon(); }

function gambarRute(){
  const xy = S.d.xy, ids = Object.keys(xy), xs = ids.map(i => xy[i][0]), ys = ids.map(i => xy[i][1]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  const X = x => 20 + (x - x0) / (x1 - x0 || 1) * (L - 40), Y = y => H - 20 - (y - y0) / (y1 - y0 || 1) * (H - 40);
  const P = i => [X(xy[i][0]), Y(xy[i][1])];
  const w = S.wil[S.wil.length - 1];
  if (w && t < S.n){ g.fillStyle = "rgba(56,189,248,.12)"; g.fillRect(X(w[1]) - 4, 0, X(w[2]) - X(w[1]) + 8, H); }
  if (S.gab && t < S.n){ g.fillStyle = "rgba(244,114,182,.14)"; g.fillRect(X(S.gab[1]) - 4, 0, X(S.gab[3]) - X(S.gab[1]) + 8, H);
    garis([X(S.gab[2]), 0], [X(S.gab[2]), H], "#f472b6", 2); }
  S.d.sisi.forEach(([a, b]) => garis(P(a), P(b), "rgba(148,163,184,.15)", 1));
  S.asal.forEach((u, v) => garis(P(u), P(v), "rgba(56,189,248,.55)", 1));
  const kecil = ids.length > 1000 ? 1.4 : ids.length > 100 ? 3 : 6;
  ids.forEach(i => titik(P(i), kecil, S.lihat.has(+i) ? "#38bdf8" : "#64748b"));
  if (t === S.n) S.r.rute.slice(1).forEach((v, i) => { garis(P(S.r.rute[i]), P(v), "#fbbf24", 4); titik(P(v), 5, "#fbbf24"); });
  if (S.sisi && t < S.n) garis(P(S.sisi[0]), P(S.sisi[1]), "#fbbf24", 3);
  if (S.kini !== null && t < S.n) titik(P(S.kini), 8, "#f472b6");
  titik(P(0), 9, "#4ade80"); teks("mulai 0", P(0)[0], P(0)[1] - 16, "#4ade80");
  titik(P(S.d.tujuan), 9, "#f87171"); teks("tujuan " + S.d.tujuan, P(S.d.tujuan)[0], P(S.d.tujuan)[1] - 16, "#f87171");
  let ket = algo === "greedy" ? "Selalu memproses simpul dengan <b>total biaya terkecil</b> dari node 0." :
    S.gab && t < S.n ? `<b>GABUNG</b> di tingkat ${S.gab[4]}: periksa jalur yang menyeberang garis merah muda, lalu sebarkan perbaikan.` :
    w && t < S.n ? `<b>BELAH / SELESAIKAN</b>: wilayah biru, tingkat ${w[3]}, berisi ${w[4]} simpul.` : "Peta diurutkan menurut koordinat x, lalu dibelah dua berulang.";
  if (S.sisi && t < S.n) ket += `<br>Jalur ${S.sisi[0]} → ${S.sisi[1]}: biaya ke simpul ${S.sisi[1]} sekarang ${S.sisi[2]}.`;
  if (t === S.n) ket = `<b>Selesai.</b> Biaya termurah <b>${S.r.biaya}</b>. Rute: ${S.r.rute.join(" → ")}`;
  $("info").innerHTML = ket + `<br>Pemrosesan simpul: ${S.proses} | langkah ${t}/${S.n}`;
}

function gambarDP(){
  const {W, barang} = S.d, b = S.r.baris, n = barang.length, maks = b[n][W] || 1;
  const i = Math.min(n, Math.floor(t / (W + 1)) + 1), k = t % (W + 1);
  const hemat = algo === "hemat", selesai = t === S.n;
  const w = hemat ? W - k : k;                       // hemat diisi dari kanan ke kiri
  const kiri = 170, cw = (L - kiri - 10) / (W + 1), ch = Math.min(34, (H - 30) / ((hemat ? 1 : n + 1) + 1));
  const pos = (r, c) => [kiri + c * cw, 24 + r * ch];
  for (let c = 0; c <= W; c += Math.max(1, Math.ceil(28 / cw))) teks(c, kiri + (c + .5) * cw, 12, "#94a3b8", 11);
  teks("kapasitas (kg) →", kiri - 8, 12, "#94a3b8", 11, "right");
  const kotak = (r, c, v, warna) => { const [x, y] = pos(r, c);
    g.fillStyle = warna || `hsl(199,75%,${12 + 30 * v / maks}%)`; g.fillRect(x, y, Math.max(1, cw - 1), ch - 2);
    if (cw > 22) teks(v, x + cw / 2, y + ch / 2, "#fff", Math.min(12, cw / 2.4)); };
  const sumber = w >= (selesai ? 0 : barang[i-1][1]) && !selesai ? w - barang[i-1][1] : null;
  if (hemat){
    for (let c = 0; c <= W; c++) kotak(0, c, selesai || c > w ? b[selesai ? n : i][c] : b[i-1][c]);
    teks(selesai ? "baris terakhir" : `satu baris (barang ke-${i})`, kiri - 8, 24 + ch / 2, "#e2e8f0", 12, "right");
  } else {
    for (let r = 0; r <= n; r++){
      teks(r ? `+ barang ${barang[r-1][0]} (${barang[r-1][1]}kg, ${barang[r-1][2]})` : "belum ada", kiri - 8, 24 + r * ch + ch / 2, "#e2e8f0", 11, "right");
      for (let c = 0; c <= W; c++) if (selesai || r < i || (r === i && c <= w)) kotak(r, c, b[r][c]); }
  }
  if (!selesai){
    kotak(hemat ? 0 : i, w, b[i][w], "#f472b6");
    if (sumber !== null){ kotak(hemat ? 0 : i - 1, sumber, b[i-1][sumber], "#fbbf24"); }
    const [id, berat, nilai] = barang[i-1], atas = b[i-1][w];
    $("info").innerHTML = `Barang <b>${id}</b> (${berat} kg, nilai ${nilai}), kapasitas <b>${w} kg</b>.<br>` +
      (sumber === null ? `Tidak muat, pakai nilai lama ${atas}.` :
       `Tanpa barang: ${atas}. Dengan barang: ${nilai} + catatan sisa ${sumber} kg (${b[i-1][sumber]}, kuning) = ${nilai + b[i-1][sumber]}. Ambil yang besar: <b>${b[i][w]}</b>.`) +
      (hemat ? "<br>Diisi dari kanan ke kiri, angka di kiri masih angka lama." : "");
  } else {
    if (!hemat){ let c = W; for (let r = n; r > 0; r--){ const ambil = S.r.pilih.includes(barang[r-1][0]);
        const [x, y] = pos(r, c); g.strokeStyle = ambil ? "#4ade80" : "#fbbf24"; g.lineWidth = 3; g.strokeRect(x, y, Math.max(2, cw - 1), ch - 2);
        if (ambil) c -= barang[r-1][1]; } }
    $("info").innerHTML = `<b>Selesai.</b> Nilai terbaik <b>${S.r.nilai}</b>. Barang dipilih: ${S.r.pilih.join(", ")}.` +
      (hemat ? "<br>Pilihan diketahui dari 1 bit 'diambil/tidak' yang dicatat tiap kotak." : "<br>Kotak bergaris = telusur balik (hijau: barang diambil).");
  }
}

function gambarPohon(){
  const p = S.r.pohon, n = S.r.urutan.length;
  const X = s => 30 + (s.x + .5) * (L - 40) / S.daun, Y = s => 22 + s.d * (H - 40) / n;
  const r = Math.max(1.5, Math.min(13, (L - 40) / S.daun / 2.3));
  S.r.urutan.forEach((id, i) => teks("brg " + id, 4, (Y({d:i}) + Y({d:i+1})) / 2, "#94a3b8", 10, "left"));
  const jumlah = Math.min(p.length, t + 1);
  for (let i = 0; i < jumlah; i++){ const s = p[i]; if (s.p >= 0) garis([X(p[s.p]), Y(p[s.p])], [X(s), Y(s)], s.ambil ? "#38bdf8" : "#64748b", 1.2); }
  for (let i = 0; i < jumlah; i++){ const s = p[i];
    titik([X(s), Y(s)], r, s.pangkas ? "#f87171" : s.baru ? "#4ade80" : "#38bdf8");
    if (r >= 11) teks(s.v, X(s), Y(s), "#0f172a", 10); }
  const s = p[jumlah - 1];
  g.strokeStyle = "#f472b6"; g.lineWidth = 3; g.beginPath(); g.arc(X(s), Y(s), r + 4, 0, 7); g.stroke();
  const putus = p.slice(0, jumlah).filter(q => q.pangkas).length;
  let ket = `${s.d ? (s.ambil ? "<b>AMBIL</b>" : "<b>LEWATI</b>") + " barang " + S.r.urutan[s.d - 1] : "Mulai"}: berat ${s.w}/${S.d.W} kg, nilai ${s.v}. Terbaik sejauh ini <b>${s.terbaik}</b>.`;
  if (s.pangkas) ket += `<br><b>DIPANGKAS</b>: ${s.pangkas}.`;
  else if (s.batas !== undefined) ket += `<br>Perkiraan tertinggi cabang ini ${s.batas}, jadi masih layak diteruskan.`;
  if (t === S.n) ket = `<b>Selesai.</b> Nilai <b>${S.r.nilai}</b>, barang ${S.r.pilih.join(", ")}.`;
  $("info").innerHTML = ket + `<br>Simpul pohon: ${jumlah}/${p.length} | cabang dipangkas: ${putus}` + (algo === "bnb" ? " | barang diurutkan dari nilai per kg tertinggi" : "");
}

function putar(){
  if (jalan){
    const v = +$("cepat").value; sisa += Math.pow(10, v / 33) / 20;   // langkah per frame
    if (sisa >= 1){ maju(t + Math.floor(sisa)); sisa %= 1; gambar(); }
    if (t >= S.n){ jalan = false; $("main").textContent = "▶ Putar"; }
  }
  requestAnimationFrame(putar);
}
$("algo").onchange = () => ganti(rute() !== ["greedy","dnc"].includes($("algo").value));
$("ukuran").onchange = () => ganti(false);
$("main").onclick = () => { if (t >= S.n) { maju(0); } jalan = !jalan; $("main").textContent = jalan ? "⏸ Jeda" : "▶ Putar"; };
$("satu").onclick = () => { jalan = false; $("main").textContent = "▶ Putar"; maju(t + 1); gambar(); };
$("ulang").onclick = siapkan;
$("akhir").onclick = () => { jalan = false; $("main").textContent = "▶ Putar"; maju(S.n); gambar(); };
addEventListener("resize", gambar);
ganti(true); putar();
</script></body></html>"""


def main():
    isi = {"rute": peta_rute(), "muatan": data_muatan()}
    keluaran = ROOT / "visualisasi.html"
    keluaran.write_text(HALAMAN.replace("__DATA__", json.dumps(isi, separators=(",", ":"))), encoding="utf-8")
    print(f"Selesai: {keluaran}")
    if "--tanpa-browser" not in sys.argv:
        webbrowser.open(keluaran.as_uri())


if __name__ == "__main__":
    main()
