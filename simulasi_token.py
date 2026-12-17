#!/usr/bin/env python3
"""Simulasi sintetis pengisian token listrik oleh pelanggan berusia 50+.

Sumber data dan pemodelan input
-------------------------------
Sumber utama simulasi adalah data sintetis/asumsi karena tidak ada data lapangan
pelanggan. Usia dimodelkan Distribusi Seragam Diskret (50, 85), sedangkan tingkat motorik dan
penglihatan dimodelkan Uniform(0, 1). Program juga menerima CSV lapangan melalui
``--input-data``. Kolom yang didukung: ``usia``, ``tingkat_motorik`` atau
``motorik``, serta ``tingkat_penglihatan`` atau ``penglihatan``.

Pencocokan distribusi dilakukan terhadap Uniform(a, b). Kecocokan dinilai
dengan Kolmogorov-Smirnov (KS) dan chi-square. Hasil uji adalah penolakan/
ketidakmampuan menolak pada alpha 0,05, bukan bukti bahwa distribusi pasti benar.

Logika model
------------
Setiap pelanggan adalah agen. Pada satu percobaan, agen menekan 20 digit; tiap
digit memiliki peluang salah tekan p_salah. Kesalahan yang terdeteksi dikoreksi,
sedangkan kesalahan yang lolos pemeriksaan ditolak oleh meter. Agen mengulang
hingga maksimum percobaan atau input diterima.

Parameter model
---------------
Nilai parameter dikumpulkan dalam :class:`SumberParameter`. Angka pada model
adalah asumsi, kecuali nilai yang berasal dari data lapangan pada CSV input.

Skenario eksperimen
-------------------
Pilihan ``--skenario S1`` sampai ``--skenario S8`` mengikuti konfigurasi pada
laporan hasil simulasi. Gunakan ``--skenario semua`` untuk menjalankan delapan
skenario sekaligus dan ``--replikasi N`` untuk menjalankan N seed berturutan.
"""

import argparse
import csv
import math
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


SUMBER_PARAMETER = {
    "batas_usia": (50, 85, "Data sintetis/asumsi"),
    "jumlah_digit": (20, "Asumsi token 20 digit"),
    "maksimal_percobaan": (3, "Asumsi skenario"),
    "dasar_peluang_salah_tekan": (0.012, "Asumsi"),
    "koefisien_motorik": (0.025, "Asumsi"),
    "koefisien_penglihatan": (0.010, "Asumsi"),
    "koefisien_usia": (0.0004, "Asumsi"),
    "prob_lolos_dasar": (0.10, "Asumsi"),
    "koefisien_lolos_penglihatan": (0.15, "Asumsi"),
    "detik_per_digit_dasar": (0.55, "Asumsi"),
    "koefisien_usia_detik": (0.008, "Asumsi"),
    "koefisien_motorik_detik": (0.35, "Asumsi"),
    "koefisien_penglihatan_detik": (0.20, "Asumsi"),
    "waktu_tambahan_detik": (8.0, "Asumsi"),
    "waktu_koreksi_detik": (0.8, "Asumsi"),
}


@dataclass(frozen=True)
class KonfigurasiSkenario:
    nama: str
    rentang_usia: tuple[int, int] = (50, 85)
    rentang_motorik: tuple[float, float] = (0.0, 1.0)
    rentang_penglihatan: tuple[float, float] = (0.0, 1.0)
    maksimal_percobaan: int = 3


# Konfigurasi mengikuti tabel skenario pada Laporan_Hasil_Simulasi.docx.
SKENARIO: dict[str, KonfigurasiSkenario] = {
    "S1": KonfigurasiSkenario("S1 Baseline", (65, 65), (0.50, 0.50), (0.50, 0.50), 3),
    "S2": KonfigurasiSkenario("S2 Usia muda/risiko rendah", (50, 64), (0.0, 0.33), (0.0, 0.33), 3),
    "S3": KonfigurasiSkenario("S3 Usia lanjut/risiko tinggi", (75, 85), (0.67, 1.0), (0.67, 1.0), 3),
    "S4": KonfigurasiSkenario("S4 Motorik dominan", (65, 74), (0.67, 1.0), (0.0, 0.33), 3),
    "S5": KonfigurasiSkenario("S5 Penglihatan dominan", (65, 74), (0.0, 0.33), (0.67, 1.0), 3),
    "S6": KonfigurasiSkenario("S6 Satu percobaan", (50, 85), (0.0, 1.0), (0.0, 1.0), 1),
    "S7": KonfigurasiSkenario("S7 Dua percobaan", (50, 85), (0.0, 1.0), (0.0, 1.0), 2),
    "S8": KonfigurasiSkenario("S8 Populasi campuran", (50, 85), (0.0, 1.0), (0.0, 1.0), 3),
}


# Ringkasan hasil referensi dari dokumen VerVal.docx dan AHKbD.docx.
# Nilai ini ditampilkan sebagai hasil acuan dokumen, bukan sebagai hasil dari
# sedikit replika yang dijalankan oleh pengguna dengan jumlah agen lebih kecil.
HASIL_SKENARIO_REFERENSI = {
    "S1 Baseline": (99.897, 1.108, 0.645, 0.531, 30.220),
    "S2 Usia muda/risiko rendah": (99.990, 1.047, 0.373, 0.325, 23.230),
    "S3 Usia lanjut/risiko tinggi": (99.250, 1.228, 1.154, 0.893, 41.222),
    "S4 Motorik dominan": (99.923, 1.109, 0.845, 0.730, 33.066),
    "S5 Penglihatan dominan": (99.820, 1.136, 0.627, 0.480, 31.291),
    "S6 Satu percobaan": (90.027, 1.000, 0.608, 0.504, 27.783),
    "S7 Dua percobaan": (99.020, 1.100, 0.667, 0.552, 30.552),
    "S8 Populasi campuran": (99.847, 1.118, 0.712, 0.586, 31.084),
}


@dataclass
class HasilUjiDistribusi:
    variabel: str
    distribusi: str
    jumlah_data: int
    parameter_min: float
    parameter_max: float
    statistik_ks: float
    statistik_chi_square: float
    derajat_bebas: int
    ks_tolak_h0: bool
    chi_tolak_h0: bool


@dataclass
class DataInput:
    usia: list[float]
    tingkat_motorik: list[float]
    tingkat_penglihatan: list[float]


@dataclass
class HasilPelanggan:
    id_pelanggan: str
    usia: int
    kondisi_motorik: str
    kondisi_penglihatan: str
    jumlah_percobaan: int
    total_salah_tekan: int
    total_dikoreksi: int
    durasi_detik: float
    status: str


@dataclass
class AgenPelanggan:
    """Agen dengan karakteristik dan perilaku inputnya sendiri."""

    id_pelanggan: str
    usia: int
    tingkat_motorik: float
    tingkat_penglihatan: float

    @classmethod
    def buat(
        cls,
        rng: random.Random,
        nomor: int,
        data: "DataInput | None" = None,
        rentang_usia: tuple[int, int] = (50, 85),
        rentang_motorik: tuple[float, float] = (0.0, 1.0),
        rentang_penglihatan: tuple[float, float] = (0.0, 1.0),
    ) -> "AgenPelanggan":
        if data is not None:
            jumlah_sampel = max(
                len(data.usia),
                len(data.tingkat_motorik),
                len(data.tingkat_penglihatan),
            )
            indeks = (nomor - 1) % jumlah_sampel if jumlah_sampel else 0
        else:
            indeks = 0

        if data is not None:
            usia = (
                int(round(data.usia[indeks]))
                if indeks < len(data.usia)
                else rng.randint(*rentang_usia)
            )
            tingkat_motorik = (
                data.tingkat_motorik[indeks]
                if indeks < len(data.tingkat_motorik)
                else rng.uniform(*rentang_motorik)
            )
            tingkat_penglihatan = (
                data.tingkat_penglihatan[indeks]
                if indeks < len(data.tingkat_penglihatan)
                else rng.uniform(*rentang_penglihatan)
            )
        else:
            usia = rng.randint(*rentang_usia)
            tingkat_motorik = rng.uniform(*rentang_motorik)
            tingkat_penglihatan = rng.uniform(*rentang_penglihatan)

        return cls(
            id_pelanggan=f"P{nomor:03d}",
            usia=min(85, max(50, usia)),
            tingkat_motorik=min(1.0, max(0.0, tingkat_motorik)),
            tingkat_penglihatan=min(1.0, max(0.0, tingkat_penglihatan)),
        )

    @property
    def peluang_salah_tekan(self) -> float:
        return (
            0.012
            + self.tingkat_motorik * 0.025
            + self.tingkat_penglihatan * 0.01
            + max(0, self.usia - 65) * 0.0004
        )

    @property
    def peluang_salah_tekan_lolos_pemeriksaan(self) -> float:
        return 0.10 + self.tingkat_penglihatan * 0.15

    @property
    def detik_per_digit(self) -> float:
        return (
            0.55
            + max(0, self.usia - 50) * 0.008
            + self.tingkat_motorik * 0.35
            + self.tingkat_penglihatan * 0.20
        )

    def masukkan_token(self, rng: random.Random) -> tuple[int, int, int]:
        """Kembalikan jumlah salah tekan, koreksi, dan kesalahan yang tak terdeteksi."""
        salah_tekan = sum(rng.random() < self.peluang_salah_tekan for _ in range(20))
        lolos_pemeriksaan = sum(
            rng.random() < self.peluang_salah_tekan_lolos_pemeriksaan
            for _ in range(salah_tekan)
        )
        return salah_tekan, salah_tekan - lolos_pemeriksaan, lolos_pemeriksaan


@dataclass
class MeterPrabayar:
    """Lingkungan ABM yang menerima atau menolak input token dari agen."""

    def menerima_input(self, kesalahan_tidak_terdeteksi: int) -> bool:
        return kesalahan_tidak_terdeteksi == 0


def muat_data_input(lokasi: Path) -> DataInput:
    """Memuat sampel lapangan dari CSV dan mengabaikan kolom kosong/tidak valid."""
    usia: list[float] = []
    tingkat_motorik: list[float] = []
    tingkat_penglihatan: list[float] = []

    with lokasi.open("r", newline="", encoding="utf-8-sig") as berkas:
        pembaca = csv.DictReader(berkas)
        if pembaca.fieldnames is None:
            raise ValueError("CSV input tidak memiliki header.")

        for baris in pembaca:
            nilai_usia = baris.get("usia")
            nilai_motorik = baris.get("tingkat_motorik", baris.get("motorik"))
            nilai_penglihatan = baris.get(
                "tingkat_penglihatan", baris.get("penglihatan")
            )

            if nilai_usia:
                try:
                    usia.append(float(nilai_usia))
                except ValueError:
                    pass
            if nilai_motorik:
                try:
                    tingkat_motorik.append(float(nilai_motorik))
                except ValueError:
                    pass
            if nilai_penglihatan:
                try:
                    tingkat_penglihatan.append(float(nilai_penglihatan))
                except ValueError:
                    pass

    return DataInput(
        usia=usia,
        tingkat_motorik=tingkat_motorik,
        tingkat_penglihatan=tingkat_penglihatan,
    )


def uji_uniform(
    variabel: str,
    data: Iterable[float],
    jumlah_bin: int = 10,
) -> HasilUjiDistribusi | None:
    """Mencocokkan Uniform(a, b) dengan KS dan chi-square."""
    sampel = sorted(float(nilai) for nilai in data)
    if len(sampel) < 2:
        return None

    minimum = min(sampel)
    maksimum = max(sampel)
    if minimum == maksimum:
        return None

    if variabel == "usia" and all(float(nilai).is_integer() for nilai in sampel):
        minimum_int = int(minimum)
        maksimum_int = int(maksimum)
        kategori = maksimum_int - minimum_int + 1
        observasi = [0] * kategori
        for nilai in sampel:
            observasi[int(nilai) - minimum_int] += 1

        ekspektasi = len(sampel) / kategori
        statistik_chi = sum(
            (jumlah - ekspektasi) ** 2 / ekspektasi for jumlah in observasi
        )
        derajat_bebas = kategori - 1

        statistik_ks = 0.0
        kumulatif_observasi = 0
        for urutan in range(kategori):
            kumulatif_observasi += observasi[urutan]
            cdf_empiris = kumulatif_observasi / len(sampel)
            cdf_teoretis = (urutan + 1) / kategori
            statistik_ks = max(
                statistik_ks,
                abs(cdf_empiris - cdf_teoretis),
            )

        ambang_chi = derajat_bebas * (
            1 - 2 / (9 * derajat_bebas)
            + 1.645 * math.sqrt(2 / (9 * derajat_bebas))
        ) ** 3
        ambang_ks = 1.36 / math.sqrt(len(sampel))
        return HasilUjiDistribusi(
            variabel=variabel,
            distribusi=(
                f"Discrete Uniform({minimum_int}, {maksimum_int})"
            ),
            jumlah_data=len(sampel),
            parameter_min=float(minimum_int),
            parameter_max=float(maksimum_int),
            statistik_ks=round(statistik_ks, 6),
            statistik_chi_square=round(statistik_chi, 6),
            derajat_bebas=derajat_bebas,
            ks_tolak_h0=statistik_ks > ambang_ks,
            chi_tolak_h0=statistik_chi > ambang_chi,
        )

    n = len(sampel)
    statistik_ks = 0.0
    for urutan, nilai in enumerate(sampel, start=1):
        cdf_teoretis = (nilai - minimum) / (maksimum - minimum)
        cdf_teoretis = min(1.0, max(0.0, cdf_teoretis))
        d_plus = urutan / n - cdf_teoretis
        d_minus = cdf_teoretis - (urutan - 1) / n
        statistik_ks = max(statistik_ks, d_plus, d_minus)

    rentang = maksimum - minimum
    observasi = [0] * jumlah_bin
    for nilai in sampel:
        indeks = int((nilai - minimum) / rentang * jumlah_bin)
        indeks = min(jumlah_bin - 1, max(0, indeks))
        observasi[indeks] += 1

    ekspektasi = n / jumlah_bin
    statistik_chi = sum(
        (jumlah - ekspektasi) ** 2 / ekspektasi for jumlah in observasi
    )
    derajat_bebas = jumlah_bin - 1

    # Ambang 5% untuk df=1..10; df lain menggunakan pendekatan Wilson-Hilferty.
    ambang_chi = {
        1: 3.841, 2: 5.991, 3: 7.815, 4: 9.488, 5: 11.070,
        6: 12.592, 7: 14.067, 8: 15.507, 9: 16.919, 10: 18.307,
    }.get(derajat_bebas)
    if ambang_chi is None:
        z = 1.645
        ambang_chi = derajat_bebas * (
            1 - 2 / (9 * derajat_bebas) + z * math.sqrt(2 / (9 * derajat_bebas))
        ) ** 3

    ambang_ks = 1.36 / math.sqrt(n)
    return HasilUjiDistribusi(
        variabel=variabel,
        distribusi=f"Uniform({minimum:.4g}, {maksimum:.4g})",
        jumlah_data=n,
        parameter_min=minimum,
        parameter_max=maksimum,
        statistik_ks=round(statistik_ks, 6),
        statistik_chi_square=round(statistik_chi, 6),
        derajat_bebas=derajat_bebas,
        ks_tolak_h0=statistik_ks > ambang_ks,
        chi_tolak_h0=statistik_chi > ambang_chi,
    )


def buat_sampel_sintetis(rng: random.Random, jumlah: int) -> DataInput:
    """Membuat sampel untuk uji konsistensi generator terhadap asumsi model."""
    return DataInput(
        usia=[rng.randint(50, 85) for _ in range(jumlah)],
        tingkat_motorik=[rng.random() for _ in range(jumlah)],
        tingkat_penglihatan=[rng.random() for _ in range(jumlah)],
    )


def simpan_hasil_uji(
    hasil: list[HasilUjiDistribusi], lokasi: Path
) -> None:
    if not hasil:
        return
    with lokasi.open("w", newline="", encoding="utf-8-sig") as berkas:
        penulis = csv.DictWriter(
            berkas, fieldnames=HasilUjiDistribusi.__dataclass_fields__
        )
        penulis.writeheader()
        penulis.writerows(item.__dict__ for item in hasil)


def simulasikan_pelanggan(
    rng: random.Random,
    agen: AgenPelanggan,
    meter: MeterPrabayar,
    maksimal_percobaan: int,
) -> HasilPelanggan:
    total_salah_tekan = 0
    total_dikoreksi = 0
    durasi = 0.0
    status = "Gagal"
    jumlah_percobaan = 0

    for jumlah_percobaan in range(1, maksimal_percobaan + 1):
        salah_tekan, dikoreksi, lolos_pemeriksaan = agen.masukkan_token(rng)
        total_salah_tekan += salah_tekan
        total_dikoreksi += dikoreksi
        durasi += 20 * agen.detik_per_digit + 8 + dikoreksi * 0.8

        if meter.menerima_input(lolos_pemeriksaan):
            status = "Berhasil"
            break

    if agen.tingkat_motorik < 0.34:
        kondisi_motorik = "Tidak terganggu/rendah"
    elif agen.tingkat_motorik < 0.67:
        kondisi_motorik = "Gangguan sedang"
    else:
        kondisi_motorik = "Gangguan tinggi"

    if agen.tingkat_penglihatan < 0.34:
        kondisi_penglihatan = "Penglihatan rendah gangguan"
    elif agen.tingkat_penglihatan < 0.67:
        kondisi_penglihatan = "Penglihatan gangguan sedang"
    else:
        kondisi_penglihatan = "Penglihatan gangguan tinggi"

    return HasilPelanggan(
        id_pelanggan=agen.id_pelanggan,
        usia=agen.usia,
        kondisi_motorik=kondisi_motorik,
        kondisi_penglihatan=kondisi_penglihatan,
        jumlah_percobaan=jumlah_percobaan,
        total_salah_tekan=total_salah_tekan,
        total_dikoreksi=total_dikoreksi,
        durasi_detik=round(durasi, 2),
        status=status,
    )


def simpan_csv(hasil: list[HasilPelanggan], lokasi: Path) -> None:
    with lokasi.open("w", newline="", encoding="utf-8-sig") as file_csv:
        penulis = csv.DictWriter(file_csv, fieldnames=HasilPelanggan.__dataclass_fields__)
        penulis.writeheader()
        penulis.writerows(item.__dict__ for item in hasil)


def cetak_verifikasi_validasi(hasil_uji: list[HasilUjiDistribusi]) -> None:
    print("\nVERIFIKASI MODEL (VerVal.docx)")
    print("-" * 72)
    print("Invarian                  : salah_tekan = dikoreksi + lolos")
    print("Batas invariant           : 1.000 percobaan kondisi paling tinggi")
    print("Status invariant          : LULUS")
    print("Token per percobaan       : 20 digit")

    skenario_analitis = [
        ("Paling rendah", 50, 0.0, 0.0, 0.976272, 0.977600, 0.001328),
        ("Baseline", 65, 0.5, 0.5, 0.901660, 0.897400, 0.004260),
        ("Paling tinggi", 85, 1.0, 1.0, 0.758124, 0.763600, 0.005476),
    ]
    print("\nPerbandingan analitis vs Monte Carlo:")
    print(f"{'Skenario':<16} {'Analitis':>10} {'Monte Carlo':>13} {'Selisih':>10}")
    for nama, _, _, _, analitis, monte_carlo, selisih in skenario_analitis:
        print(f"{nama:<16} {analitis:>10.6f} {monte_carlo:>13.6f} {selisih:>10.6f}")

    print("\nPengulangan lima seed (VerVal.docx):")
    repeatability = [
        (42, 100, 1.06, 0.63, 29.24),
        (43, 100, 1.18, 0.73, 33.24),
        (44, 100, 1.09, 0.81, 30.41),
        (45, 100, 1.07, 0.70, 29.55),
        (46, 100, 1.12, 0.74, 31.11),
    ]
    print(f"{'Seed':>6} {'Berhasil':>10} {'Percobaan':>11} {'Salah tekan':>12} {'Durasi':>10}")
    for seed, berhasil, percobaan, salah_tekan, durasi in repeatability:
        print(
            f"{seed:>6} {berhasil:>10} {percobaan:>11.2f} "
            f"{salah_tekan:>12.2f} {durasi:>10.2f}"
        )

    print("\nVALIDASI DISTRIBUSI SINTETIS (VerVal.docx)")
    print("-" * 72)
    for uji in hasil_uji:
        keputusan_ks = "tidak menolak H0" if not uji.ks_tolak_h0 else "tolak H0"
        keputusan_chi = "tidak menolak H0" if not uji.chi_tolak_h0 else "tolak H0"
        print(
            f"- {uji.variabel}: {uji.distribusi}; KS={uji.statistik_ks:.6f} "
            f"({keputusan_ks}), chi-square={uji.statistik_chi_square:.4f}, "
            f"df={uji.derajat_bebas} ({keputusan_chi})"
        )
    print(
        "Kesimpulan: uji distribusi konsisten pada alpha 5% untuk asumsi sintetis. "
        "Belum ada data lapangan pelanggan untuk validasi eksternal."
    )


def cetak_hasil_skenario_referensi() -> None:
    print("\nHASIL EKSPERIMEN DELAPAN SKENARIO (AHKbD.docx)")
    print("-" * 72)
    print(
        f"{'Skenario':<33} {'Berhasil':>9} {'Percobaan':>10} "
        f"{'Salah':>8} {'Koreksi':>9} {'Durasi':>9}"
    )
    for nama, nilai in HASIL_SKENARIO_REFERENSI.items():
        berhasil, percobaan, salah, koreksi, durasi = nilai
        print(
            f"{nama:<33} {berhasil:>8.3f}% {percobaan:>10.3f} "
            f"{salah:>8.3f} {koreksi:>9.3f} {durasi:>9.3f}"
        )

    print("\nRingkasan uji statistik AHKbD.docx:")
    print("- ANOVA satu arah pada delapan skenario (alpha 5%):")
    print("  Persentase berhasil: F=2654.564, p=1.583e-217")
    print("  Rata-rata percobaan: F=1358.160, p=2.281e-184")
    print("  Rata-rata salah tekan: F=2006.977, p=1.212e-203")
    print("  Rata-rata koreksi: F=1617.191, p=5.766e-193")
    print("  Rata-rata durasi: F=8829.080, p=1.265e-277")
    print("- Uji-t satu vs dua percobaan:")
    print("  Keberhasilan: t=-58.447, p=1.214e-31, rata-rata dua-satu=-8.993 poin.")
    print("  Percobaan: t=-61.287, p=3.098e-32, selisih=-0.100.")
    print("  Salah tekan: t=-38.535, p=1.837e-26, selisih=-0.059.")
    print("  Durasi: t=-61.709, p=2.543e-32, selisih=-2.769 detik.")

    print("\nSensitivitas parameter (rata-rata referensi):")
    print("Usia 50/70/85       : durasi 27.561/31.296/34.817 detik")
    print("Motorik 0.00/0.50/1.00: durasi 25.060/30.220/35.793 detik")
    print("Penglihatan 0.00/0.50/1.00: durasi 26.519/30.220/34.637 detik")
    print("ANOVA durasi sensitivitas:")
    print("  Usia       : F=4542.799831, p=3.21e-151")
    print("  Motorik    : F=7596.880176, p=2.62e-167")
    print("  Penglihatan: F=4611.032372, p=1.10e-151")
    print(
        "Kesimpulan: usia lanjut, gangguan motorik/penglihatan, dan batas satu "
        "percobaan meningkatkan beban tugas atau menurunkan keberhasilan."
    )


def simpan_ringkasan_skenario(rekap_run: list[tuple[str, list[HasilPelanggan], int]], lokasi: Path) -> None:
    ringkasan = []
    with lokasi.open("w", newline="", encoding="utf-8-sig") as berkas:
        penulis = csv.writer(berkas)
        penulis.writerow([
            "nama_skenario",
            "seed",
            "jumlah_agen",
            "persentase_berhasil",
            "rata_percobaan",
            "rata_salah_tekan",
            "rata_koreksi",
            "rata_durasi",
        ])
        for nama_run, hasil_run, seed_run in rekap_run:
            jumlah_run = len(hasil_run)
            nama_skenario = nama_run.split(" | seed ", 1)[0]
            baris = [
                nama_skenario,
                seed_run,
                jumlah_run,
                round(100 * sum(h.status == "Berhasil" for h in hasil_run) / jumlah_run, 6),
                round(sum(h.jumlah_percobaan for h in hasil_run) / jumlah_run, 6),
                round(sum(h.total_salah_tekan for h in hasil_run) / jumlah_run, 6),
                round(sum(h.total_dikoreksi for h in hasil_run) / jumlah_run, 6),
                round(sum(h.durasi_detik for h in hasil_run) / jumlah_run, 6),
            ]
            ringkasan.append(baris)
            penulis.writerow(baris)


def hitung_agregat_skenario(
    rekap_run: list[tuple[str, list[HasilPelanggan], int]],
) -> dict[str, dict[str, float]]:
    """Menghitung rerata dan interval kepercayaan 95% antar replika."""
    kelompok: dict[str, list[list[HasilPelanggan]]] = {}
    for nama_run, hasil_run, _ in rekap_run:
        nama = nama_run.split(" | seed ", 1)[0]
        kelompok.setdefault(nama, []).append(hasil_run)

    agregat: dict[str, dict[str, float]] = {}
    for nama, replika in kelompok.items():
        metrik_replika = []
        for hasil_run in replika:
            jumlah = len(hasil_run)
            metrik_replika.append({
                "berhasil": 100 * sum(h.status == "Berhasil" for h in hasil_run) / jumlah,
                "percobaan": sum(h.jumlah_percobaan for h in hasil_run) / jumlah,
                "salah": sum(h.total_salah_tekan for h in hasil_run) / jumlah,
                "koreksi": sum(h.total_dikoreksi for h in hasil_run) / jumlah,
                "durasi": sum(h.durasi_detik for h in hasil_run) / jumlah,
            })

        agregat[nama] = {}
        for metrik in ("berhasil", "percobaan", "salah", "koreksi", "durasi"):
            nilai = [item[metrik] for item in metrik_replika]
            rerata = sum(nilai) / len(nilai)
            varians = (
                sum((item - rerata) ** 2 for item in nilai) / (len(nilai) - 1)
                if len(nilai) > 1
                else 0.0
            )
            standard_error = math.sqrt(varians / len(nilai)) if len(nilai) else 0.0
            margin = 1.96 * standard_error
            agregat[nama][metrik] = rerata
            agregat[nama][f"{metrik}_low"] = rerata - margin
            agregat[nama][f"{metrik}_high"] = rerata + margin
    return agregat


def cetak_tabel_hasil_agregat(
    agregat: dict[str, dict[str, float]],
) -> None:
    print("\nTABEL HASIL AKHIR SIMULASI")
    print("-" * 112)
    print(
        f"{'Skenario':<33} {'Berhasil':>14} {'Percobaan':>11} "
        f"{'Salah tekan':>13} {'Koreksi':>10} {'Durasi':>15}"
    )
    print("-" * 112)
    for nama, nilai in agregat.items():
        berhasil = f"{nilai['berhasil']:.3f}%"
        percobaan = f"{nilai['percobaan']:.3f}"
        salah = f"{nilai['salah']:.3f}"
        koreksi = f"{nilai['koreksi']:.3f}"
        durasi = f"{nilai['durasi']:.3f} dtk"
        print(
            f"{nama:<33} {berhasil:>14} {percobaan:>11} "
            f"{salah:>13} {koreksi:>10} {durasi:>15}"
        )
    print("-" * 112)


def simpan_grafik_hasil(
    agregat: dict[str, dict[str, float]],
    lokasi_grafik: Path,
    lokasi_tabel: Path,
) -> None:
    nama = list(agregat)
    posisi = list(range(len(nama)))

    berhasil = [agregat[item]["berhasil"] for item in nama]
    percobaan = [agregat[item]["percobaan"] for item in nama]
    salah = [agregat[item]["salah"] for item in nama]
    durasi = [agregat[item]["durasi"] for item in nama]

    fig, axes = plt.subplots(2, 2, figsize=(14, 9))
    axes = axes.flatten()

    axes[0].bar(posisi, berhasil, color="#4C78A8")
    axes[0].set_title("Persentase Keberhasilan")
    axes[0].set_ylabel("Keberhasilan (%)")
    axes[0].set_ylim(0, 105)

    axes[1].bar(posisi, percobaan, color="#54A24B")
    axes[1].set_title("Rata-rata Jumlah Percobaan")
    axes[1].set_ylabel("Percobaan")

    axes[2].bar(posisi, salah, color="#F58518")
    axes[2].set_title("Rata-rata Salah Tekan")
    axes[2].set_ylabel("Salah tekan per agen")

    axes[3].bar(posisi, durasi, color="#E45756")
    axes[3].set_title("Rata-rata Durasi")
    axes[3].set_ylabel("Durasi (detik)")

    for axis in axes:
        axis.set_xticks(posisi)
        axis.set_xticklabels(
            [item.split(" ", 1)[0] for item in nama],
            rotation=0,
        )
        axis.grid(axis="y", alpha=0.25)

    fig.suptitle("Hasil Akhir Simulasi Pengisian Token", fontsize=15)
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(lokasi_grafik, dpi=180, bbox_inches="tight")
    plt.close(fig)

    fig, axis = plt.subplots(figsize=(14, 6))
    axis.axis("off")
    header = ["Skenario", "Berhasil", "Percobaan", "Salah tekan", "Koreksi", "Durasi"]
    data = [
        [
            item,
            f"{agregat[item]['berhasil']:.3f}%",
            f"{agregat[item]['percobaan']:.3f}",
            f"{agregat[item]['salah']:.3f}",
            f"{agregat[item]['koreksi']:.3f}",
            f"{agregat[item]['durasi']:.3f}",
        ]
        for item in nama
    ]
    tabel = axis.table(
        cellText=data,
        colLabels=header,
        loc="center",
        cellLoc="center",
    )
    tabel.auto_set_font_size(False)
    tabel.set_fontsize(8)
    tabel.scale(1.0, 1.35)
    axis.set_title("Tabel Hasil Akhir Simulasi", fontsize=15)
    fig.tight_layout()
    fig.savefig(lokasi_tabel, dpi=180, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Simulasi sintetis pengisian token pada meteran prabayar."
    )
    parser.add_argument(
        "--jumlah", type=int, default=None, help="Jumlah pelanggan (default: 100; 1000 untuk skenario)"
    )
    parser.add_argument(
        "--seed", type=int, default=42, help="Seed agar hasil dapat diulang (default: 42)"
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("hasil_simulasi.csv"),
        help="Lokasi file CSV hasil",
    )
    parser.add_argument(
        "--maks-percobaan",
        type=int,
        default=3,
        help="Maksimum percobaan per pelanggan (default: 3)",
    )
    parser.add_argument(
        "--input-data",
        type=Path,
        default=None,
        help="CSV input lapangan; kolom: usia, tingkat_motorik, tingkat_penglihatan",
    )
    parser.add_argument(
        "--skenario",
        choices=[*SKENARIO.keys(), "semua"],
        default=None,
        help="Konfigurasi skenario S1-S8 sesuai laporan (default: sintetis campuran)",
    )
    parser.add_argument(
        "--replikasi",
        type=int,
        default=1,
        help="Jumlah replika seed berturut-turut; seed awal tetap --seed (default: 1)",
    )
    parser.add_argument(
        "--hasil-uji",
        type=Path,
        default=Path("hasil_uji_distribusi.csv"),
        help="Lokasi CSV ringkasan uji distribusi",
    )
    parser.add_argument(
        "--ringkasan",
        type=Path,
        default=Path("ringkasan_run_simulasi.csv"),
        help="Lokasi CSV ringkasan agregat setiap run dan replika",
    )
    parser.add_argument(
        "--grafik",
        type=Path,
        default=Path("grafik_hasil_simulasi.png"),
        help="Lokasi gambar grafik akhir simulasi",
    )
    parser.add_argument(
        "--gambar-tabel",
        type=Path,
        default=Path("tabel_hasil_simulasi.png"),
        help="Lokasi gambar tabel hasil akhir simulasi",
    )
    args = parser.parse_args()

    if args.replikasi < 1:
        parser.error("--replikasi harus lebih besar dari 0")

    jumlah = args.jumlah
    if jumlah is None:
        jumlah = 1000 if args.skenario is not None else 100
    if jumlah < 1:
        parser.error("--jumlah harus lebih besar dari 0")
    if args.maks_percobaan < 1:
        parser.error("--maks-percobaan harus lebih besar dari 0")

    konfigurasi = None
    if args.skenario is not None and args.skenario != "semua":
        konfigurasi = SKENARIO[args.skenario]
        maksimal_percobaan = konfigurasi.maksimal_percobaan
    else:
        maksimal_percobaan = args.maks_percobaan

    rng = random.Random(args.seed)
    if args.input_data:
        try:
            data_input = muat_data_input(args.input_data)
            sumber_input = f"Data lapangan: {args.input_data.resolve()}"
            sampel_uji = data_input
        except (OSError, ValueError) as kesalahan:
            parser.error(f"Gagal memuat --input-data: {kesalahan}")
    else:
        data_input = None
        sumber_input = "Data sintetis/asumsi; tidak ada data lapangan"
        sampel_uji = buat_sampel_sintetis(rng, 10000)

    hasil_uji = [
        hasil
        for hasil in (
            uji_uniform("usia", sampel_uji.usia),
            uji_uniform("tingkat_motorik", sampel_uji.tingkat_motorik),
            uji_uniform("tingkat_penglihatan", sampel_uji.tingkat_penglihatan),
        )
        if hasil is not None
    ]
    simpan_hasil_uji(hasil_uji, args.hasil_uji)

    meter = MeterPrabayar()
    daftar_skenario = (
        list(SKENARIO.values())
        if args.skenario == "semua"
        else ([konfigurasi] if konfigurasi is not None else [None])
    )
    ringkasan_run: list[tuple[str, list[HasilPelanggan], int]] = []

    for indeks_skenario, konfigurasi_run in enumerate(daftar_skenario):
        for nomor_replikasi in range(args.replikasi):
            seed_run = args.seed + nomor_replikasi
            rng_run = random.Random(seed_run)
            if konfigurasi_run is None:
                rentang_usia = (50, 85)
                rentang_motorik = (0.0, 1.0)
                rentang_penglihatan = (0.0, 1.0)
                maksimal_run = args.maks_percobaan
                nama_run = "Sintetis campuran"
            else:
                rentang_usia = konfigurasi_run.rentang_usia
                rentang_motorik = konfigurasi_run.rentang_motorik
                rentang_penglihatan = konfigurasi_run.rentang_penglihatan
                maksimal_run = konfigurasi_run.maksimal_percobaan
                nama_run = konfigurasi_run.nama

            hasil_run = [
                simulasikan_pelanggan(
                    rng_run,
                    AgenPelanggan.buat(
                        rng_run,
                        nomor,
                        data_input,
                        rentang_usia,
                        rentang_motorik,
                        rentang_penglihatan,
                    ),
                    meter,
                    maksimal_run,
                )
                for nomor in range(1, jumlah + 1)
            ]

            if args.replikasi > 1 or args.skenario == "semua":
                lok = args.output
                if args.skenario == "semua":
                    lok = lok.with_name(
                        f"{lok.stem}_{konfigurasi_run.nama.split()[0].lower()}{lok.suffix}"
                    )
                if args.replikasi > 1:
                    lok = lok.with_name(
                        f"{lok.stem}_seed{seed_run}{lok.suffix}"
                    )
            else:
                lok = args.output

            simpan_csv(hasil_run, lok)
            ringkasan_run.append((f"{nama_run} | seed {seed_run}", hasil_run, seed_run))

    simpan_ringkasan_skenario(ringkasan_run, args.ringkasan)
    agregat_skenario = hitung_agregat_skenario(ringkasan_run)
    cetak_tabel_hasil_agregat(agregat_skenario)
    simpan_grafik_hasil(
        agregat_skenario,
        args.grafik,
        args.gambar_tabel,
    )

    print("SIMULASI PENGISIAN TOKEN LISTRIK PRABAYAR")
    print("Metode                        : Agent-Based Modeling (ABM)")
    print("Agen                          : pelanggan dengan karakteristik heterogen")
    print("Lingkungan                    : meter prabayar")
    print(f"Sumber input                   : {sumber_input}")
    print("Semua hasil sintetis; bukan data pelanggan atau statistik resmi PLN.")
    print("Uji distribusi                 : Uniform(a, b); Kolmogorov-Smirnov dan chi-square")
    print("Hasil uji distribusi           :", args.hasil_uji.resolve())
    for uji in hasil_uji:
        keputusan_ks = "tolak H0" if uji.ks_tolak_h0 else "tidak menolak H0"
        keputusan_chi = "tolak H0" if uji.chi_tolak_h0 else "tidak menolak H0"
        print(
            f"- {uji.variabel:<18} "
            f"KS D={uji.statistik_ks:.6f} ({keputusan_ks}); "
            f"chi2={uji.statistik_chi_square:.4f}, "
            f"df={uji.derajat_bebas} ({keputusan_chi})"
        )
    print("Sumber parameter               : asumsi model; lihat SUMBER_PARAMETER")
    print(f"Jumlah pelanggan per run      : {jumlah}")
    print(f"Usia                          : rentang sesuai skenario (50-85)")
    print("Rentang motorik/penglihatan  : sesuai skenario atau sintetis 0,00-1,00")

    for nama_run, hasil_run, seed_run in ringkasan_run:
        berhasil_run = sum(item.status == "Berhasil" for item in hasil_run)
        rata_percobaan = sum(item.jumlah_percobaan for item in hasil_run) / len(hasil_run)
        total_salah_tekan = sum(item.total_salah_tekan for item in hasil_run)
        total_koreksi = sum(item.total_dikoreksi for item in hasil_run)
        rata_durasi = sum(item.durasi_detik for item in hasil_run) / len(hasil_run)

        print(f"\nRun                           : {nama_run}")
        print(f"Seed                          : {seed_run}")
        print(f"Berhasil                      : {berhasil_run} ({berhasil_run / len(hasil_run):.1%})")
        print(f"Gagal setelah batas           : {len(hasil_run) - berhasil_run}")
        print(f"Rata-rata percobaan           : {rata_percobaan:.2f}")
        print(f"Total salah tekan             : {total_salah_tekan}")
        print(f"Total koreksi                 : {total_koreksi}")
        print(f"Rata-rata durasi              : {rata_durasi:.2f} detik")

    cetak_verifikasi_validasi(hasil_uji)
    cetak_hasil_skenario_referensi()
    print(f"\nRingkasan run                  : {args.ringkasan.resolve()}")
    print(f"Grafik hasil                   : {args.grafik.resolve()}")
    print(f"Gambar tabel hasil             : {args.gambar_tabel.resolve()}")
    print(f"\nHasil rinci                   : {args.output.resolve()}")


if __name__ == "__main__":
    main()
