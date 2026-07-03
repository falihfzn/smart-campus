"""
plot_results.py
Baca hasil benchmark dari benchmark_results.csv (dihasilkan benchmark.py),
lalu visualisasikan pakai matplotlib:

1. Bar chart - perbandingan execution time antar pendekatan
   (sequential vs multithreading vs asyncio) untuk tiap jumlah request.
2. Line chart - tren execution time dan throughput seiring bertambahnya
   jumlah request, satu garis per pendekatan.

Grafik disimpan sebagai file PNG di folder yang sama.
"""

import csv
import os

import matplotlib
matplotlib.use("Agg")  # render ke file, tidak perlu tampilan interaktif
import matplotlib.pyplot as plt

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INPUT_CSV = os.path.join(BASE_DIR, "benchmark_results.csv")

URUTAN_PENDEKATAN = ["sequential", "multithreading", "asyncio"]
WARNA = {"sequential": "#d62728", "multithreading": "#1f77b4", "asyncio": "#2ca02c"}


def baca_hasil(path=INPUT_CSV):
    """Baca CSV hasil benchmark. Return dict:
    {pendekatan: {"jumlah_request": [...], "waktu_detik": [...], "throughput": [...], "speedup": [...]}}"""
    data = {p: {"jumlah_request": [], "waktu_detik": [], "throughput": [], "speedup": []}
            for p in URUTAN_PENDEKATAN}

    with open(path, "r", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            pendekatan = row["pendekatan"]
            if pendekatan not in data:
                data[pendekatan] = {"jumlah_request": [], "waktu_detik": [], "throughput": [], "speedup": []}
            data[pendekatan]["jumlah_request"].append(int(row["jumlah_request"]))
            data[pendekatan]["waktu_detik"].append(float(row["waktu_detik"]))
            data[pendekatan]["throughput"].append(float(row["throughput"]))
            data[pendekatan]["speedup"].append(float(row["speedup"]))

    return data


def bikin_bar_chart(data, output="bar_execution_time.png"):
    """Bar chart perbandingan execution time antar pendekatan, dikelompokkan
    per jumlah request."""
    jumlah_request = data[URUTAN_PENDEKATAN[0]]["jumlah_request"]
    n_grup = len(jumlah_request)
    lebar_bar = 0.25
    x = range(n_grup)

    fig, ax = plt.subplots(figsize=(9, 5.5))

    for i, pendekatan in enumerate(URUTAN_PENDEKATAN):
        posisi = [xi + (i - 1) * lebar_bar for xi in x]
        waktu = data[pendekatan]["waktu_detik"]
        ax.bar(posisi, waktu, width=lebar_bar, label=pendekatan,
               color=WARNA.get(pendekatan))

    ax.set_xlabel("Jumlah Request")
    ax.set_ylabel("Execution Time (detik)")
    ax.set_title("Perbandingan Execution Time: Sequential vs Multithreading vs Asyncio")
    ax.set_xticks(list(x))
    ax.set_xticklabels([str(n) for n in jumlah_request])
    ax.legend()
    ax.grid(axis="y", linestyle="--", alpha=0.5)

    fig.tight_layout()
    path_output = os.path.join(BASE_DIR, output)
    fig.savefig(path_output, dpi=150)
    plt.close(fig)
    print(f"Bar chart disimpan ke {path_output}")


def bikin_line_chart(data, output="line_trend.png"):
    """Line chart tren execution time dan throughput seiring bertambahnya
    jumlah request, satu subplot untuk masing-masing metrik."""
    fig, (ax_waktu, ax_throughput) = plt.subplots(1, 2, figsize=(12, 5))

    for pendekatan in URUTAN_PENDEKATAN:
        jumlah_request = data[pendekatan]["jumlah_request"]
        warna = WARNA.get(pendekatan)
        ax_waktu.plot(jumlah_request, data[pendekatan]["waktu_detik"],
                      marker="o", label=pendekatan, color=warna)
        ax_throughput.plot(jumlah_request, data[pendekatan]["throughput"],
                            marker="o", label=pendekatan, color=warna)

    ax_waktu.set_xlabel("Jumlah Request")
    ax_waktu.set_ylabel("Execution Time (detik)")
    ax_waktu.set_title("Tren Execution Time")
    ax_waktu.legend()
    ax_waktu.grid(linestyle="--", alpha=0.5)

    ax_throughput.set_xlabel("Jumlah Request")
    ax_throughput.set_ylabel("Throughput (request/detik)")
    ax_throughput.set_title("Tren Throughput")
    ax_throughput.legend()
    ax_throughput.grid(linestyle="--", alpha=0.5)

    fig.tight_layout()
    path_output = os.path.join(BASE_DIR, output)
    fig.savefig(path_output, dpi=150)
    plt.close(fig)
    print(f"Line chart disimpan ke {path_output}")


def main():
    if not os.path.exists(INPUT_CSV):
        print(f"File {INPUT_CSV} tidak ditemukan. Jalankan benchmark.py dulu.")
        return

    data = baca_hasil()
    bikin_bar_chart(data)
    bikin_line_chart(data)


if __name__ == "__main__":
    main()
