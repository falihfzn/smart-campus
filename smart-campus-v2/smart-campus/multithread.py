"""
multithread.py
Pemrosesan request menggunakan threading: setiap request ditangani oleh
thread tersendiri secara bersamaan.

Bagian ini juga mendemonstrasikan race condition pada counter nomor
antrian (Tantangan 1 di rancangan project) dan solusinya menggunakan
threading.Lock().

PENTING soal desain Lock: Lock hanya membungkus proses pembuatan nomor
antrian (models.proses_request), yang cepat. Simulasi I/O (time.sleep)
sengaja diletakkan DI LUAR Lock, supaya thread lain tetap bisa jalan
bersamaan saat satu thread "menunggu I/O". Kalau Lock membungkus semuanya
termasuk I/O, threading tidak akan memberi keuntungan kecepatan sama
sekali dibanding sequential.
"""

import threading
import time
import models
import sequential


def demo_race_condition(n=50):
    """Banyak thread minta nomor antrian BERSAMAAN tanpa Lock.
    Karena models.QueueCounter sengaja tidak thread-safe, ini bisa
    menghasilkan nomor antrian duplikat."""
    models.antrian_counter.value = 1
    hasil_nomor = []

    def worker():
        nomor = models.generate_nomor_antrian()
        hasil_nomor.append(nomor)

    threads = [threading.Thread(target=worker) for _ in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    unik = len(set(hasil_nomor))
    duplikat = len(hasil_nomor) - unik
    print(f"[TANPA LOCK]  {n} thread -> {unik} nomor unik, {duplikat} duplikat")
    return duplikat


def demo_race_condition_fixed(n=50):
    """Sama seperti demo_race_condition, tapi akses ke generate_nomor_antrian()
    dilindungi threading.Lock() -> tidak ada lagi nomor duplikat."""
    models.antrian_counter.value = 1
    hasil_nomor = []
    lock = threading.Lock()

    def worker():
        with lock:
            nomor = models.generate_nomor_antrian()
        hasil_nomor.append(nomor)

    threads = [threading.Thread(target=worker) for _ in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    unik = len(set(hasil_nomor))
    duplikat = len(hasil_nomor) - unik
    print(f"[DENGAN LOCK] {n} thread -> {unik} nomor unik, {duplikat} duplikat")
    return duplikat


def jalankan_multithread(n):
    """Proses n request secara paralel, satu thread per request.
    Return (hasil, waktu_detik)."""
    requests = sequential.generate_fake_requests(n)
    counter_lock = threading.Lock()
    hasil = [None] * n

    def worker(index, request):
        with counter_lock:
            hasil_proses = models.proses_request(request)
        time.sleep(sequential.SIMULASI_IO_DETIK)  # simulasi I/O, di luar Lock
        hasil[index] = hasil_proses

    mulai = time.perf_counter()
    threads = [threading.Thread(target=worker, args=(i, r)) for i, r in enumerate(requests)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    selesai = time.perf_counter()

    waktu = selesai - mulai
    return hasil, waktu


if __name__ == "__main__":
    print("=== Demo Race Condition ===")
    demo_race_condition(n=50)
    demo_race_condition_fixed(n=50)

    print("\n=== Benchmark Multithreading ===")
    N = 100
    hasil, waktu = jalankan_multithread(N)
    print(f"Multithreading: {N} request diproses dalam {waktu:.4f} detik")
    print(f"Throughput: {N / waktu:.2f} request/detik")
    print("Contoh hasil pertama:", hasil[0])