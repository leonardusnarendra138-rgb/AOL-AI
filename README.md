# Fokusly — Distraction Awareness Studio

Fokusly adalah MVP aplikasi edukasi untuk membantu mahasiswa mengenali paparan kebiasaan digital yang berpotensi mengganggu sesi belajar. Aplikasi melatih beberapa model dari dataset yang disediakan, memperkirakan risiko proxy tiga tingkat, menjelaskan sinyal model, dan menyediakan timer sesi fokus.

## Jalankan aplikasi

Gunakan Python 3.11 atau lebih baru. Di Windows, buat environment proyek dan pasang dependensinya:

```powershell
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python distraction_tracker.py
```

Browser terbuka otomatis. Aplikasi hanya mendengarkan koneksi lokal `127.0.0.1`. Tekan `Ctrl+C` pada terminal untuk menghentikannya.

Jika memakai Anaconda/Miniconda:

```powershell
conda create -n fokusly python=3.14 flask scikit-learn joblib numpy
conda activate fokusly
python distraction_tracker.py
```

Saat model belum tersedia, aplikasi melatihnya dari CSV pada peluncuran pertama. Untuk melatih ulang secara manual setelah mengganti dataset:

```powershell
python train_model.py
```

## Pengujian manual

1. Jalankan `python distraction_tracker.py` dan pastikan dashboard terbuka serta menampilkan dataset 20.000 baris.
2. Buka **Cek Distraksi**, pilih profil demo yang berbeda, dan tekan **Analisis pola**. Pastikan indeks, probabilitas kelas, peringatan, dan alasan model tampil.
3. Geser ambang pengingat. Peringatan seharusnya berubah saat skor melewati ambang pilihan.
4. Buka **Lab AI**. Periksa tabel tiga algoritma, confusion matrix model utama, dan catatan bahwa skor mengukur label proxy.
5. Buka **Sesi Fokus**, pilih timer 5 menit, lalu mulai/jeda. Coba tambah dan centang tugas.
6. Hentikan server dengan `Ctrl+C` di terminal.

Untuk menjalankan server tanpa membuka browser otomatis (misalnya saat pengujian manual):

```powershell
python distraction_tracker.py --no-browser --port 5050
```

Buka `http://127.0.0.1:5050` di browser.

## Cara kerja AI

- Dataset tidak memiliki label gangguan fokus yang diamati langsung. Karena itu proyek mendefinisikan skor proxy secara terbuka: media sosial + YouTube + gaming + 0,35 × pemakaian HP − 0,35 × jam belajar. Tiga kelas dibentuk dari tertile skor tersebut. Ini mengukur paparan digital relatif, bukan gangguan fokus aktual.
- Sepuluh kebiasaan yang tersedia saat prediksi adalah jam belajar, tidur, pemakaian HP, media sosial, YouTube, gaming, jumlah jeda, tingkat stres, olahraga, dan persentase kehadiran.
- Data dibagi secara stratified menjadi 80% data latih dan 20% data uji dengan random seed 42.
- Decision Tree, Random Forest, dan Logistic Regression dibandingkan memakai accuracy, macro-F1, dan balanced accuracy. Logistic Regression dipakai untuk hasil utama karena memperoleh skor uji terbaik; kontribusi koefisien fitur ditampilkan sebagai penjelasan.
- `focus_score`, identitas, usia, gender, nilai akhir, dan `productivity_score` tidak menjadi fitur maupun label. Indeks risiko merupakan ringkasan probabilitas kelas: `100 × (P(risiko tinggi) + 0,5 × P(risiko sedang))`. Pengguna dapat mengubah ambang pengingat di halaman analisis.

Baca [Panduan Pengguna dan Demo](PANDUAN_PENGGUNA.md) untuk penjelasan presentasi, batasan model, dan pertimbangan etik.
