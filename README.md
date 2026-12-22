# SI-PANESA: Hutan Kampus Visitor Counter

Aplikasi Windows untuk **menghitung pengunjung hutan kampus yang masuk dan keluar secara otomatis dari video**,
lalu menampilkannya sebagai dashboard, grafik per interval waktu, dan riwayat yang dapat diekspor.

> Proyek UAS Kecerdasan Artificial Dan Big Data Teknik Elektro, [UNIVERSITAS NEGERI SURABAYA], [2026].

![Dashboard](docs/dashboard.png)

## Fitur

- Deteksi dan penghitungan **orang masuk dan keluar** memakai garis virtual yang bisa digeser di atas video.
- Sumber video: **file video, webcam, dan CCTV** (RTSP, HLS/m3u8, MJPEG, snapshot JPG, RTMP, YouTube live).
- **Dashboard**: jumlah masuk, keluar, perkiraan di dalam, status kepadatan, serta grafik per jam yang bisa di-zoom hingga interval 1 menit.
- **Riwayat**: rekap dan log per rentang tanggal, dengan ekspor **CSV, Excel, dan SQL yang dipisah per video**.
- Otomatis memakai **GPU NVIDIA** bila tersedia, dan tetap berjalan di CPU bila tidak ada.
- Data tersimpan lokal di **SQLite**, tanpa server.

| Proses Video | Riwayat |
|---|---|
| ![Proses Video](docs/proses-video.png) | ![Riwayat](docs/riwayat.png) |

## Teknologi

| Bagian | Teknologi |
|---|---|
| Deteksi objek | YOLOv8 (Ultralytics) |
| Pelacakan | ByteTrack |
| Video | OpenCV (FFmpeg) |
| Tampilan | PySide6 (Qt), pyqtgraph |
| Database | SQLite, pandas |
| Akselerasi | PyTorch (CUDA) |

## Cara kerja

```
Video / CCTV -> YOLOv8 (deteksi orang) -> ByteTrack (ID tetap)
             -> garis virtual (masuk / keluar) -> SQLite -> Dashboard & Riwayat
```

1. **Deteksi**: YOLOv8 menemukan orang di tiap frame (ambang keyakinan bawaan 0.40).
2. **Pelacakan**: ByteTrack memberi ID tetap pada tiap orang antar frame.
3. **Penghitungan**: orang dihitung saat **titik kakinya** (tengah-bawah kotak) melewati garis virtual. Arah searah panah dihitung *masuk*, sebaliknya *keluar*.
4. **Anti hitungan ganda**: zona mati 4 piksel di sekitar garis dan satu ID hanya dihitung sekali.
5. **Penyimpanan**: tiap penyeberangan dicatat ke SQLite bersama waktu, arah, dan sesi video.

## Instalasi

**Syarat:** Windows, **Python 3.11 atau 3.12** (centang *Add python.exe to PATH*), koneksi internet untuk setup pertama.

1. Unduh atau *clone* repo ini, lalu **extract** bila berupa zip.
2. Klik dua kali **`setup_pertama_kali.bat`** (sekali saja, 10 sampai 30 menit). Skrip ini otomatis:
   - mendeteksi GPU NVIDIA dan versi CUDA dari driver,
   - memasang PyTorch yang sesuai dan mengujinya dengan komputasi nyata,
   - memasang pustaka lain dari `requirements.txt`.
3. Klik dua kali **`jalankan.bat`**.

Cek status GPU kapan saja dengan `cek_gpu.bat`.

### Atau pakai installer
Unduh `HutanKampusVisitor_Setup.exe` dari halaman **[Releases](../../releases)** lalu pasang seperti aplikasi biasa
(tidak perlu Python dan tidak butuh hak administrator).

## Cara pakai

1. Buka halaman **Proses Video**, pilih sumber (File, Webcam, atau CCTV).
2. **Geser dua titik** pada garis di atas video ke pintu masuk atau jalur setapak. Bila arah terbalik, nyalakan *Balik Arah Masuk/Keluar*.
3. Tekan **Mulai**. Kotak dan ID tampil di video, hitungan naik di kartu bawah.
4. Buka **Dashboard** untuk grafik dan rekap. **Scroll mouse** untuk zoom interval (60, 30, 15, 10, 5, 2, 1 menit).
5. Buka **Riwayat** untuk melihat log, **mengekspor** data, atau **menghapus** data per sesi / rentang tanggal.

### Jenis link CCTV yang didukung

| Jenis | Contoh |
|---|---|
| RTSP | `rtsp://user:pass@192.168.1.10:554/stream` |
| HLS | `https://contoh.com/live/index.m3u8` |
| MJPEG (ESP32-CAM, IP Webcam) | `http://192.168.1.20:8080/video` |
| Snapshot JPG | `http://192.168.1.30/snapshot.jpg` |
| RTMP / UDP / RTP / SRT | `rtmp://server/live/cam1` |
| YouTube live / halaman web | `https://www.youtube.com/watch?v=...` (memerlukan `yt-dlp`, dipasang otomatis) |
| Tanpa awalan | `192.168.1.10:554/stream` |
| Webcam USB | `0`, `1`, `2` |

Bila koneksi putus, aplikasi menyambung ulang otomatis.

### Ekspor per video
Setiap video (sesi) diekspor **terpisah** agar datanya tidak bercampur:

- **CSV**: satu file per video, ditambah `rekap_per_video.csv`.
- **Excel**: satu file dengan satu sheet per video, ditambah sheet `Rekap`.
- **SQL**: satu file `.sql` per video, dapat diimpor dengan `sqlite3 database.db < file.sql`.

Username dan password pada link CCTV otomatis dihapus dari file ekspor.

> Catatan: jam pada data adalah **jam saat video diproses**, bukan jam di dalam rekaman.

## Pengaturan (`config.json`)

| Kunci | Fungsi |
|---|---|
| `conf` | Batas keyakinan deteksi (bawaan 0.40). Naikkan bila banyak salah deteksi, turunkan bila banyak orang terlewat |
| `imgsz` | Ukuran input model (bawaan 640) |
| `frame_skip` | Proses tiap N frame (naikkan bila komputer lambat) |
| `gate` | Nama lokasi yang tersimpan di database |
| `kepadatan_batas` | Batas status kepadatan `[Sedang, Ramai]` (bawaan `[40, 100]`) |
| `app_name`, `app_subtitle` | Nama yang tampil di aplikasi |

Ubah pengaturan lalu jalankan ulang aplikasi. Logo dan font ada di `assets/` dan bisa diganti tanpa mengubah kode.

## Model

Model berada di folder `models/` (format `.pt`; file `.onnx` selalu berjalan di CPU). Model harus memiliki kelas **person**.
Cek kelas dengan `cek_model.bat`.

- Model yang dipakai: **best.pt** (YOLOv8s, fine-tuning dari bobot pralatih `yolov8s.pt`)
- Notebook pelatihan: [`notebooks/`](notebooks/), dikembangkan dengan mengacu pada [notebook Kaggle ini](https://www.kaggle.com/code/sreesphere/people-detection-and-tracking-yolov8-bytetrack)
- Dataset: **[Caltech Pedestrian Dataset](https://www.kaggle.com/datasets/kalvinquackenbush/caltechpedestriandataset)**, satu kelas: `person`

### Data

Dataset asli Caltech (video `.seq` dan anotasi `.vbb`) dikonversi ke format YOLO:

| Bagian | Set Caltech | Pengambilan frame | Jumlah gambar |
|---|---|---|---|
| Train | set00 sampai set04 | setiap 10 frame | [..] |
| Validasi | set05 | setiap 30 frame | [..] |
| Uji | set06 sampai set10 | setiap 30 frame | 4.088 |

- Total gambar hasil konversi: 15.398.
- Hanya anotasi kelas `person` dengan tinggi kotak minimal 30 piksel yang dipakai.
- Pembagian mengikuti pembagian resmi Caltech per set, sehingga data uji berasal dari rekaman yang berbeda dari data latih.

### Pengaturan pelatihan

| Parameter | Nilai |
|---|---|
| Model dasar | YOLOv8s (pralatih) |
| Epoch | 30 (`best.pt` = epoch 14, mAP@0.5:0.95 tertinggi) |
| Ukuran gambar | 640 |
| Batch size | 16 |
| Optimizer | auto (Ultralytics), learning rate awal 0.01 |
| Augmentasi | mosaic, flip horizontal 0.5, HSV, scale 0.5 |
| Presisi campuran (AMP) | aktif |

### Evaluasi model deteksi

| Metrik | Data validasi (epoch 14) | Data uji (4.088 gambar, 3.716 objek) |
|---|---|---|
| Precision | 0.780 | 0.647 |
| Recall | 0.440 | 0.458 |
| mAP@0.5 | 0.519 | 0.505 |
| mAP@0.5:0.95 | 0.266 | 0.233 |
| F1 maksimum | - | 0.53 (confidence 0.20) |

Data validasi diambil dari `results.csv` pada epoch terbaik. Data uji dari `yolo detect val ... split=test` memakai `best.pt`.

| Grafik pelatihan | Kurva Precision-Recall |
|---|---|
| ![Hasil pelatihan](docs/results.png) | ![Kurva PR](docs/BoxPR_curve.png) |

| Confusion matrix | Contoh prediksi |
|---|---|
| ![Confusion matrix](docs/confusion_matrix_normalized.png) | ![Contoh prediksi](docs/val_batch0_pred.jpg) |

> Catatan: metrik validasi mencapai puncak di epoch 14 lalu menurun hingga epoch 30, sehingga `best.pt`
> diambil dari epoch 14. Evaluasi di atas mengukur **kemampuan model mendeteksi orang pada dataset**, bukan akurasi
> penghitungan masuk/keluar di lokasi hutan kampus, yang dibahas pada bagian berikut.
> Ambang `conf` bawaan aplikasi (0.40) dapat disesuaikan di `config.json`; pada data uji F1 terbaik dicapai di sekitar 0.20.

## Hasil dan akurasi

| Video uji | Hitung manual (masuk / keluar) | Hasil aplikasi (masuk / keluar) | Kesalahan |
|---|---|---|---|
| [Video 1] | [..] / [..] | [..] / [..] | [..] % |
| [Video 2] | [..] / [..] | [..] / [..] | [..] % |

## Keterbatasan

- Orang yang **tertutup pohon** atau objek lain dapat terlewat.
- Orang yang **berdempetan** dapat terdeteksi sebagai satu.
- **ID berganti** (ID switch) pada pelacakan dapat menyebabkan selisih hitungan.
- *Perkiraan di dalam* (masuk dikurangi keluar) mengakumulasi kesalahan hitung seiring waktu.
- Akurasi bergantung pada posisi dan kualitas kamera: letakkan agak tinggi, menghadap jalur, dengan garis tegak lurus arah jalan.

## Struktur proyek

```
main.py                titik masuk aplikasi
setup_pertama_kali.bat setup otomatis (venv, PyTorch, pustaka)
setup_gpu.py           deteksi GPU dan pemilihan versi CUDA
jalankan.bat           menjalankan aplikasi
config.json            pengaturan
core/                  detector, counter, video_thread, binning, config
database/db.py         SQLite dan query
ui/                    main_window, page_dashboard, page_video, page_history, charts, widgets, theme
models/                model YOLO (.pt)
notebooks/             notebook pelatihan model
assets/                logo, ikon, font
tests/                 pengujian
build_exe.bat          membuat .exe (PyInstaller)
installer.iss          skrip installer (Inno Setup)
```

## Membuat .exe dan installer (opsional)

1. Jalankan `build_exe.bat` di folder proyek (hasil: `dist\HutanKampusVisitor\`).
2. Buka `installer.iss` dengan **Inno Setup**, tekan `Ctrl+F9`.
3. Installer ada di `Output\HutanKampusVisitor_Setup.exe`.

Paket yang memuat PyTorch berukuran beberapa GB. Untuk komputer sendiri, cukup gunakan `jalankan.bat`.

## Pengujian

```
python tests/test_core.py
python tests/test_setup_gpu.py
```

## Referensi

- Dataset: [Caltech Pedestrian Dataset (Kaggle, kalvinquackenbush)](https://www.kaggle.com/datasets/kalvinquackenbush/caltechpedestriandataset)
- Acuan pelatihan: [People Detection and Tracking: YOLOv8 + ByteTrack (Kaggle, sreesphere)](https://www.kaggle.com/code/sreesphere/people-detection-and-tracking-yolov8-bytetrack)
- P. Dollár, C. Wojek, B. Schiele, P. Perona, *Pedestrian Detection: A Benchmark*, CVPR 2009.
- [Ultralytics YOLOv8](https://github.com/ultralytics/ultralytics)

## Lisensi dan atribusi

Proyek ini memakai [Ultralytics YOLOv8](https://github.com/ultralytics/ultralytics) yang berlisensi **AGPL-3.0**.
Lisensi proyek ini: **[AGPL-3.0 / sesuaikan]**.

Dataset pelatihan dan notebook acuan memiliki ketentuan lisensi masing-masing (lihat halaman Kaggle pada bagian Referensi).
Periksa ketentuan tersebut sebelum dipakai di luar keperluan akademik.

Font Outfit, Plus Jakarta Sans, dan DM Mono berlisensi SIL OFL (lihat `assets/fonts/`).

## Penulis

**[Hamiz Haikal Firdaus ; Ryan Dwi Suryana ; Andhira Filza Taruna]**, [Program Studi Teknik Elektro], [Universitas Negeri Surabaya]
Pembimbing: [Ir. Pradini Puspitaningayu, S.T., M.T., Ph.D..]
