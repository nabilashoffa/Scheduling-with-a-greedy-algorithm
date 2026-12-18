# Smart Academic Scheduler

Aplikasi web manajemen penjadwalan akademik berbasis **Graph Coloring** menggunakan algoritma **Greedy Welsh–Powell** yang dibangun dengan **Python, Streamlit, Pandas, NetworkX, Plotly, dan SQLite**.

Dikembangkan untuk proyek akademik (Mini Project EAS) guna menangani skenario nyata di perguruan tinggi: mahasiswa lintas angkatan, lintas semester, mengulang mata kuliah (*retake*), pemisahan jadwal kuliah dan ujian, pengaduan mahasiswa, serta revisi jadwal minimal (*Smart Rescheduling*).

---

## Fitur Utama

1. **Autentikasi & Hak Akses Berbasis Peran (RBAC)**
   - **Admin Akademik**: Akses penuh ke dashboard, manajemen data, graf konflik, simulasi algoritma, pembuatan & publikasi jadwal, pengaduan, dan *Smart Rescheduling*.
   - **Mahasiswa**: Akses terisolasi hanya pada profil pribadi, KRS pribadi, jadwal kuliah & ujian pribadi, serta pengajuan dan pemantauan pengaduan.
2. **Dashboard Admin Akademik**: Statistik aktual dari database SQLite (total mahasiswa, mata kuliah, KRS, sisi konflik, slot terpakai, status publikasi, dan rekap pengaduan) dilengkapi grafik interaktif Plotly.
3. **Manajemen Data Akademik (CRUD)**: Mahasiswa, Mata Kuliah (mendukung pengambilan lintas semester sesuai KRS aktual), KRS / Enrollment (`course` vs `exam`, `regular` vs `retake`), dan Slot Waktu.
4. **Unggah CSV & Validasi Menyeluruh**: Pratinjau data sebelum impor serta validasi kolom wajib, ID kosong, duplikasi, kategori tidak valid, referensi asing yang hilang, dan format waktu.
5. **Graf Konflik (NetworkX + Plotly)**: Graf konflik terpisah untuk **Kuliah (`course`)** dan **Ujian (`exam`)** agar aktivitas kuliah dan ujian tidak saling menimbulkan konflik semu.
6. **Algoritma Welsh–Powell Manual**: Implementasi manual pengurutan derajat menurun, pemecah seri deterministik berdasarkan `course_id`, pewarnaan terkecil bebas konflik, serta validasi pasca-pewarnaan.
7. **Simulasi Interaktif Langkah demi Langkah**: Kontrol *Reset*, *Sebelumnya*, *Berikutnya*, dan *Jalankan Semua* berbasis data eksekusi aktual algoritma.
8. **Pembuatan, Tampilan Multi-Sudut Pandang & Publikasi Jadwal**: Tampilan keseluruhan, matriks timetable (Hari × Jam), per mahasiswa, per angkatan, dan per mata kuliah.
9. **Sistem Pengaduan & Verifikasi Otomatis**: Pengaduan mahasiswa tidak otomatis dianggap valid, melainkan diverifikasi terhadap data mahasiswa, KRS aktual, dan jadwal.
10. **Smart Rescheduling (Revisi Inkremental) & Riwayat Revisi**: Prosedur revisi terpisah dari Welsh–Powell awal yang memprioritaskan minimalisasi perubahan pada mata kuliah tidak terdampak, menampilkan perbandingan sebelum–sesudah, dan mewajibkan persetujuan Admin sebelum dipublikasikan.
11. **Ekspor CSV**: Unduhan CSV untuk jadwal keseluruhan, jadwal mahasiswa, laporan konflik, laporan pengaduan, dan riwayat revisi.

> **Catatan Algoritmik:** Algoritma *Greedy* Welsh–Powell menjamin pewarnaan graf yang valid (bebas bentrok antar simpul bertetangga), namun tidak selalu menjamin jumlah warna/slot minimum global (*chromatic number*) pada semua graf umum. Untuk revisi pasca-publikasi, modul *Smart Rescheduling* menggunakan prosedur inkremental terpisah agar penugasan mata kuliah lain yang tidak terdampak tetap dipertahankan semaksimal mungkin.

---

## Akun Demo

Untuk keperluan pengujian dan presentasi (dapat dikonfigurasi ulang melalui environment variables `SCHEDULER_DEMO_ADMIN_USER`, `SCHEDULER_DEMO_ADMIN_PASS`, dan `SCHEDULER_DEMO_STUDENT_PASS`):

| Peran | Username / NIM | Kata Sandi Demo |
| :--- | :--- | :--- |
| **Admin Akademik** | `admin` | `admin123` |
| **Mahasiswa (Reguler Sem. 2)** | `MHS001` | `MHS001` atau `mahasiswa123` |
| **Mahasiswa (Retake Lintas Sem.)** | `MHS005` | `MHS005` atau `mahasiswa123` |
| **Mahasiswa (Sem. 6 + Retake)** | `MHS007` | `MHS007` atau `mahasiswa123` |
| **Mahasiswa (MK Terisolasi)** | `MHS015` | `MHS015` atau `mahasiswa123` |

---

## Struktur Proyek

```text
Scheduling-with-a-greedy-algorithm/
├── app.py                        # Entry point utama Streamlit
├── requirements.txt              # Daftar dependensi Python
├── README.md                     # Dokumentasi proyek & deployment
├── .streamlit/
│   └── config.toml               # Konfigurasi tema & navigasi Streamlit
├── data/
│   └── sample_data/              # Dataset sampel CSV (students, courses, enrollments, dll.)
├── database/
│   └── database.py               # Lapisan persistensi SQLite & CRUD
├── src/
│   ├── authentication.py         # Autentikasi demo & isolasi akses mahasiswa (RBAC)
│   ├── data_processing.py        # Analitik dashboard & utilitas ekspor CSV
│   ├── validation.py             # Validasi file CSV & integritas referensi
│   ├── graph_builder.py          # Konstruksi graf konflik NetworkX & plot Plotly
│   ├── greedy_algorithm.py       # Implementasi manual Welsh–Powell Graph Coloring
│   ├── schedule_generator.py     # Pemetaan warna ke slot waktu & matriks timetable
│   ├── complaint_manager.py      # Verifikasi pengaduan terhadap data aktual
│   ├── rescheduling.py           # Smart Rescheduling inkremental & riwayat revisi
│   └── ui_theme.py               # Gaya CSS & komponen kartu UI
├── pages/                        # Modul tampilan halaman Admin & Portal Mahasiswa
└── tests/                        # Pengujian otomatis pytest (19 kasus uji)
```

---

## Cara Menjalankan Secara Lokal

1. **Masuk ke direktori repositori:**
   ```bash
   cd Scheduling-with-a-greedy-algorithm
   ```
2. **Instal dependensi:**
   ```bash
   pip install -r requirements.txt
   ```
3. **Jalankan aplikasi Streamlit:**
   ```bash
   streamlit run app.py
   ```
4. Buka browser pada alamat lokal: `http://localhost:8501`

---

## Menjalankan Pengujian Otomatis

```bash
python -m pytest -v
```

---

## Deployment ke Streamlit Community Cloud

1. **Tinjau dan unggah perubahan ke repositori GitHub Anda:**
   ```bash
   git status
   git add .
   git commit -m "Implement Smart Academic Scheduler web application"
   git push -u origin main
   ```
2. Buka [share.streamlit.io](https://share.streamlit.io/) dan masuk dengan akun GitHub Anda.
3. Klik **New app**, lalu pilih:
   - **Repository:** `nabilashoffa/Scheduling-with-a-greedy-algorithm`
   - **Branch:** `main`
   - **Main file path:** `app.py`
4. Klik **Deploy!**.

### Catatan Persistensi Data di Streamlit Community Cloud
Aplikasi ini menggunakan **SQLite lokal** (`data/scheduler.db`) yang otomatis diisi ulang dari `data/sample_data/*.csv` saat database kosong. Pada lingkungan *Streamlit Community Cloud*, sistem berkas kontainer bersifat sementara (*ephemeral*): perubahan data yang dilakukan melalui UI dapat kembali ke kondisi sampel awal apabila aplikasi di-*reboot* atau di-*redeploy*. Untuk kebutuhan produksi jangka panjang dengan persistensi permanen, database dapat dihubungkan ke layanan eksternal (misalnya PostgreSQL/Supabase).
