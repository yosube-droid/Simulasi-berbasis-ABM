[README.md](https://github.com/user-attachments/files/36481125/README.md)
# Simulasi Pengisian Token Meteran Listrik Prabayar

Proyek ini adalah simulasi berbasis agen (Agent-Based Modeling/ABM) untuk
menganalisis proses pengisian token listrik prabayar oleh pelanggan berusia 50-85 tahun. Setiap pelanggan dimodelkan sebagai agen individual dengan tingkat motorik dan penglihatan.

Program menghasilkan data sintetis untuk menguji kegagalan input, koreksi, jumlah percobaan, durasi, verifikasi teknis, validasi distribusi, delapan skenario, sensitivitas parameter, dan tampilan hasil web.

> **Keterbatasan penting:** semua parameter dan populasi bersifat asumsi
sintetis. Hasil bukan data pelanggan nyata, bukan statistik resmi PLN, dan
belum divalidasi terhadap pengguna lapangan.

## Fitur

- Simulasi satu agen per pelanggan untuk token 20 digit.
- Mode populasi sintetis dan input CSV lapangan.
- Delapan skenario S1-S8 sesuai rencana eksperimen.
- 30 replika seed independen dengan 1.000 agen per skenario.
- Uji distribusi KS dan chi-square pada alpha 5%.
- Verifikasi teknis, invariant kesalahan, dan pembanding analitis-Monte Carlo.
- Ringkasan tabel dan dua grafik PNG pada akhir simulasi.
- Antarmuka web untuk animasi dan penyajian hasil akhir.
- Ekspor hasil per agen dan ringkasan agregat ke CSV.

## Persyaratan

- Python 3.9 atau lebih baru.
- Peramban modern untuk membuka `index.html`.
- Windows, Linux, atau macOS.

## Instalasi

Buat dan aktifkan virtual environment, lalu instal dependensi:

```powershell
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirement.txt
```

Untuk PowerShell bila execution policy memblokir aktivasi:

```powershell
.\\.venv\\Scripts\\python.exe -m pip install -r requirement.txt
```

## Menjalankan Simulasi

Simulasi dasar 100 agen:

```powershell
python simulasi_token.py
```

Satu skenario:

```powershell
python simulasi_token.py --skenario S3 --seed 42001 --jumlah 1000
```

Delapan skenario lengkap, satu replika:

```powershell
python simulasi_token.py --skenario semua --jumlah 1000 --seed 42001
```

Eksperimen lengkap sesuai AHKbD.docx: 30 replika, delapan skenario, dan
1.000 agen per skenario:

```powershell
python simulasi_token.py --skenario semua --jumlah 1000 --seed 42001 --replikasi 30 --output hasil_simulasi_lengkap.csv --hasil-uji hasil_uji_distribusi_lengkap.csv --ringkasan ringkasan_skenario_lengkap.csv
```

Sesuaikan nama keluaran grafik dan tabel:

```powershell
python simulasi_token.py --skenario semua --jumlah 1000 --seed 42001 --replikasi 30 --grafik grafik_hasil_simulasi.png --gambar-tabel tabel_hasil_simulasi.png
```

## Skenario Eksperimen

| Kode | Skenario | Usia | Motorik | Penglihatan | Maks. percobaan |
|---|---|---:|---:|---:|---:|
| S1 | Baseline | 65 | 0,50 | 0,50 | 3 |
| S2 | Usia muda/risiko rendah | 50-64 | 0,00-0,33 | 0,00-0,33 | 3 |
| S3 | Usia lanjut/risiko tinggi | 75-85 | 0,67-1,00 | 0,67-1,00 | 3 |
| S4 | Motorik dominan | 65-74 | 0,67-1,00 | 0,00-0,33 | 3 |
| S5 | Penglihatan dominan | 65-74 | 0,00-0,33 | 0,67-1,00 | 3 |
| S6 | Satu percobaan | 50-85 | 0,00-1,00 | 0,00-1,00 | 1 |
| S7 | Dua percobaan | 50-85 | 0,00-1,00 | 0,00-1,00 | 2 |
| S8 | Populasi campuran | 50-85 | 0,00-1,00 | 0,00-1,00 | 3 |

## Input Data Lapangan

CSV lapangan dapat dimuat dengan:

```powershell
python simulasi_token.py --input-data data_pelanggan.csv --hasil-uji hasil_uji_distribusi.csv
```

Kolom yang didukung:

| Kolom utama | Alternatif |
|---|---|
| `usia` | - |
| `tingkat_motorik` | `motorik` |
| `tingkat_penglihatan` | `penglihatan` |

Program menjalankan uji KS dan chi-square untuk melihat kecocokan terhadap
distribusi sintetis. Keputusan tersebut hanya mendukung konsistensi implementasi
dan bukan bukti validasi eksternal terhadap pelanggan nyata.

## Logika Model

Pada satu percobaan, agen memasukkan 20 digit. Peluang salah tekan:

```text
p_salah =
0,012
+ 0,025 × motorik
+ 0,010 × penglihatan
+ 0,0004 × max(0, usia - 65)
```

Peluang kesalahan lolos pemeriksaan:

```text
p_lolos = 0,10 + 0,15 × penglihatan
```

Meter menerima input hanya jika tidak ada kesalahan yang lolos. Agen mengulang sampai berhasil atau mencapai batas maksimum percobaan.

Durasi per percobaan:

```text
detik_per_digit =
0,55
+ 0,008 × max(0, usia - 50)
+ 0,35 × motorik
+ 0,20 × penglihatan

durasi =
20 × detik_per_digit
+ 8
+ jumlah_dikoreksi × 0,8
```

## Verifikasi dan Validasi

Dokumen pendukung yang menjadi acuan hasil adalah:

- `VerVal.docx`: verifikasi teknis, invariant, Monte Carlo, repeatability, dan uji distribusi.
- `AHKbD.docx`: delapan skenario, replika, ANOVA, uji-t berpasangan, dan
  sensitivitas parameter.
- `Laporan_Hasil_Simulasi.docx`: laporan ringkasan yang menggabungkan ketiga
  lapisan hasil.

Hasil verifikasi teknis meliputi:

- `salah_tekan = dikoreksi + lolos` lulus sebagai invariant.
- Solusi analitis mendekati keluaran Monte Carlo pada skenario paling rendah,
  baseline, dan paling tinggi.
- Lima seed repeatability menghasilkan seluruh 100 agen berhasil.

Hasil validasi penting:

- Usia, motorik, dan penglihatan memiliki konsistensi distribusi sintetis pada alpha 5%.
- Nilai parameter numerik belum berasal dari data lapangan atau literatur
  kuantitatif.
- Validasi eksternal memerlukan data pengguna, kalibrasi, dan pengujian terpisah.

## Hasil Statistik Utama

Ringkasan delapan skenario menurut AHKbD.docx:

| Skenario | Keberhasilan | Percobaan | Salah tekan | Koreksi | Durasi |
|---|---:|---:|---:|---:|---:|
| S1 Baseline | 99,897% | 1,108 | 0,645 | 0,531 | 30,220 dtk |
| S2 Usia muda/risiko rendah | 99,990% | 1,047 | 0,373 | 0,325 | 23,230 dtk |
| S3 Usia lanjut/risiko tinggi | 99,250% | 1,228 | 1,154 | 0,893 | 41,222 dtk |
| S4 Motorik dominan | 99,923% | 1,109 | 0,845 | 0,730 | 33,066 dtk |
| S5 Penglihatan dominan | 99,820% | 1,136 | 0,627 | 0,480 | 31,291 dtk |
| S6 Satu percobaan | 90,027% | 1,000 | 0,608 | 0,504 | 27,783 dtk |
| S7 Dua percobaan | 99,020% | 1,100 | 0,667 | 0,552 | 30,552 dtk |
| S8 Populasi campuran | 99,847% | 1,118 | 0,712 | 0,586 | 31,084 dtk |

Uji ANOVA pada delapan skenario menolak kesamaan rerata untuk keberhasilan,
percobaan, salah tekan, koreksi, dan durasi pada alpha 5%. Uji-t berpasangan
menunjukkan dua percobaan meningkatkan keberhasilan rata-rata sebesar
**8,993 persentase poin** dibanding satu percobaan
(t=-58,447; p=1,214×10^-31).

## Keluaran Program

Keluaran utama:

- `hasil_simulasi.csv` atau nama dari `--output`: hasil per agen.
- `hasil_uji_distribusi.csv` atau nama dari `--hasil-uji`: hasil uji distribusi.
- `ringkasan_run_simulasi.csv` atau nama dari `--ringkasan`: ringkasan agregat
  setiap skenario dan seed.
- `grafik_hasil_simulasi.png` atau nama dari `--grafik`: empat grafik ringkasan.
- `tabel_hasil_simulasi.png` atau nama dari `--gambar-tabel`: tabel ringkasan
  dalam bentuk gambar.

## Verifikasi Model

Jalankan skrip verifikasi teknis:

```powershell
python verifikasi_model.py
```

## Analisis Delapan Skenario

Jalankan analisis lengkap untuk menghasilkan CSV, ANOVA, uji berpasangan,
sensitivitas, dan grafik:

```powershell
python analisis_disertasi.py
```

Berikut berkas yang dihasilkan:

- `hasil_skenario_replika.csv`
- `ringkasan_skenario.csv`
- `hasil_anova_skenario.csv`
- `hasil_paired_satu_vs_dua.csv`
- `hasil_sensitivitas.csv`
- `grafik_keberhasilan_skenario.png`
- `grafik_durasi_skenario.png`
- `grafik_percobaan_skenario.png`
- `grafik_sensitivitas.png`

## Menjalankan Antarmuka Web

Jalankan server lokal dari direktori proyek:

```powershell
python -m http.server 4173
```

Buka:

```text
http://127.0.0.1:4173/index.html
```

Antarmuka memuat `hasil_simulasi.csv` untuk animasi agen. Setelah simulasi selesai, halaman menampilkan tabel delapan skenario, grafik, status verifikasi,
validasi, uji statistik, sensitivitas, dan kesimpulan akhir.
