Letakkan SATU file model (.pt atau .onnx) di folder ini. Nama file bebas.
Aplikasi memakainya otomatis. Bila ada beberapa file, dipakai yang paling baru diubah.

Aplikasi hanya menghitung kelas ORANG (person). Model COCO seperti yolov8n.pt / yolov8s.pt / yolov8m.pt
sudah punya kelas "person" sehingga bisa langsung dipakai. Kelas lain (mobil, truk, dst.) diabaikan.
Untuk memakai GPU, pakai file .pt (file .onnx berjalan di CPU).
Cek kelas yang ada di model: klik dua kali cek_model.bat.
