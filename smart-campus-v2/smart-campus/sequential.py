"""
sequential.py
Baseline pemrosesan request secara sequential (satu per satu, berurutan).
Dipakai sebagai pembanding utama untuk multithread.py dan async_version.py.

Setiap request disimulasikan punya proses I/O (misal: kirim ke unit server,
tulis ke database) yang memakan waktu SIMULASI_IO_DETIK. Sequential harus
menunggu satu request selesai (termasuk I/O-nya) sebelum memproses request
berikutnya, sehingga totalnya jadi lambat kalau request-nya banyak.
"""

import time
import random
import models

SIMULASI_IO_DETIK = 0.01  # simulasi delay I/O per request (network/disk)


def generate_fake_requests(n):
    """Bikin n request mahasiswa acak untuk keperluan simulasi/benchmark."""
    jenis_list = list(models.LAYANAN_KE_UNIT.keys())
    requests = []
    for i in range(n):
        nim = f"2021{random.randint(100000, 999999)}"
        jenis = random.choice(jenis_list)
        keperluan = f"pengajuan {jenis} #{i}"
        requests.append(models.buat_request(nim, jenis, keperluan))
    return requests


def proses_satu_request(request):
    """Proses satu request + simulasi I/O (network/disk write)."""
    hasil = models.proses_request(request)
    time.sleep(SIMULASI_IO_DETIK)  # simulasi tunggu I/O
    return hasil


def jalankan_sequential(n):
    """Proses n request satu-satu secara berurutan. Return (hasil, waktu_detik)."""
    requests = generate_fake_requests(n)

    mulai = time.perf_counter()
    hasil = [proses_satu_request(r) for r in requests]
    selesai = time.perf_counter()

    waktu = selesai - mulai
    return hasil, waktu


if __name__ == "__main__":
    N = 100
    hasil, waktu = jalankan_sequential(N)
    print(f"Sequential: {N} request diproses dalam {waktu:.4f} detik")
    print(f"Throughput: {N / waktu:.2f} request/detik")
    print("Contoh hasil pertama:", hasil[0])