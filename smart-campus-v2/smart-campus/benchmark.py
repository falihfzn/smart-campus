"""
benchmark.py
Menjalankan dan membandingkan tiga pendekatan pemrosesan request
(sequential, multithreading, asyncio) pada beban request yang bervariasi:
100, 200, 300, 500 request.

Metrik yang diukur:
- Execution time: total waktu pemrosesan seluruh request (detik)
- Speedup: T_sequential / T_paralel
- Throughput: jumlah request yang berhasil diproses per detik

Hasil disimpan ke benchmark_results.csv untuk dipakai plot_results.py.
"""

import csv
import os

import sequential
import multithread
import async_version

JUMLAH_REQUEST = [100, 200, 300, 500]
OUTPUT_CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "benchmark_results.csv")


def jalankan_benchmark():
    hasil_semua = []

    for n in JUMLAH_REQUEST:
        print(f"\n=== Benchmark dengan {n} request ===")

        _, waktu_seq = sequential.jalankan_sequential(n)
        throughput_seq = n / waktu_seq
        print(f"Sequential     : {waktu_seq:.4f} detik | throughput {throughput_seq:.2f} req/s")

        _, waktu_thread = multithread.jalankan_multithread(n)
        throughput_thread = n / waktu_thread
        speedup_thread = waktu_seq / waktu_thread
        print(f"Multithreading : {waktu_thread:.4f} detik | throughput {throughput_thread:.2f} req/s | speedup {speedup_thread:.2f}x")

        _, waktu_async = async_version.jalankan_asyncio(n)
        throughput_async = n / waktu_async
        speedup_async = waktu_seq / waktu_async
        print(f"Asyncio        : {waktu_async:.4f} detik | throughput {throughput_async:.2f} req/s | speedup {speedup_async:.2f}x")

        hasil_semua.append({"jumlah_request": n, "pendekatan": "sequential",
                             "waktu_detik": round(waktu_seq, 4), "throughput": round(throughput_seq, 2),
                             "speedup": 1.0})
        hasil_semua.append({"jumlah_request": n, "pendekatan": "multithreading",
                             "waktu_detik": round(waktu_thread, 4), "throughput": round(throughput_thread, 2),
                             "speedup": round(speedup_thread, 2)})
        hasil_semua.append({"jumlah_request": n, "pendekatan": "asyncio",
                             "waktu_detik": round(waktu_async, 4), "throughput": round(throughput_async, 2),
                             "speedup": round(speedup_async, 2)})

    return hasil_semua


def simpan_csv(hasil_semua):
    with open(OUTPUT_CSV, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["jumlah_request", "pendekatan", "waktu_detik", "throughput", "speedup"])
        writer.writeheader()
        writer.writerows(hasil_semua)
    print(f"\nHasil disimpan ke {OUTPUT_CSV}")


if __name__ == "__main__":
    hasil_semua = jalankan_benchmark()
    simpan_csv(hasil_semua)