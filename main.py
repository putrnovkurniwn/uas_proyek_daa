"""Jalankan file ini dengan tombol Run, lalu pilih menu."""
import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent / "src"


def jalankan(*argumen):
    kode = (f"import sys, runpy; sys.path.insert(0, {str(SRC)!r}); "
            "runpy.run_module(sys.argv.pop(1), run_name='__main__', alter_sys=True)")
    subprocess.run([sys.executable, "-c", kode, *argumen])


def angka(pertanyaan, bawaan):
    while True:
        teks = input(f"{pertanyaan} [{bawaan}]: ").strip() or str(bawaan)
        if teks.isdigit():
            return teks
        print("Masukkan bilangan bulat, 0 atau lebih.")


while True:
    print("\n1. Cari rute\n2. Pilih muatan truk\n3. Ukur waktu dan memori\n0. Keluar")
    pilihan = input("Pilih: ").strip()
    if pilihan == "1":
        jalankan("proyek2", "rute", angka("Node tujuan", 4999))
    elif pilihan == "2":
        kapasitas = angka("Kapasitas truk (kg)", 1000)
        jalankan("proyek2", "muatan", kapasitas, "-n", angka("Jumlah barang", 100))
    elif pilihan == "3":
        jalankan("proyek2.benchmark")
    elif pilihan == "0":
        break
