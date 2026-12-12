#!/usr/bin/env python3
"""Simulasi sintetis pengisian token listrik oleh pelanggan berusia 50+."""

import argparse
import csv
import random
from dataclasses import dataclass
from pathlib import Path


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
    def buat(cls, rng: random.Random, nomor: int) -> "AgenPelanggan":
        return cls(
            id_pelanggan=f"P{nomor:03d}",
            usia=rng.randint(50, 85),
            tingkat_motorik=rng.random(),
            tingkat_penglihatan=rng.random(),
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

    return HasilPelanggan(
        id_pelanggan=agen.id_pelanggan,
        usia=agen.usia,
        kondisi_motorik="Gangguan ringan",
        kondisi_penglihatan="Jarak pandang menurun",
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


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Simulasi sintetis pengisian token pada meteran prabayar."
    )
    parser.add_argument(
        "--jumlah", type=int, default=100, help="Jumlah pelanggan (default: 100)"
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
    args = parser.parse_args()

    if args.jumlah < 1:
        parser.error("--jumlah harus lebih besar dari 0")
    if args.maks_percobaan < 1:
        parser.error("--maks-percobaan harus lebih besar dari 0")

    rng = random.Random(args.seed)
    meter = MeterPrabayar()
    hasil = [
        simulasikan_pelanggan(
            rng,
            AgenPelanggan.buat(rng, nomor),
            meter,
            args.maks_percobaan,
        )
        for nomor in range(1, args.jumlah + 1)
    ]
    simpan_csv(hasil, args.output)

    berhasil = sum(item.status == "Berhasil" for item in hasil)
    print("SIMULASI PENGISIAN TOKEN LISTRIK PRABAYAR")
    print("Metode                        : Agent-Based Modeling (ABM)")
    print("Agen                          : pelanggan dengan karakteristik heterogen")
    print("Lingkungan                    : meter prabayar")
    print("Data sintetis; bukan data pelanggan atau statistik resmi PLN.")
    print(f"Jumlah pelanggan             : {len(hasil)}")
    print(f"Usia                          : 50 tahun ke atas")
    print("Kondisi                       : gangguan motorik ringan dan jarak pandang menurun")
    print(f"Berhasil                      : {berhasil} ({berhasil / len(hasil):.1%})")
    print(f"Gagal setelah batas percobaan : {len(hasil) - berhasil}")
    print(
        f"Rata-rata percobaan            : "
        f"{sum(item.jumlah_percobaan for item in hasil) / len(hasil):.2f}"
    )
    print(
        f"Total salah tekan              : "
        f"{sum(item.total_salah_tekan for item in hasil)}"
    )
    print(
        f"Rata-rata durasi              : "
        f"{sum(item.durasi_detik for item in hasil) / len(hasil):.2f} detik"
    )
    print(f"Hasil rinci                   : {args.output.resolve()}")


if __name__ == "__main__":
    main()
