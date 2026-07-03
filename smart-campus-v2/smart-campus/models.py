"""
models.py
Struktur data dan fungsi inti Sistem Antrian Layanan Akademik Terpadu.
Dipakai bareng sequential.py, multithread.py, async_version.py,
dan ketiga unit server.
"""

import time
import random

# Pemetaan jenis layanan ke unit yang menangani
LAYANAN_KE_UNIT = {
    "krs": "akademik",
    "transkrip": "akademik",
    "surat_aktif": "tatausaha",
    "legalisir": "tatausaha",
    "cuti": "dekan",
    "dispensasi": "dekan",
}

PRIORITAS_LAYANAN = {
    "krs": 1,              # Prioritas Tinggi
    "surat_aktif": 2,       # Prioritas Sedang
    "legalisir": 2,         # Prioritas Sedang
    "transkrip": 3,          # Prioritas Normal
    "cuti": 3,               # Prioritas Normal
    "dispensasi": 3,          # Prioritas Normal
}

# Rentang estimasi waktu layanan dalam menit, per jenis layanan
ESTIMASI_WAKTU = {
    "krs": (2, 5),
    "transkrip": (5, 10),
    "surat_aktif": (3, 7),
    "legalisir": (5, 15),
    "cuti": (10, 20),
    "dispensasi": (10, 20),
}

UNIT_HOST = "127.0.0.1"
UNIT_PORTS = {
    "akademik": 6001,
    "tatausaha": 6002,
    "dekan": 6003,
}
GATEWAY_PORT = 6000

class QueueCounter:
    """Counter nomor antrian.

    Sengaja TIDAK thread-safe secara default. Ada jeda kecil di antara
    baca dan tulis nilai, biar race condition kelihatan jelas kalau
    dipanggil dari banyak thread tanpa Lock. Dipakai buat demo
    "sebelum vs sesudah Lock" di multithread.py.
    """

    def __init__(self, start=1):
        self.value = start

    def next(self):
        current = self.value
        time.sleep(0.0001)
        self.value = current + 1
        return current


antrian_counter = QueueCounter()


def generate_nomor_antrian():
    return antrian_counter.next()


def hitung_estimasi_waktu(jenis_layanan):
    rentang = ESTIMASI_WAKTU.get(jenis_layanan, (5, 10))
    return random.randint(*rentang)


def buat_request(nim, jenis_layanan, keperluan):
    return {
        "nim": nim,
        "jenis_layanan": jenis_layanan,
        "keperluan": keperluan,
        "timestamp": time.time(),
    }

def proses_request(request):
    """Proses satu request: kasih nomor antrian, estimasi waktu, unit tujuan.
    Dipanggil dari sequential, multithread, asyncio, maupun unit server."""
    nomor = generate_nomor_antrian()
    estimasi = hitung_estimasi_waktu(request["jenis_layanan"])
    unit = LAYANAN_KE_UNIT.get(request["jenis_layanan"], "unknown")
    record_id = f"{unit}-{nomor}-{int(request['timestamp'] * 1000)}"

    return {
        "id": record_id,
        "nim": request["nim"],
        "jenis_layanan": request["jenis_layanan"],
        "keperluan": request["keperluan"],
        "unit": unit,
        "nomor_antrian": nomor,
        "estimasi_menit": estimasi,
        "status": "pending",
        "timestamp": request["timestamp"],
    }


if __name__ == "__main__":
    r = buat_request("2021530001", "krs", "pengisian KRS semester ganjil")
    print(proses_request(r))