# Process Mining Analyzer (PM4Py Desktop — General-Purpose ala Disco)

Aplikasi desktop Process Mining berbasis **Python, PM4Py, dan Tkinter** yang bersifat **general-purpose** dan dapat digunakan untuk menganalisis berkas event log XES maupun CSV apa pun (misalnya Sepsis Cases, BPI Challenge 2017, Purchasing Log, atau log proses bisnis lainnya) tanpa ada nama aktivitas maupun angka jawaban yang ditanam langsung (*hard-coded*).

---

## Fitur Utama

| Tab | Fungsi |
|---|---|
| **Peta Proses** | Directly-Follows Graph (DFG) ala Disco dengan 4 mode (**Frekuensi Event**, **Frekuensi Case**, **Waktu Rata-rata**, **Waktu Median**), slider **Aktivitas** dan **Jalur**, filter *hanya lifecycle 'complete'*, klik simpul aktivitas untuk inspeksi & filter cepat, zoom/pan/pas layar, serta **Ekspor PNG & SVG**. |
| **Model Proses (Petri Net)** | Process Discovery & Evaluasi Kualitas Model berbasis PM4Py: menjalankan **Alpha Miner (default)** dan **Inductive Miner (`noise_threshold`)**, menampilkan visualisasi Petri net interaktif (*place*, *transition*, *silent transition* `τ`, *arc*, *initial/final marking* `●`/`◎`), arah `LR`/`TB`, zoom/pan/fit, ekspor **PNG/SVG**, pemeriksaan **Soundness** (`pm4py.check_soundness`), serta 4 dimensi kualitas model (**Fitness**, **Precision**, **Generalization**, **Simplicity**) lengkap dengan status `N/A` jika gagal. |
| **Overview & Statistik** | Dashboard kartu KPI (Total Case, Total Event, Aktivitas Unik, Resource Unik, Mean & Median Cycle Time), 3 grafik distribusi (case per bulan, durasi case, event per case), serta tabel **Frekuensi Aktivitas** dan **Frekuensi Resource**. |
| **Varian** | Daftar jalur trace unik beserta jumlah case, persentase, persentase kumulatif, jumlah langkah, mean/median durasi, rincian langkah, ekspor CSV, dan **filter langsung ke varian terpilih**. |
| **Case Explorer** | Daftar seluruh case yang dapat dicari/diurutkan, rincian urutan event lengkap, dan ekspor daftar case ke CSV. |
| **Filter** | Filter interaktif (rentang tanggal mulai, durasi, jumlah event, aktivitas *any/all/none*, N varian teratas). Status filter aktif dan tombol **Reset Filter** tersedia secara global di toolbar atas. |
| **Analisis Pola & Kinerja** | Alat analisis dinamis untuk dataset apa pun: **(1) Outcome & Endpoint** (*Contains* & *Endpoint* per aktivitas pilihan atau ringkasan semua aktivitas sekaligus), **(2) Rework & Resource** (pengulangan aktivitas + pengulangan oleh resource identik), **(3) Urutan Aktivitas** (*Eventually Follows* & *Directly Follows* + atribut grup opsional), serta **(4) Perbandingan Durasi Cepat vs Lambat** dengan ambang hari fleksibel. |
| **Dataset & Status** | Impor XES (`.xes` / `.xes.gz` via PM4Py) dan CSV (dialog pemetaan kolom otomatis), validasi atribut wajib & opsional, serta daftar seluruh atribut log. |

---

## Instalasi & Cara Menjalankan

Diuji untuk **Python 3.10 – 3.13** (`pm4py>=2.7`, `pandas>=2.2.3`, `numpy>=2.1`, `pillow>=10.0`, `pytest>=8.3`).

### Cara Tercepat (Windows)
Klik dua kali **`jalankan.bat`** (otomatis membuat `.venv`, memasang dependensi dari `requirements.txt`, dan membuka aplikasi).

### Cara Manual (Terminal)
```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt
python main.py
```

*(Pengguna Linux memerlukan paket sistem Tkinter: `sudo apt install python3-tk`).*

---

## Menjalankan Unit Test

```bash
pytest
```
Tersedia **80 unit test** mencakup log sintetis, skenario tepi, analisis pola general-purpose, discovery Alpha & Inductive Miner, penanganan tuple `check_soundness`, kegagalan metrik `N/A`, tata letak Petri net, serta ekspor PNG/SVG/CSV/HTML.

---

## Struktur Proyek

```
main.py                                 Titik masuk aplikasi desktop
requirements.txt                        Daftar dependensi Python
jalankan.bat / jalankan.sh              Peluncur satu klik
engine/                                 Mesin analisis & PM4Py (tanpa GUI; teruji unit)
  columns.py                            Nama kolom XES standar
  loader.py                             Impor XES via PM4Py & validasi atribut
  importer.py                           Impor CSV + pemetaan kolom
  overview.py                           Statistik overview, case table, frekuensi aktivitas & resource
  dfg.py, layout.py, mapscene.py        Peta proses DFG, penyederhanaan, ekspor SVG/PNG
  discovery.py                          Alpha & Inductive Miner, Soundness, 4 Kualitas PM4Py
  petrinet_scene.py                     Tata letak Petri net, marking, silent τ, ekspor SVG/PNG
  patterns.py                           Analisis pola general-purpose (Contains, Endpoint, Rework, Sequence)
  variants.py, filters.py, stats.py     Varian, filter ala Disco, grafik statistik
  fast_slow.py                          Perbandingan kasus cepat vs lambat (ambang fleksibel)
  results.py, matching.py               Struktur hasil & pencocokan bukti trace
  ex_11_7.py, ex_11_15_18.py, ex_11_22.py  Komponen fungsi analisis case-level (teruji unit)
  export.py, report.py                  Ekspor CSV & laporan HTML general-purpose
gui/                                    Antarmuka desktop Tkinter
  app.py                                Jendela utama, global filter bar, integrasi seluruh tab
  panel_map.py                          Tab Peta Proses ala Disco
  panel_discovery.py                    Tab Model Proses (Petri Net) & Evaluasi PM4Py
  panel_overview.py                     Tab Overview & Statistik (KPI, grafik, aktivitas/resource)
  panel_variants.py, panel_filter.py    Tab Varian & Filter
  panel_patterns.py                     Tab Analisis Pola & Kinerja (general-purpose)
  widgets.py, worker.py, charts.py      Komponen tabel, thread background, grafik
tests/                                  80 unit test
docs/
  CATATAN_REVISI_TAHAP1.md              Catatan masukan kelas & perbaikan menjadi tool general-purpose
  LAPORAN_DAN_DEMO_TAHAP2.md            Panduan eksperimen Sepsis Log & naskah demo YouTube Tahap 2
```
