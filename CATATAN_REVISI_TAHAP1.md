# Catatan Revisi Tahap 1 & Transisi Menuju Desain General-Purpose

Dokumen ini memenuhi **Prasyarat Bagian 2 Instruksi Proyek Tahap 2**: merangkum masukan diskusi kelas atas aplikasi Tahap 1, perubahan arsitektur dan antarmuka yang dilakukan agar aplikasi menjadi tool Process Mining **general-purpose** (ala Disco + PM4Py), serta bukti hasil uji ulang.

---

## 1. Masukan Diskusi Kelas (Evaluasi Tahap 1)

1. **Aplikasi terlalu terikat pada soal Tahap 1**: Pada versi sebelumnya, antarmuka GUI menampilkan tab `Exercise 11.7`, `Exercise 11.15 & 11.18`, `Exercise 11.22` beserta pertanyaan dan nama aktivitas spesifik BPIC17 (`O_Accepted`, `O_Refused`, `O_Cancelled`, `W_Assess Potential Fraud`) secara langsung, sehingga aplikasi terkesan hanya sebagai alat penjawab soal, bukan tool process mining umum seperti **Disco**.
2. **Kurangnya fitur eksplorasi proses umum**: Peta proses, dashboard KPI & statistik resource, serta filter global belum menjadi pengalaman utama ketika membuka dataset XES sembarang.
3. **Label & judul laporan masih menyebut BPIC17**: Judul laporan HTML dan beberapa teks pesan masih merujuk pada BPIC17 secara statis.

---

## 2. Perubahan yang Dilakukan

| Area | Kondisi Sebelumnya | Perbaikan General-Purpose yang Diterapkan | Lokasi Implementasi |
|---|---|---|---|
| **Penghapusan Tab Soal Khusus dari GUI** | Ada tab `Exercise 11.7`, `11.15 & 11.18`, `11.22` dengan pertanyaan & aktivitas BPIC17 terpasang di GUI. | Seluruh tab khusus soal/Tahap 1 **dihapus dari GUI utama** dan digantikan tab general-purpose **`Analisis Pola & Kinerja`** (dropdown aktivitas/lifecycle/atribut otomatis membaca isi event log yang dimuat — dapat menjawab pola *Contains*, *Endpoint*, *Rework & Same Resource*, *Eventually/Directly Follows*, dan *Perbandingan Durasi* pada dataset apa pun, termasuk BPIC17 maupun Sepsis!). | [gui/panel_patterns.py](file:///c:/Materi%20Semester%205/Data%20Mining/process_mining_app/gui/panel_patterns.py), [engine/patterns.py](file:///c:/Materi%20Semester%205/Data%20Mining/process_mining_app/engine/patterns.py), [gui/app.py](file:///c:/Materi%20Semester%205/Data%20Mining/process_mining_app/gui/app.py) |
| **Struktur Workspace ala Disco** | Dimulai dari teks polos `Dataset & Status`. | Tab utama langsung berfokus pada eksplorasi & penemuan proses umum: `Peta Proses`, `Model Proses (Petri Net)`, `Overview & Statistik`, `Varian`, `Case Explorer`, `Filter`, `Analisis Pola & Kinerja`, dan `Dataset & Status`. | [gui/app.py](file:///c:/Materi%20Semester%205/Data%20Mining/process_mining_app/gui/app.py) |
| **Dashboard Overview & Statistik** | Hanya kotak teks polos dan tabel aktivitas. | Dibangun dashboard dengan 6 kartu KPI, 3 grafik distribusi, serta tabel **Frekuensi Aktivitas** & **Frekuensi Resource**. | [gui/panel_overview.py](file:///c:/Materi%20Semester%205/Data%20Mining/process_mining_app/gui/panel_overview.py), [engine/overview.py](file:///c:/Materi%20Semester%205/Data%20Mining/process_mining_app/engine/overview.py) |
| **Peta Proses (DFG ala Disco)** | Hanya 2 mode tampilan dan ekspor SVG saja. | Diperluas menjadi **4 mode** (`Frekuensi Event`, `Frekuensi Case`, `Waktu Rata-rata`, `Waktu Median`), klik simpul aktivitas untuk inspeksi statistik & **filter cepat 1-klik**, serta **ekspor PNG & SVG**. | [gui/panel_map.py](file:///c:/Materi%20Semester%205/Data%20Mining/process_mining_app/gui/panel_map.py), [engine/dfg.py](file:///c:/Materi%20Semester%205/Data%20Mining/process_mining_app/engine/dfg.py), [engine/mapscene.py](file:///c:/Materi%20Semester%205/Data%20Mining/process_mining_app/engine/mapscene.py) |
| **Global Filter Indicator & Laporan Dinamis** | Status filter hanya di tab Filter; judul HTML statis BPIC17. | Ditambahkan badge filter aktif & tombol **Reset Filter** di toolbar atas; judul laporan HTML & pesan proses kini 100% dinamis mengikuti berkas aktif. | [gui/app.py](file:///c:/Materi%20Semester%205/Data%20Mining/process_mining_app/gui/app.py), [engine/report.py](file:///c:/Materi%20Semester%205/Data%20Mining/process_mining_app/engine/report.py) |

---

## 3. Bukti Uji Ulang (Komponen Tahap 1 Tetap Berfungsi + General-Purpose)

1. **Pengujian Otomatis (`pytest`)**:
   - Seluruh **80 unit test** lulus 100%, mencakup seluruh logika komponen Tahap 1 (`test_ex_11_7.py`, `test_ex_11_15_18.py`, `test_ex_11_22.py`), analisis pola general-purpose (`test_patterns.py`), perbandingan durasi (`test_fast_slow.py`), serta discovery & evaluasi PM4Py (`test_discovery.py`, `test_petrinet_scene.py`).
2. **Pembuktian di GUI dengan Dataset Umum (BPIC17 / Sepsis / CSV)**:
   - Seluruh fungsi analisis Tahap 1 (menghitung total case, cycle time, *contains*, *endpoint*, *rework complete + same resource*, dan *eventually follows*) tetap dapat dijalankan pada BPIC17 maupun dataset lain melalui tab general-purpose **`Overview & Statistik`** dan **`Analisis Pola & Kinerja`** tanpa satu pun aktivitas yang di-*hardcode*.
