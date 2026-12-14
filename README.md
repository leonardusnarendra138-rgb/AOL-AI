# Distraction Tracker

Aplikasi sederhana untuk mengklasifikasikan tingkat distraksi belajar menggunakan model Decision Tree. Antarmuka tersedia lewat browser lokal, dan aplikasi juga dapat dijalankan dari command line.

## Isi proyek

- `distraction_tracker.py` — aplikasi, menu CLI, pelatihan model, demo, dan server UI lokal.
- `ui_distraction_tracker.html` — antarmuka web.
- `student_productivity_distraction_dataset_20000.csv` — dataset yang dipakai aplikasi.
- `model_distraction_tracker.json` — model tersimpan.
- `aturan_pohon_distraction_tracker.txt` — aturan pohon keputusan.

## Menjalankan

Perlu Python 3.10 atau lebih baru. Aplikasi menggunakan pustaka standar Python, jadi tidak perlu memasang paket tambahan.

```powershell
python distraction_tracker.py
```

Perintah lain:

```powershell
python distraction_tracker.py info
python distraction_tracker.py demo
python distraction_tracker.py ui
python distraction_tracker.py train
```

Perintah `train` melatih ulang model dari file CSV default dan memperbarui file model serta aturan pohon.

## Catatan

UI dijalankan hanya pada komputer lokal (`127.0.0.1`). Dataset dan model disimpan di folder proyek yang sama dengan script.
