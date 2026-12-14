import argparse
import csv
import http.server
import json
import math
import os
import random
import secrets
import sys
import threading
import urllib.parse
import webbrowser

# konfigurasi
NAMA_APP = "Distraction Tracker"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_DEFAULT = os.path.join(BASE_DIR, "student_productivity_distraction_dataset_20000.csv")
MODEL_PATH = os.path.join(BASE_DIR, "model_distraction_tracker.json")
RULES_PATH = os.path.join(BASE_DIR, "aturan_pohon_distraction_tracker.txt")
UI_PATH = os.path.join(BASE_DIR, "ui_distraction_tracker.html")

LABELS = ["rendah", "sedang", "tinggi"]
MAX_DEPTH_DEFAULT = 5

# kolom csv, nama di UI, satuan, min, maks, nilai awal, langkah slider
FITUR = [
    ("social_media_hours", "Media sosial per hari", "jam", 0, 8, 4.0, 0.5),
    ("youtube_hours", "YouTube per hari", "jam", 0, 6, 3.0, 0.5),
    ("gaming_hours", "Game per hari", "jam", 0, 6, 3.0, 0.5),
    ("study_hours_per_day", "Jam belajar per hari", "jam", 0.5, 10, 5.0, 0.5),
    ("phone_usage_hours", "Pemakaian HP per hari", "jam", 0.5, 12, 6.0, 0.5),
]
FITUR_COLS = [f[0] for f in FITUR]
META = {f[0]: f for f in FITUR}

# fitur yang dilihat pohon, diolah dari 5 isian di atas
# media sosial + youtube + game digabung jadi satu: hiburan_efektif
FITUR_MODEL = [
    ("hiburan_efektif", "Hiburan efektif", "jam"),
    ("study_hours_per_day", "Jam belajar per hari", "jam"),
    ("phone_usage_hours", "Pemakaian HP per hari", "jam"),
]
FITUR_MODEL_COLS = [f[0] for f in FITUR_MODEL]
META_MODEL = {f[0]: f for f in FITUR_MODEL}
KOLOM_DISTRAKSI = ["social_media_hours", "youtube_hours", "gaming_hours"]
NAMA_DISTRAKSI = {"social_media_hours": "media sosial", "youtube_hours": "YouTube",
                  "gaming_hours": "game"}

# bobot rumus skor (poin per jam), boleh diubah
BOBOT = {
    "social_media_hours": 1.0,    # hiburan utama
    "youtube_hours": 0.5,         # sebagian sudah masuk media sosial
    "gaming_hours": 1.0,
    "phone_usage_hours": 0.25,    # HP juga untuk komunikasi
    "study_hours_per_day": -0.5,  # mengurangi distraksi
}
NAMA_BOBOT = {"social_media_hours": "media sosial", "youtube_hours": "YouTube",
              "gaming_hours": "game", "phone_usage_hours": "HP", "study_hours_per_day": "belajar"}

SARAN = {
    "rendah": "Bagus! Distraksimu masih terkendali. Pertahankan.",
    "sedang": "Distraksimu mulai tinggi. Kurangi {top} dan lindungi jam belajarmu.",
    "tinggi": "Distraksi TINGGI! Waktu banyak terpakai untuk hiburan dan HP. Batasi {top} "
              "dan coba teknik Pomodoro (25 menit fokus, 5 menit istirahat).",
}
WARNA_ANSI = {"rendah": "\033[92m", "sedang": "\033[93m", "tinggi": "\033[91m"}

os.system("")  # biar warna jalan di cmd windows


# data dan label
def muat_data(csv_path, mode):
    # baca csv, baris yang rusak dilewati
    if not os.path.exists(csv_path):
        print(f"[!] File dataset tidak ditemukan: {csv_path}")
        print("    Taruh file CSV dari Kaggle di folder yang sama dengan program ini,")
        print("    atau tunjuk lokasinya dengan --csv NAMA_FILE.csv")
        sys.exit(1)

    butuh = list(FITUR_COLS) + (["focus_score"] if mode == "fokus" else [])
    rows, dilewati = [], 0
    with open(csv_path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        hilang = [c for c in butuh if c not in (reader.fieldnames or [])]
        if hilang:
            print(f"[!] Kolom berikut tidak ada di CSV: {', '.join(hilang)}")
            print(f"    Kolom yang ada: {', '.join(reader.fieldnames or [])}")
            sys.exit(1)
        for r in reader:
            try:
                rows.append({c: float(r[c]) for c in butuh})
            except (ValueError, TypeError):
                dilewati += 1
    if dilewati:
        print(f"[!] {dilewati} baris dilewati karena ada nilai kosong/rusak.")
    return rows


def hiburan_efektif(nilai):
    # jam hiburan dikali bobot masing-masing
    return sum(BOBOT[c] * nilai[c] for c in KOLOM_DISTRAKSI)


def fitur_model(nilai):
    # 5 isian jadi 3 fitur untuk pohon
    return [hiburan_efektif(nilai), nilai["study_hours_per_day"], nilai["phone_usage_hours"]]


def skor_distraksi(nilai):
    # skor distraksi dari rumus bobot
    return sum(BOBOT[c] * nilai[c] for c in BOBOT)


def skor_label(row, mode):
    # nilai yang dipakai untuk menentukan label
    return skor_distraksi(row) if mode == "gabungan" else row["focus_score"]


def hitung_ambang(rows, mode, batas=None):
    # batas rendah/sedang/tinggi, defaultnya persentil 33% dan 67%
    if batas:
        return (float(batas[0]), float(batas[1]))
    s = sorted(skor_label(r, mode) for r in rows)
    n = len(s)
    return (round(s[n // 3], 2), round(s[(2 * n) // 3], 2))


def beri_label(mode, skor, ambang):
    a, b = ambang
    if mode == "gabungan":         # skor makin besar = makin terdistraksi
        return "rendah" if skor <= a else ("sedang" if skor <= b else "tinggi")
    # mode fokus: skor fokus makin kecil = makin terdistraksi
    return "tinggi" if skor <= a else ("sedang" if skor <= b else "rendah")


def teks_rumus():
    out = ""
    for i, (c, w) in enumerate(BOBOT.items()):
        suku = f"{abs(w):g} x {NAMA_BOBOT[c]}"
        out += (("- " if w < 0 else "") + suku) if i == 0 else f" {'-' if w < 0 else '+'} {suku}"
    return f"skor = {out} (jam per hari; bobot dapat diubah di BOBOT)"


def teks_bobot_hiburan():
    return ", ".join(f"{NAMA_BOBOT[c]} {BOBOT[c]:g}x" for c in KOLOM_DISTRAKSI)


def deskripsi_mode(mode, ambang):
    a, b = ambang
    if mode == "gabungan":
        return f"{teks_rumus()}; rendah <= {a}, sedang <= {b}, tinggi > {b}"
    return f"focus_score (dibalik): tinggi <= {a}, sedang <= {b}, rendah > {b}"


# decision tree (cart)
def count_labels(rows):
    c = {}
    for _, y in rows:
        c[y] = c.get(y, 0) + 1
    return c


def gini(counts, n):
    return 1 - sum((v / n) ** 2 for v in counts.values())


def majority(counts):
    return max(counts.items(), key=lambda kv: kv[1])[0]


def build_tree(rows, n_fitur, depth, max_depth, min_leaf, importance):
    # bangun pohon rekursif: di tiap node coba semua fitur dan titik potong,
    # ambil yang gini gabungannya paling kecil. rows = list of (fitur, label)
    n = len(rows)
    counts = count_labels(rows)
    node = {"counts": counts, "n": n, "label": majority(counts)}
    g = gini(counts, n)
    if depth >= max_depth or g == 0 or n < 2 * min_leaf:
        return node

    best = None  # (fitur, threshold, gini)
    for f in range(n_fitur):
        srt = sorted(rows, key=lambda r: r[0][f])
        left, right, nl = {}, dict(counts), 0
        for i in range(n - 1):
            lab = srt[i][1]
            left[lab] = left.get(lab, 0) + 1
            right[lab] -= 1
            nl += 1
            if srt[i][0][f] == srt[i + 1][0][f]:
                continue
            nr = n - nl
            if nl < min_leaf or nr < min_leaf:
                continue
            w = (nl * gini(left, nl) + nr * gini(right, nr)) / n
            if best is None or w < best[2]:
                best = (f, (srt[i][0][f] + srt[i + 1][0][f]) / 2, w)

    if best is None or g - best[2] <= 1e-9:
        return node

    f, thr, w = best
    importance[f] += n * (g - w)
    node["f"], node["thr"] = f, thr
    node["left"] = build_tree([r for r in rows if r[0][f] <= thr], n_fitur, depth + 1,
                              max_depth, min_leaf, importance)
    node["right"] = build_tree([r for r in rows if r[0][f] > thr], n_fitur, depth + 1,
                               max_depth, min_leaf, importance)
    return node


def predict_vector(tree, x):
    node = tree
    while "left" in node:
        node = node["left"] if x[node["f"]] <= node["thr"] else node["right"]
    return node["label"]


def export_text(node, names, depth=0):
    # aturan pohon dalam bentuk teks
    pad = "|   " * depth
    if "left" not in node:
        detail = ", ".join(f"{l}={node['counts'].get(l, 0)}" for l in LABELS)
        return f"{pad}|--- kelas: {node['label']}  (n={node['n']}; {detail})\n"
    name, t = names[node["f"]], round(node["thr"], 3)
    return (f"{pad}|--- {name} <= {t}\n" + export_text(node["left"], names, depth + 1)
            + f"{pad}|--- {name} >  {t}\n" + export_text(node["right"], names, depth + 1))


# ringkasan dataset
def info(csv_path):
    print(f"=== RINGKASAN DATASET ({NAMA_APP}) ===")
    rows_all = muat_data(csv_path, "fokus")  # mode fokus supaya focus_score ikut terbaca
    for r in rows_all:
        r["hiburan_efektif"] = hiburan_efektif(r)
    print(f"File     : {os.path.basename(csv_path)}")
    print(f"Jumlah   : {len(rows_all)} baris, fitur yang dipakai: {len(FITUR_COLS)}")
    print("\nStatistik fitur (min / rata-rata / maks):")
    for col in FITUR_COLS + ["hiburan_efektif"]:
        v = [r[col] for r in rows_all]
        print(f"  {col:<22} {min(v):7.2f} / {sum(v) / len(v):7.2f} / {max(v):7.2f}")
    v = [r["focus_score"] for r in rows_all]
    print(f"  {'focus_score':<22} {min(v):7.2f} / {sum(v) / len(v):7.2f} / {max(v):7.2f}")

    for mode in ("gabungan", "fokus"):
        ambang = hitung_ambang(rows_all, mode)
        lab = [beri_label(mode, skor_label(r, mode), ambang) for r in rows_all]
        print(f"\n--- Definisi label '{mode}' ---")
        print(f"  {deskripsi_mode(mode, ambang)}")
        print("  Rata-rata fitur per kelas:")
        print("  " + " " * 22 + "".join(l.rjust(9) for l in LABELS))
        for col in FITUR_COLS + ["hiburan_efektif"]:
            cells = []
            for l in LABELS:
                v = [r[col] for r, y in zip(rows_all, lab) if y == l]
                cells.append(f"{sum(v) / len(v):9.2f}" if v else " " * 9)
            print(f"  {col:<22}" + "".join(cells))
        print(f"  {'jumlah baris':<22}" + "".join(f"{lab.count(l):9d}" for l in LABELS))
    print("\nCatatan: kalau rata-rata fitur hampir sama di ketiga kelas, fitur itu tidak")
    print("membedakan kelas. Pohon keputusan hanya bisa belajar dari fitur yang berbeda antar kelas.")


# training dan evaluasi
def akurasi(tree, data):
    return sum(1 for x, y in data if predict_vector(tree, x) == y) / len(data)


def train_model(csv_path=CSV_DEFAULT, mode="gabungan", batas=None, max_depth=MAX_DEPTH_DEFAULT):
    print(f"[i] Memuat dataset: {os.path.basename(csv_path)}")
    data = muat_data(csv_path, mode)
    ambang = hitung_ambang(data, mode, batas)
    print(f"[i] Mode label : {mode}")
    print(f"[i] Definisi   : {deskripsi_mode(mode, ambang)}")

    rows = [(fitur_model(r), beri_label(mode, skor_label(r, mode), ambang))
            for r in data]

    print("\nDistribusi kelas:")
    dist = count_labels(rows)
    for l in LABELS:
        print(f"  {l:<8} {dist.get(l, 0):6d}  ({100 * dist.get(l, 0) / len(rows):.1f}%)")
    print(f"  {'total':<8} {len(rows):6d}")

    # bagi data 80% latih, 20% uji
    rng = random.Random(42)
    shuffled = rows[:]
    rng.shuffle(shuffled)
    cut = int(len(shuffled) * 0.8)
    train, test = shuffled[:cut], shuffled[cut:]

    min_leaf = max(5, len(train) // 200)
    print(f"\nPengaturan pohon: kedalaman maks={max_depth}, minimal contoh per ujung={min_leaf}")
    print(f"Data latih={len(train)}, data uji={len(test)}")
    importance = [0.0] * len(FITUR_MODEL_COLS)
    tree = build_tree(train, len(FITUR_MODEL_COLS), 0, max_depth, min_leaf, importance)

    # evaluasi di data uji
    cm = {a: {p: 0 for p in LABELS} for a in LABELS}
    benar = 0
    for x, y in test:
        pred = predict_vector(tree, x)
        cm[y][pred] += 1
        benar += pred == y
    acc = benar / len(test)
    acc_latih = akurasi(tree, train)
    baseline = max(count_labels(test).values()) / len(test)

    print(f"\nAkurasi data latih            : {100 * acc_latih:.2f}%")
    print(f"Akurasi data uji              : {100 * acc:.2f}%  ({benar}/{len(test)})")
    print(f"Baseline (tebak kelas terbanyak): {100 * baseline:.2f}%")

    print("\nPrecision / Recall / F1 per kelas:")
    for l in LABELS:
        tp = cm[l][l]
        fp = sum(cm[a][l] for a in LABELS if a != l)
        fn = sum(cm[l][p] for p in LABELS if p != l)
        prec = tp / (tp + fp) if tp + fp else 0
        rec = tp / (tp + fn) if tp + fn else 0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0
        print(f"  {l:<8} precision={prec:.2f}  recall={rec:.2f}  f1={f1:.2f}")

    print("\nConfusion matrix (baris = aktual, kolom = prediksi):")
    print("           " + "".join(l.rjust(8) for l in LABELS))
    for a in LABELS:
        print(f"  {a:<8} " + "".join(str(cm[a][p]).rjust(8) for p in LABELS))

    print("\nPentingnya fitur (feature importance):")
    total = sum(importance)
    for name, v in sorted(zip(FITUR_MODEL_COLS, importance), key=lambda t: -t[1]):
        print(f"  {name:<22} {(v / total if total else 0):.3f}")
    print(f"  (hiburan_efektif = {teks_bobot_hiburan()}; media sosial, YouTube, dan game berpengaruh lewat fitur ini)")

    # peringatan supaya hasilnya tidak disalahartikan
    print()
    if acc < baseline + 0.05:
        print("[!] PERINGATAN: akurasi hampir sama dengan tebakan acak/baseline. Fitur yang dipakai")
        print("    nyaris tidak berhubungan dengan label, jadi model tidak benar-benar belajar pola.")
    if mode == "gabungan":
        print("[i] CATATAN: pada mode 'gabungan', label dibuat dari rumus skor distraksi yang memakai")
        print("    kelima fitur. Akurasi menunjukkan seberapa baik pohon mendekati aturan pelabelan itu,")
        print("    bukan bukti bahwa ia menebak distraksi nyata. Jelaskan ini di laporan.")

    teks = export_text(tree, FITUR_MODEL_COLS)
    print("\nAturan pohon keputusan:")
    print(teks)

    model = {
        "app": NAMA_APP,
        "features": FITUR_MODEL_COLS, "fitur_mentah": FITUR_COLS, "labels": LABELS, "mode": mode,
        "ambang": list(ambang), "definisi": deskripsi_mode(mode, ambang),
        "bobot": BOBOT if mode == "gabungan" else None,
        "dataset": os.path.basename(csv_path),
        "evaluasi": {"akurasi_uji": round(acc, 4), "akurasi_latih": round(acc_latih, 4),
                     "baseline": round(baseline, 4), "n_latih": len(train), "n_uji": len(test),
                     "kedalaman": max_depth},
        "tree": tree,
    }
    with open(MODEL_PATH, "w", encoding="utf-8") as fh:
        json.dump(model, fh, indent=1)
    with open(RULES_PATH, "w", encoding="utf-8") as fh:
        fh.write(teks)
    print(f"[✓] Model disimpan ke {os.path.basename(MODEL_PATH)}")
    print(f"[✓] Aturan pohon disimpan ke {os.path.basename(RULES_PATH)}")
    return model


def load_model(csv_path=CSV_DEFAULT):
    if not os.path.exists(MODEL_PATH):
        print("[i] Model belum ada, melatih model terlebih dahulu...\n")
        train_model(csv_path)
    with open(MODEL_PATH, encoding="utf-8") as fh:
        model = json.load(fh)
    if model.get("features") != FITUR_MODEL_COLS:
        print("[i] Model lama memakai fitur yang berbeda, melatih ulang model...\n")
        model = train_model(csv_path)
    elif model.get("mode") == "gabungan" and model.get("bobot") != BOBOT:
        print("[i] Bobot rumus berubah sejak model dilatih, melatih ulang model...\n")
        model = train_model(csv_path)
    return model


# prediksi
def validasi(nilai):
    # cek input dari UI, hasilnya (data, None) atau (None, pesan error)
    if not isinstance(nilai, dict):
        return None, "Data tidak valid."
    bersih = {}
    for col, nama, satuan, lo, hi, *_ in FITUR:
        if col not in nilai:
            return None, f"'{nama}' belum diisi."
        try:
            v = float(nilai[col])
        except (TypeError, ValueError):
            return None, f"'{nama}' harus berupa angka."
        if not math.isfinite(v) or not lo <= v <= hi:
            return None, f"'{nama}' harus antara {lo} dan {hi}."
        bersih[col] = v
    return bersih, None


def prediksi(model, nilai):
    # telusuri pohon dari akar sampai daun, langkahnya disimpan untuk "alasan model"
    x = fitur_model({c: float(nilai[c]) for c in FITUR_COLS})
    node, langkah = model["tree"], []
    while "left" in node:
        i, thr = node["f"], node["thr"]
        op, nxt = ("<=", node["left"]) if x[i] <= thr else (">", node["right"])
        langkah.append({"col": model["features"][i], "nilai": x[i], "op": op, "thr": round(thr, 3)})
        node = nxt
    n = node["n"]
    probs = {l: node["counts"].get(l, 0) / n for l in model["labels"]}
    return node["label"], langkah, probs[node["label"]], n, probs


def teks_langkah(l):
    _, nama, satuan = META_MODEL[l["col"]]
    unit = f" {satuan}" if satuan in ("jam", "kali") else ""
    return f"{nama} = {l['nilai']:g}{unit} {l['op']} {l['thr']:g}{unit}"


def buat_saran(level, nilai):
    top = max(KOLOM_DISTRAKSI, key=lambda c: BOBOT[c] * nilai[c])  # penyumbang distraksi terbesar
    teks = SARAN[level].format(top=NAMA_DISTRAKSI[top])
    if nilai["study_hours_per_day"] < 3:
        teks += f" Jam belajarmu baru {nilai['study_hours_per_day']:g} jam per hari; coba tambah porsinya."
    if nilai["phone_usage_hours"] > 8:
        teks += (f" Pemakaian HP {nilai['phone_usage_hours']:g} jam per hari cukup tinggi; "
                 "coba aktifkan batas waktu layar.")
    return teks


def tampilkan_hasil(model, nilai):
    level, langkah, yakin, n, _ = prediksi(model, nilai)
    print(f"\n  Tingkat distraksi : {WARNA_ANSI[level]}{level.upper()}\033[0m "
          f"(keyakinan {100 * yakin:.0f}% dari {n} data latih di cabang ini)")
    print(f"  Hiburan efektif   : {hiburan_efektif(nilai):.1f} jam/hari ({teks_bobot_hiburan()})")
    if model.get("mode") == "gabungan":
        print(f"  Skor rumus        : {skor_distraksi(nilai):.1f} poin "
              f"(rendah <= {model['ambang'][0]}, sedang <= {model['ambang'][1]})")
    print("  Jalur keputusan   :")
    for l in langkah:
        print(f"      - {teks_langkah(l)}")
    print(f"  Saran             : {buat_saran(level, nilai)}\n")


# demo
def demo_profiles():
    # profil 3-4: hiburan sama, jam belajar beda
    # profil 5-6: total jam hiburan sama (7,5), YouTube vs media sosial
    def prof(nama, sosmed, yt, game, belajar, hp):
        return nama, {"social_media_hours": sosmed, "youtube_hours": yt, "gaming_hours": game,
                      "study_hours_per_day": belajar, "phone_usage_hours": hp}
    return [
        prof("Mahasiswa fokus (hiburan minim, belajar banyak)", 0.5, 0.5, 0.2, 7, 3),
        prof("Hiburan sedang-sedang saja", 3.5, 3, 2.5, 4, 5),
        prof("Hiburan 8 jam per hari, tapi jarang belajar (1 jam)", 3.5, 2.5, 2, 1, 5),
        prof("Hiburan SAMA 8 jam, tapi rajin belajar (9 jam)", 3.5, 2.5, 2, 9, 5),
        prof("Total hiburan 7,5 jam, kebanyakan YouTube", 1, 6, 0.5, 4, 5),
        prof("Total hiburan 7,5 jam, kebanyakan media sosial", 6, 1, 0.5, 4, 5),
        prof("Hampir seharian di media sosial, YouTube, dan game", 7, 5, 5, 2, 10),
    ]


def demo():
    model = load_model()
    print(f"\nModel: {model['definisi']}")
    for nama, nilai in demo_profiles():
        print(f"\nSkenario: {nama}")
        tampilkan_hasil(model, nilai)


# ui web
def info_payload(model):
    # data isian dan info model untuk UI
    fitur = [{"col": col, "nama": nama, "satuan": satuan, "min": lo, "max": hi,
              "default": default, "step": step,
              "grup": "hiburan" if col in KOLOM_DISTRAKSI else "lain"}
             for col, nama, satuan, lo, hi, default, step in FITUR]
    keys = ("app", "mode", "definisi", "ambang", "evaluasi", "dataset")
    return {"app": NAMA_APP, "fitur": fitur, "model": {k: model.get(k) for k in keys},
            "bobot": {c: BOBOT[c] for c in KOLOM_DISTRAKSI}, "bobot_teks": teks_bobot_hiburan()}


def hasil_payload(model, nilai):
    level, langkah, yakin, n, probs = prediksi(model, nilai)
    for l in langkah:
        _, nama, satuan = META_MODEL[l["col"]]
        l["nama"], l["satuan"] = nama, satuan
    return {"level": level, "keyakinan": yakin, "n": n, "probs": probs,
            "hiburan_efektif": hiburan_efektif(nilai),
            "saran": buat_saran(level, nilai), "jalur": langkah}


def start_ui():
    if not os.path.exists(UI_PATH):
        print(f"[!] File UI tidak ditemukan: {UI_PATH}")
        print(f"    Taruh {os.path.basename(UI_PATH)} di folder yang sama dengan program ini.")
        return

    model = load_model()
    token = secrets.token_hex(16)
    holder = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):  # matikan log request
            pass

        def _kirim(self, kode, isi, tipe="application/json; charset=utf-8"):
            data = isi if isinstance(isi, bytes) else str(isi).encode("utf-8")
            self.send_response(kode)
            self.send_header("Content-Type", tipe)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _json(self, kode, obj):
            self._kirim(kode, json.dumps(obj))

        def _boleh(self):
            # hanya terima dari localhost dan token yang cocok
            host = (self.headers.get("Host") or "").split(":")[0]
            return host in ("127.0.0.1", "localhost") and self.headers.get("x-token") == token

        def do_GET(self):
            path = urllib.parse.urlparse(self.path).path
            if path in ("/", "/index.html"):
                host = (self.headers.get("Host") or "").split(":")[0]
                if host not in ("127.0.0.1", "localhost"):
                    return self._json(403, {"error": "ditolak"})
                with open(UI_PATH, encoding="utf-8") as fh:
                    html = fh.read().replace("__TOKEN__", token)
                return self._kirim(200, html, "text/html; charset=utf-8")
            if not self._boleh():
                return self._json(403, {"error": "ditolak"})
            if path == "/api/info":
                return self._json(200, info_payload(model))
            if path == "/api/ping":
                return self._json(200, {"ok": True})
            self._json(404, {"error": "tidak ditemukan"})

        def do_POST(self):
            path = urllib.parse.urlparse(self.path).path
            if not self._boleh():
                return self._json(403, {"error": "ditolak"})
            try:
                panjang = min(int(self.headers.get("Content-Length") or 0), 20000)
                body = json.loads(self.rfile.read(panjang) or b"{}")
            except (ValueError, json.JSONDecodeError):
                return self._json(400, {"error": "Permintaan tidak valid."})
            if path == "/api/predict":
                bersih, err = validasi(body.get("values") if isinstance(body, dict) else None)
                if err:
                    return self._json(400, {"error": err})
                return self._json(200, hasil_payload(model, bersih))
            if path == "/api/quit":
                self._json(200, {"ok": True})
                threading.Thread(target=holder["server"].shutdown, daemon=True).start()
                return
            self._json(404, {"error": "tidak ditemukan"})

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    holder["server"] = server
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"=== {NAMA_APP.upper()} - UI ===")
    print(f"UI berjalan di {url}")
    print("Browser akan terbuka otomatis. Jika tidak, salin alamat di atas ke browser.")
    print("Tekan Ctrl+C di terminal ini (atau tombol 'Keluar dari program' di UI) untuk berhenti.\n")
    try:
        webbrowser.open(url)
    except Exception:
        pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        print("UI dihentikan.")


# menu dan main
def menu(csv_path):
    while True:
        print(f"\n=========== {NAMA_APP.upper()} ===========")
        print("1. Ringkasan dataset")
        print("2. Latih model (jalankan pertama kali)")
        print("3. Demo skenario (untuk presentasi)")
        print("4. Buka UI di browser (prediksi tingkat distraksi)")
        print("0. Keluar")
        try:
            pilihan = input("Pilih nomor: ").strip()
        except (EOFError, KeyboardInterrupt):
            return
        if pilihan == "1":
            info(csv_path)
        elif pilihan == "2":
            m = input("Definisi label: 1 = gabungan (5 faktor), 2 = fokus (analisis). "
                      "[Enter = 1]: ").strip()
            train_model(csv_path, "fokus" if m == "2" else "gabungan")
        elif pilihan == "3":
            demo()
        elif pilihan == "4":
            start_ui()
        elif pilihan == "0":
            print("Sampai jumpa!")
            return
        else:
            print("Pilihan tidak dikenal, coba lagi.")


def main():
    p = argparse.ArgumentParser(description=f"{NAMA_APP} - klasifikasi tingkat distraksi (Decision Tree)")
    p.add_argument("command", nargs="?", choices=["info", "train", "demo", "ui"],
                   help="kosongkan untuk membuka menu")
    p.add_argument("--csv", default=CSV_DEFAULT, help="lokasi file CSV dataset Kaggle")
    p.add_argument("--mode", choices=["gabungan", "fokus"], default="gabungan",
                   help="definisi label (default: gabungan)")
    p.add_argument("--batas", nargs=2, type=float, metavar=("A", "B"),
                   help="ambang skor tetap: skor <=A rendah, <=B sedang, selain itu tinggi (mode gabungan)")
    p.add_argument("--depth", type=int, default=MAX_DEPTH_DEFAULT, help="kedalaman maksimum pohon")
    a = p.parse_args()

    csv_path = a.csv if os.path.isabs(a.csv) or os.path.exists(a.csv) else os.path.join(BASE_DIR, a.csv)
    if a.command is None:
        menu(csv_path)
    elif a.command == "info":
        info(csv_path)
    elif a.command == "train":
        train_model(csv_path, a.mode, a.batas, a.depth)
    elif a.command == "demo":
        demo()
    elif a.command == "ui":
        start_ui()


if __name__ == "__main__":
    main()