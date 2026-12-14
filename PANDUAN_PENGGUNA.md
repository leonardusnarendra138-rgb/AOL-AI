# Panduan Pengguna dan Demo Fokusly

Fokusly adalah MVP untuk topik digital psychology: distraction. Aplikasi membaca pola kebiasaan belajar yang diisi pengguna dan menampilkan perkiraan paparan risiko beserta sinyal model yang berkontribusi. Tujuannya membantu diskusi dan refleksi, bukan mendiagnosis atau memberi nilai kepada mahasiswa.

## Memulai

1. Buka folder proyek di VS Code.
2. Pilih environment Python yang memiliki paket dari `requirements.txt`.
3. Buka terminal di folder proyek dan aktifkan environment tersebut.
4. Jalankan `python distraction_tracker.py`.
5. Browser lokal terbuka. Jika model belum ada, terminal melatihnya dari `student_productivity_distraction_dataset_20000.csv`.
6. Pilih **Cek Distraksi**, pilih satu profil demo atau isi nilai sendiri, lalu tekan **Analisis pola**.
7. Pilih **Lab AI** untuk menjelaskan proses training, metrik, confusion matrix, feature importance, dan pertimbangan etik.
8. Pilih **Sesi Fokus** untuk mendemonstrasikan timer serta daftar langkah belajar.
9. Hentikan server dengan `Ctrl+C` di terminal.

### Langkah pengujian manual

1. Pastikan beranda menampilkan jumlah baris data dan model utama.
2. Di **Cek Distraksi**, jalankan dua atau tiga profil demo yang berbeda. Catat perubahan risiko, probabilitas, dan kontribusi fitur.
3. Turunkan ambang pengingat sampai di bawah indeks yang tampil, lalu pastikan peringatan muncul. Naikkan lagi ambangnya dan pastikan peringatan menyesuaikan.
4. Di **Lab AI**, bandingkan tiga algoritma dan lihat confusion matrix untuk Logistic Regression.
5. Di **Sesi Fokus**, mulai timer, jeda, lanjutkan, lalu tambahkan dan centang satu tugas.
6. Hentikan server menggunakan `Ctrl+C`.

Untuk menguji lewat alamat lokal tetap tanpa membuka browser otomatis, jalankan `python distraction_tracker.py --no-browser --port 5050`, lalu kunjungi `http://127.0.0.1:5050`.

## Menjelaskan model saat presentasi

### Masalah dan solusi

Distraksi digital dapat mengganggu konsentrasi, tetapi tidak ada kolom target distraksi yang diamati langsung di dataset ini. Fokusly membuat definisi operasional yang dapat dijelaskan: `skor proxy = media sosial + YouTube + gaming + 0,35 × pemakaian HP − 0,35 × jam belajar`. Skor itu dibagi ke tiga tertile sebagai risiko rendah, sedang, dan tinggi. Ini adalah indikator paparan digital relatif, bukan kebenaran tentang gangguan perhatian seseorang.

### Data dan fitur

Data berisi kebiasaan belajar dan hasil akademik 20.000 baris. Model memakai sepuluh fitur kebiasaan. `student_id`, usia, gender, focus score, nilai akhir, dan `productivity_score` tidak dipakai sebagai fitur atau label. Fokusly tidak memakai focus score karena dataset tidak menunjukkan bahwa skor tersebut mengukur gangguan fokus aktual.

### Algoritma dan evaluasi

Kode melatih tiga algoritma dengan pembagian data yang sama: Decision Tree, Random Forest, dan Logistic Regression. Data uji dipisahkan sebelum model dilatih. Accuracy menghitung proporsi prediksi benar; macro-F1 dan balanced accuracy membantu menilai performa di setiap kelas, termasuk jika jumlah kelas berbeda.

Logistic Regression menjadi model utama karena memperoleh macro-F1 tertinggi pada data uji proxy. Aplikasi menampilkan fitur yang menguatkan atau menahan skor kelas prediksi berdasarkan kontribusi koefisien pada nilai input. Decision Tree dan Random Forest tetap dibandingkan. Aturan Decision Tree diekspor ke file teks agar strukturnya dapat dibahas terpisah.

### Makna indeks dan peringatan

Prediksi model menyediakan probabilitas untuk risiko rendah, sedang, dan tinggi. Indeks risiko 0–100 adalah ringkasan sederhana: probabilitas tinggi diberi bobot penuh dan probabilitas sedang setengah bobot. Jika indeks mencapai ambang pilihan pengguna, aplikasi menampilkan pengingat untuk mengamati kebiasaan atau mengambil jeda. Pengingat tersebut bukan diagnosis.

## Peta kode

- `distraction_tracker.py` — server Flask lokal, validasi input, pemuatan model, endpoint prediksi, dan kontribusi fitur.
- `train_model.py` — membaca dataset, membentuk label proxy, membagi data, melatih tiga algoritma, menghitung metrik, dan menyimpan artefak model serta laporan.
- `ui_distraction_tracker.html` — seluruh antarmuka responsif, visualisasi hasil, perbandingan model, kontrol threshold, timer, dan demo.
- `model_distraction_tracker.joblib` — pipeline Logistic Regression terlatih yang dipakai untuk inferensi.
- `model_distraction_tracker.json` — metadata dataset, definisi label, evaluasi, feature importance, dan profil demo.
- `aturan_pohon_distraction_tracker.txt` — model pohon pembanding dalam bentuk aturan teks.

## Pertimbangan etika dan batasan

- Label merupakan proxy paparan digital, bukan pengukuran gangguan distraksi langsung. Karena label diturunkan dari kebiasaan di dataset yang sama, metrik training/evaluasi mengukur seberapa baik algoritma mempelajari rubric itu; metrik tersebut bukan bukti prediksi dunia nyata.
- Hasil dapat salah, terutama untuk situasi individu yang berbeda dari data latih. Pengguna perlu menginterpretasikan hasil sebagai indikasi, bukan fakta mutlak.
- Data input prediksi tidak ditulis ke file atau disimpan sebagai riwayat. Server hanya mengikat `127.0.0.1`, sehingga tidak dibuka sebagai layanan jaringan.
- Atribut identitas, usia, gender, nilai akhir, dan produktivitas tidak dimasukkan sebagai fitur prediksi.
- Dataset perlu diperiksa sumber, lisensi, dan representativitasnya sebelum digunakan di luar demonstrasi kelas.

## Keterkaitan dengan assessment

MVP ini mendukung demonstrasi solusi aplikasi, penerapan dan perbandingan algoritma pembelajaran, komunikasi teknik AI, serta pembahasan etika. Form assessment juga meminta laporan proyek dan sekurang-kurangnya lima sitasi sumber terpercaya; sitasi tersebut tetap perlu dimasukkan ke laporan kelompok secara terpisah.
