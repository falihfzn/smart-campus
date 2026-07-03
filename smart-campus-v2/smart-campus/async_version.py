"""
async_version.py
Pemrosesan request menggunakan asyncio: non-blocking dengan event loop,
cocok untuk operasi yang banyak menunggu seperti I/O dan komunikasi jaringan.

Catatan soal race condition: asyncio berjalan di satu thread (single-threaded,
cooperative concurrency). Perpindahan antar coroutine HANYA terjadi di titik
`await`. Karena models.generate_nomor_antrian() tidak mengandung `await`,
pemanggilannya otomatis atomik terhadap coroutine lain -> tidak perlu Lock
seperti di multithread.py. Ini beda penting untuk dibahas di analisis tantangan.
"""

import asyncio
import time
import models
import sequential


async def proses_satu_request_async(request):
    """Proses satu request + simulasi I/O non-blocking (asyncio.sleep)."""
    hasil = models.proses_request(request)
    await asyncio.sleep(sequential.SIMULASI_IO_DETIK)  # simulasi tunggu I/O, non-blocking
    return hasil


async def _jalankan_semua(requests):
    tugas = [proses_satu_request_async(r) for r in requests]
    return await asyncio.gather(*tugas)


def jalankan_asyncio(n):
    """Proses n request secara paralel menggunakan asyncio.
    Return (hasil, waktu_detik)."""
    requests = sequential.generate_fake_requests(n)

    mulai = time.perf_counter()
    hasil = asyncio.run(_jalankan_semua(requests))
    selesai = time.perf_counter()

    waktu = selesai - mulai
    return hasil, waktu


if __name__ == "__main__":
    N = 100
    hasil, waktu = jalankan_asyncio(N)
    print(f"Asyncio: {N} request diproses dalam {waktu:.4f} detik")
    print(f"Throughput: {N / waktu:.2f} request/detik")
    print("Contoh hasil pertama:", hasil[0])