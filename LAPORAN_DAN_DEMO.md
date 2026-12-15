# Templat Laporan Ringkas dan Naskah Demo

Isi bagian bertanda **[ISI]** setelah menjalankan aplikasi pada BPIC17 asli. Jangan menyalin angka dari tempat lain:
ambil dari tab **Ringkasan & Ekspor** (atau dari laporan HTML yang dibuat aplikasi).

## 1. Identitas

- Kelompok: **[ISI]** | Anggota dan NIM: **[ISI]**
- Dataset: BPI Challenge 2017 (4TU.ResearchData, https://data.4tu.nl/articles/dataset/BPI_Challenge_2017/12696884). Versi/berkas: **[ISI]**
- Lingkungan: Python **[ISI]**, PM4Py **[ISI]**, pandas **[ISI]** (lihat Bantuan > About)

## 2. Pemetaan soal ke fungsi aplikasi

| Soal | Fungsi mesin | Panel GUI |
|---|---|---|
| 11.7 A | `engine.ex_11_7.q_a` | Exercise 11.7 |
| 11.7 B | `engine.ex_11_7.q_b` + `overview.case_table` | Exercise 11.7 |
| 11.7 C | `engine.ex_11_7.q_c` | Exercise 11.7 |
| 11.7 D | `engine.ex_11_7.q_d` | Exercise 11.7 |
| 11.7 E | `engine.ex_11_7.q_e` | Exercise 11.7 |
| 11.15 | `engine.ex_11_15_18.q_11_15` | Exercise 11.15 & 11.18 |
| 11.18 | `engine.ex_11_15_18.q_11_18` | Exercise 11.15 & 11.18 |
| 11.22 | `engine.ex_11_22.q_11_22` | Exercise 11.22 |
| Section 7.3 (Offer ID) | `engine.ex_11_22.analyze_offer_level` | Exercise 11.22 (Dialog Offer ID) |
| Section 12 (Ex 11.10) | `engine.fast_slow.compare_fast_slow` | Filter & Statistik (Dialog Fast vs Slow) |

## 3. Definisi filter (ringkas; selengkapnya di README, bagian "Definisi")

- Level penghitungan: case. Cycle time dari seluruh event case (hari).
- C/D: memuat aktivitas; E: event terakhir; 11.15/11.18: hanya `lifecycle:transition = complete`; resource kosong
  tidak dianggap sama; 11.22: pasangan i < j, tidak harus bersebelahan, level case.
- Cara mengidentifikasi complete pada XES yang dipakai: **[ISI: sebutkan nilai lifecycle yang ditemukan pada
  W_Assess potential fraud, mis. schedule/start/complete/..., dari catatan di panel 11.15]**
- Nama aktivitas pada log: **[ISI]** (soal menulis "W_Assess Potential Fraud"; pencocokan tidak membedakan huruf besar/kecil)

## 4. Hasil pada BPIC17

| Kode | Jumlah case | Denominator | Persentase | Mean cycle time (hari) |
|---|---|---|---|---|
| 11.7 A | [ISI] | [ISI] | - | - |
| 11.7 B | [ISI] | [ISI] | - | [ISI] |
| 11.7 C | [ISI] | [ISI] | [ISI] | [ISI] |
| 11.7 D | [ISI] | [ISI] | [ISI] | [ISI] |
| 11.7 E | [ISI] | [ISI] | [ISI] | [ISI] |
| 11.15 | [ISI] | [ISI] | [ISI] | [ISI] |
| 11.18 | [ISI] | [ISI] | [ISI] | [ISI] |
| 11.22 | [ISI] | [ISI] | [ISI] | [ISI] |

## 5. Perbandingan dengan materi latihan

| Kode | Hasil aplikasi | Hasil di materi | Selisih | Penjelasan selisih (lifecycle/filter/urutan) |
|---|---|---|---|---|
| ... | [ISI] | [ISI] | [ISI] | [ISI] |

Jika ada selisih, periksa: (a) apakah materi menghitung semua lifecycle atau hanya complete, (b) apakah mean cycle time
dihitung dari log utuh, (c) apakah 11.7 E memakai event terakhir, (d) nama aktivitas/kapitalisasi.

## 6. Contoh bukti case

Sertakan screenshot rincian case (event bukti ditandai kuning) untuk: 11.15 **[ID case: ISI]**, 11.18 **[ID: ISI]**,
11.22 **[ID: ISI]** (sebutkan posisi pasangan Cancelled -> Accepted dan jumlah event di antaranya).

## 7. Pengujian unit

Jalankan `pytest` (69 tes lulus). Skenario tepi pada PDF dan berkas tesnya:

| Skenario | Berkas tes |
|---|---|
| O_Accepted dua kali -> dihitung satu case | `test_ex_11_7.py::test_c_accepted_dua_kali_dihitung_satu_case` |
| O_Cancelled di tengah -> bukan canceled | `test_ex_11_7.py::test_e_cancelled_di_tengah_bukan_canceled` |
| O_Refused dan O_Accepted -> lolos C dan D | `test_ex_11_7.py::test_case_refused_dan_accepted_lolos_c_dan_d` |
| Dijadwalkan dua kali, complete sekali -> tidak lolos 11.15 | `test_ex_11_15_18.py::test_dijadwalkan_dua_kali_complete_sekali_tidak_lolos` |
| Dua complete, resource berbeda -> 11.15 ya, 11.18 tidak | `test_ex_11_15_18.py::test_dua_complete_resource_berbeda_lolos_1115_bukan_1118` |
| Dua complete, resource sama -> keduanya | `test_ex_11_15_18.py::test_dua_complete_resource_sama_lolos_keduanya` |
| Resource kosong tidak dianggap sama | `test_ex_11_15_18.py::test_resource_kosong_tidak_dianggap_sama` |
| Cancelled -> lain -> Accepted lolos 11.22 | `test_ex_11_22.py::test_cancelled_lalu_aktivitas_lain_lalu_accepted_lolos_tidak_bersebelahan` |
| Accepted mendahului Cancelled -> tidak lolos | `test_ex_11_22.py::test_accepted_mendahului_cancelled_tanpa_accepted_sesudahnya_tidak_lolos` |
| Section 7.3: Analisis level Offer ID (multi-offer) | `test_ex_11_22.py::test_offer_level_dengan_kolom_offer` |
| Section 12: Fast vs Slow cases (< 45 hr vs >= 45 hr) | `test_fast_slow.py::test_fast_slow_partitioning` |

## 8. Temuan dan kendala

- **[ISI]** (contoh: waktu impor XES BPIC17 awal butuh waktu karena volume data, kapitalisasi aktivitas W_Assess Potential Fraud, penanganan resource kosong, dan pembuktian multi-offer pada 11.22).

## 9. Kontribusi anggota

| Anggota | Bagian yang dikerjakan | Tanggung Jawab / Dapat Menjelaskan |
|---|---|---|
| Anggota 1 | F01 Impor & Validasi XES, F02 Overview & Statistika Dasar | Struktur XES, validasi atribut wajib/opsional, metrik overview, frekuensi aktivitas |
| Anggota 2 | F03 Analisis Exercise 11.7 (A–E) & Cycle Time | Perhitungan mean cycle time penuh trace, perbedaan contains (C, D) vs endpoint (E) |
| Anggota 3 | F04 (11.15), F05 (11.18), F06 (11.22) & Section 7.3 | Filter lifecycle complete-only, same-resource non-kosong, eventually follows, level Offer ID |
| Anggota 4 | F07 Integrasi GUI, Case Explorer, Ekspor CSV/HTML, Section 12 | Antarmuka pengguna, navigasi trace bukti, fitur ekspor CSV/HTML, analisis Fast vs Slow |

---

# Naskah demo (maksimal 10 menit)

Latih sekali sebelum merekam. Impor BPIC17 lambat: mulai rekaman setelah file selesai dimuat, atau potong bagian itu.

| Waktu | Aksi | Yang diucapkan |
|---|---|---|
| 0:00-0:30 | Tampilkan jendela aplikasi | Perkenalan kelompok dan pembagian peran 4 anggota |
| 0:30-1:30 | Buka XES, tunjuk tab Dataset & Status lalu Overview | Jumlah case/event, atribut, mean cycle time (satuan hari) |
| 1:30-3:30 | Tab 11.7: jalankan, klik A sampai E | Aturan tiap butir; C dan D tidak eksklusif; E hanya event terakhir; buka satu case bukti |
| 3:30-5:00 | Tab 11.15 & 11.18: jalankan | Hanya lifecycle complete; tunjukkan catatan lifecycle; contoh case 11.15 lolos tetapi 11.18 tidak |
| 5:00-6:30 | Tab 11.22: jalankan & klik Analisis Offer ID | Jumlah, persentase, denominator; buka case bukti (Cancelled -> Accepted); tunjukkan dialog Analisis Offer ID (Section 7.3) |
| 6:30-7:30 | Tab Filter & Statistik: Fast vs Slow Cases | Tunjukkan visualisasi distribusi, lalu klik 'Analisis Fast vs Slow (< 45 hr)' (Example 11.10 - Section 12) |
| 7:30-8:30 | Case Explorer & Ringkasan & Ekspor | Keterlacakan case; jalankan 8 butir sekaligus, ekspor folder CSV dan buat laporan HTML |
| 8:30-9:30 | Terminal: `pytest` | Tunjukkan seluruh 69 unit test lulus (termasuk skenario tepi dari panduan proyek) |
| 9:30-10:00 | Penutup | Kesimpulan analisis BPIC17, kelengkapan fitur F01-F07, dan kesiapan demonstrasi |

## Checklist demonstrasi (Lampiran A PDF)

- [ ] Aplikasi dibuka tanpa modifikasi kode
- [ ] BPIC17 XES diimpor dan overview tampil
- [ ] 11.7 A dan B dapat dijawab
- [ ] 11.7 C, D, E menampilkan filter, jumlah, dan mean durasi
- [ ] 11.15 menampilkan case dengan dua complete occurrence
- [ ] 11.18 menampilkan same-resource evidence
- [ ] 11.22 menampilkan count, persentase, dan event ordering
- [ ] Analisis Offer ID (Section 7.3) dan Fast vs Slow cases (Section 12) dapat ditunjukkan
- [ ] Case Explorer dan ekspor CSV berfungsi
- [ ] Log sintetis untuk edge case dapat ditunjukkan (`pytest`)
- [ ] Seluruh anggota dapat menjelaskan bagian yang dikerjakan
