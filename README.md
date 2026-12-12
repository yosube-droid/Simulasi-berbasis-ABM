# Simulasi Pengisian Token Meteran Prabayar

Program Python ini mensimulasikan 100 pelanggan sintetis berusia 50–85 tahun
dengan gangguan motorik ringan dan jarak pandang menurun saat memasukkan token
20 digit pada meteran listrik prabayar. Program mencatat waktu, salah tekan,
koreksi, percobaan ulang, dan status simulasi untuk setiap pelanggan.

Metode yang digunakan adalah **Agent-Based Modeling (ABM)**:

- Setiap pelanggan dimodelkan sebagai agen dengan usia serta tingkat motorik
  dan penglihatan yang bervariasi.
- Agen memasukkan token, memeriksa input, dan mengoreksi kesalahan berdasarkan
  probabilitas yang dipengaruhi karakteristiknya.
- Meter prabayar menjadi lingkungan yang menerima input tanpa kesalahan tak
  terdeteksi atau menolaknya, sehingga agen dapat mencoba kembali.
- Simulasi mengagregasi hasil interaksi seluruh agen; setiap pelanggan
  dimodelkan secara individual.

Jalankan dengan Python 3.9 atau yang lebih baru:

```powershell
python simulasi_token.py
```

Hasil ringkasan ditampilkan di terminal dan data per pelanggan disimpan ke
`hasil_simulasi.csv`. Opsi yang tersedia:

```powershell
python simulasi_token.py --jumlah 100 --seed 42 --maks-percobaan 3 --output hasil_simulasi.csv
```

Seed yang sama menghasilkan simulasi yang dapat diulang. Program tidak
menggunakan atau menyimpan nomor token. Semua angka adalah hasil model
sintetis, bukan data pelanggan atau statistik resmi PLN.
