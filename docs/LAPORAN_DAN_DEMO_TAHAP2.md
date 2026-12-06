# Panduan Eksperimen, Laporan, & Naskah Demo YouTube — Tahap 2

Studi kasus: **Exercise 11.10 (FBPM — Dumas dkk.)** menggunakan dataset **Sepsis Cases — Event Log**.

---

## 1. Sumber Dataset Sepsis Cases (Wajib)

- **4TU.ResearchData**: https://data.4tu.nl/articles/dataset/Sepsis_Cases_-_Event_Log/12707639
- **Tautan singkat pada Exercise 11.10**: http://tinyurl.com/SepsisLog
- Berkas `Sepsis Cases - Event Log.xes.gz` dapat langsung dibuka di aplikasi (tanpa perlu diekstrak, atau boleh didekompresi menjadi `.xes` terlebih dahulu).

---

## 2. Protokol Eksperimen (Isi Bagian `[ISI]` Setelah Menjalankan di Aplikasi)

Gunakan **log yang sama**, **urutan event yang sama**, dan **preprocessing yang sama** untuk kedua algoritma pada tab **Model Proses (Petri Net)**:

- **Versi Python**: `[ISI dari menu Bantuan > About]`
- **Versi PM4Py**: `[ISI dari menu Bantuan > About / panel Metadata]`
- **Versi pandas**: `[ISI dari menu Bantuan > About]`
- **Cakupan Log yang Dievaluasi**: `[Seluruh Sepsis Log: ... case, ... event, ... aktivitas]` *(jika memakai subset berbasis case karena kendala waktu/memori, jelaskan kendalanya dan pastikan subset identik pada kedua algoritma)*
- **Konfigurasi Preprocessing**: `[Semua event / Hanya lifecycle 'complete']`

### Tabel Hasil Eksperimen Sepsis Log

| Aspek / Metrik | Alpha Miner (`mode=default`) | Inductive Miner (`noise_threshold=0.0`) |
|---|---|---|
| Jumlah Case Dievaluasi | `[ISI]` | `[ISI]` |
| Jumlah Event Dievaluasi | `[ISI]` | `[ISI]` |
| Waktu Discovery (detik, tanpa impor/render) | `[ISI]` | `[ISI]` |
| Jumlah Place / Transition / Silent `τ` / Arc | `[ISI]` | `[ISI]` |
| **Correctness · Soundness** (`check_soundness`) | `[Sound / Not Sound / N/A]` | `[Sound / Not Sound / N/A]` |
| **Fitness** (`fitness_token_based_replay` → `log_fitness`) | `[ISI]` | `[ISI]` |
| **Precision** (`precision_token_based_replay`) | `[ISI]` | `[ISI]` |
| **Generalization** (`generalization_tbr`) | `[ISI]` | `[ISI]` |
| **Simplicity** (`simplicity_petri_net`) | `[ISI]` | `[ISI]` |

*(Catatan: nilai di atas dapat langsung diekspor ke CSV atau HTML lewat tombol **Ekspor Metrik Model (CSV)** dan **Buat Laporan Model (HTML)** di tab `Model Proses (Petri Net)`).*

---

## 3. Panduan Interpretasi Hasil (Untuk Penjelasan On-Camera)

1. **Soundness**:
   - **Sound** berarti Petri net adalah *workflow net* yang valid, bebas dari *dead task* dan *deadlock*, serta setiap *place* dapat dicapai menuju *final marking*.
   - **Not Sound** (sering terjadi pada Alpha Miner untuk log kompleks seperti Sepsis karena *noise*, *skip*, dan *loop*) berarti ada anomali struktur (misalnya bukan workflow net yang utuh, ada *uncovered place* atau transisi mati).
2. **Fitness**: Seberapa baik model mampu memutar ulang (*replay*) seluruh trace kejadian pada event log. Nilai mendekati `1.0` berarti hampir semua perilaku log dapat direproduksi oleh model.
3. **Precision**: Seberapa ketat model membatasi perilaku di luar log. Nilai rendah (mendekati `0.0`) menandakan model terlalu longgar (*underfitting* / *flower-like*), sedangkan nilai tinggi berarti perilaku ekstra di luar log dibatasi.
4. **Generalization**: Seberapa baik model menggeneralisasi pola proses agar tidak hanya menghafal log (*overfitting*), diukur dari frekuensi elemen model yang dilalui ulang selama *replay*.
5. **Simplicity**: Mengukur keringkasan struktur Petri net berdasarkan rasio *arc* terhadap *node*. Model dengan banyak *silent transition* (`τ`) dan cabang tambahan cenderung memiliki simplicity lebih rendah dibanding model yang sangat ringkas.

---

## 4. Naskah & Urutan Demonstrasi Video YouTube (On-Camera)

> [!IMPORTANT]
> **Ketentuan Pengumpulan Video (Halaman 2–3 PDF)**:
> - Unggah ke YouTube (**Public** atau **Unlisted**, bukan Private), lalu kumpulkan URL via Kulon.
> - **Deskripsi YouTube** wajib mencantumkan: **Nama Lengkap & NIM seluruh anggota** + **URL Repositori (mis. GitHub)** yang dapat diakses dosen.
> - **Wajib On-Camera**: Wajah seluruh 4 anggota terlihat jelas, pakaian rapi dan sopan, setiap anggota berbicara langsung saat menjelaskan bagiannya di atas rekaman aplikasi berjalan (bukan slide/screenshot statis).

### Urutan Wajib Demonstrasi (Sesuai Halaman 3 PDF)

| Bagian | Anggota | Aksi di Aplikasi | Poin yang Dijelaskan |
|---|---|---|---|
| **1. Revisi Tahap 1 & Desain General-Purpose** | **Anggota 1** | Buka aplikasi (muat BPIC17 atau Sepsis), tunjukkan tampilan beranda `Peta Proses` (4 mode ala Disco), `Overview & Statistik` (KPI & grafik), global filter bar, serta tab **`Analisis Pola & Kinerja`** (*Outcome & Endpoint*, *Rework & Resource*, *Urutan Aktivitas*). | Perkenalan kelompok; penjelasan perbaikan sesuai masukan kelas (menghapus tab soal statis dan mengubahnya menjadi tool general-purpose ala Disco yang seluruh aktivitasnya dinamis dari log), serta membuktikan fitur analisis kasus Tahap 1 tetap berfungsi lewat komponen general-purpose. |
| **2. Impor Sepsis Log & Eksplorasi Awal** | **Anggota 2** | Klik `Buka event log (XES / CSV)...` → muat **Sepsis Cases** (`Sepsis Cases - Event Log.xes.gz`). Tunjukkan tab `Dataset & Status`, `Overview & Statistik`, dan `Peta Proses` / `Varian`. | Menunjukkan jumlah case, event, aktivitas, atribut kunci, rentang waktu, konfigurasi preprocessing yang dipakai, dan eksplorasi awal proses Sepsis. |
| **3. Discovery Alpha Miner & Evaluasi** | **Anggota 3** | Buka tab `Model Proses (Petri Net)` → pilih **Alpha Miner (default)** → klik `Jalankan Discovery & Evaluasi`. Perbesar / klik `Pas layar`, tunjukkan *place*, *transition*, *arc*, *initial/final marking*, status **Soundness**, dan **4 metrik kualitas**. | Menjelaskan hasil Petri net Alpha Miner, waktu discovery, versi PM4Py, makna hasil Soundness (dan diagnostiknya bila Not Sound), serta interpretasi nilai Fitness, Precision, Generalization, dan Simplicity. |
| **4. Discovery Inductive Miner & Evaluasi** | **Anggota 4** | Masih di tab `Model Proses (Petri Net)` pada **log yang sama**, pilih **Inductive Miner (`noise_threshold=0.0`)** → klik `Jalankan Discovery & Evaluasi`. Tunjukkan Petri net (termasuk *silent transition* `τ`), ekspor PNG/SVG atau laporan HTML, serta tampilkan `pytest` singkat di terminal. | Menjelaskan model Inductive Miner, perbedaan struktur (adanya silent `τ`, jaminan *soundness*), makna keempat metrik kualitasnya, perbandingan ringkas karakteristik hasil kedua model, dan penutup. |

---

## 5. Checklist Kesiapan Pengumpulan

- [ ] Seluruh fitur F08–F12 berjalan lancar dari GUI pada Sepsis Log tanpa angka hard-coded.
- [ ] Video menampilkan wajah ke-4 anggota secara jelas (on-camera) dengan pakaian rapi & sopan.
- [ ] Rekaman menampilkan aplikasi desktop berjalan langsung (bukan slide/gambar statis).
- [ ] Urutan demo 1–5 pada Halaman 3 PDF terpenuhi semua.
- [ ] Repositori GitHub berisi source code terbaru, `requirements.txt`, `README.md`, `docs/CATATAN_REVISI_TAHAP1.md`, serta mudah diakses dosen.
- [ ] Deskripsi video YouTube mencantumkan Nama + NIM 4 anggota dan URL repositori.
- [ ] URL YouTube (Public/Unlisted) dikumpulkan melalui Kulon sebelum tenggat.
