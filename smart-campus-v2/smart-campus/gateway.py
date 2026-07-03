"""
gateway.py
Server utama (Gateway Server). Menerima semua koneksi dari client
(mahasiswa), lalu meneruskan (routing) request ke unit server yang sesuai
berdasarkan jenis layanan: Unit Akademik, Unit Tata Usaha, atau Unit Dekan.

Solusi untuk Tantangan 3 (Overload Gateway saat Periode KRS): queue-based
load balancing dengan PRIORITAS. Request yang masuk TIDAK langsung
diteruskan satu-satu ke unit server. Gateway menaruh setiap request ke
dalam antrian internal (queue.PriorityQueue) dulu, dikelompokkan
berdasarkan prioritas layanan (models.PRIORITAS_LAYANAN):
    - Prioritas Tinggi : KRS (deadline waktu ketat)
    - Prioritas Sedang : surat aktif, legalisir
    - Prioritas Normal : transkrip, cuti akademik, dispensasi
Request dengan prioritas lebih tinggi (angka lebih kecil) selalu diambil
dan diproses lebih dulu oleh worker, walau request itu masuk belakangan
dibanding request prioritas lebih rendah yang sudah lebih dulu mengantri.

Sekumpulan worker thread (thread pool tetap, jumlahnya dibatasi oleh
JUMLAH_WORKER) mengambil request dari antrian dan meneruskannya ke unit
server. Dengan begitu, walau ribuan mahasiswa connect bersamaan, jumlah
koneksi yang benar-benar aktif ke unit server tetap terkendali (tidak
meledak sejumlah client yang connect), dan gateway sendiri tidak
kewalahan karena antrian menyerap lonjakan request.

Gateway juga mencatat beban (jumlah request yang sedang diproses) per unit
secara real-time, supaya bisa dipantau unit mana yang paling sibuk.
"""

import socket
import threading
import queue
import time

import models
import netutil

HOST = models.UNIT_HOST
PORT = models.GATEWAY_PORT

JUMLAH_WORKER = 30  # ukuran thread pool yang meneruskan request ke unit server

# antrian internal berbasis prioritas: setiap item berupa tuple
# (prioritas, urutan_masuk, conn, addr, request_data).
# PriorityQueue selalu mengeluarkan item dengan nilai tuple TERKECIL dulu,
# jadi prioritas kecil = diproses duluan (1 = tinggi, 3 = normal).
antrian_masuk = queue.PriorityQueue()

# counter buat tie-breaker: kalau 2 request punya prioritas yang SAMA,
# urutan_masuk yang menentukan siapa duluan (FIFO dalam prioritas yang
# sama). Wajib ada karena PriorityQueue butuh cara membandingkan item
# saat prioritasnya sama persis, dan conn/dict tidak bisa dibandingkan
# langsung (bakal TypeError kalau cuma pakai (prioritas, conn, ...)).
_urutan_masuk = 0
_urutan_lock = threading.Lock()

# pelacak beban per unit, buat load-balancing/monitoring
_lock_beban = threading.Lock()
beban_unit = {"akademik": 0, "tatausaha": 0, "dekan": 0}


def _tambah_beban(unit, delta):
    with _lock_beban:
        beban_unit[unit] = beban_unit.get(unit, 0) + delta


def tentukan_unit_tujuan(jenis_layanan):
    return models.LAYANAN_KE_UNIT.get(jenis_layanan)


def teruskan_ke_unit(unit, request_data, max_percobaan=3):
    """Buka koneksi baru ke unit server yang sesuai, kirim request,
    tunggu balasan, lalu kembalikan hasilnya.

    Retry HANYA dilakukan untuk ConnectionRefusedError (server belum
    sempat listen()/accept() koneksi baru, biasanya cuma di detik-detik
    awal startup). TIDAK retry untuk timeout atau ConnectionResetError,
    karena kalau itu terjadi, request KEMUNGKINAN BESAR sudah sempat
    diproses penuh di sisi unit server (nomor antrian sudah keluar, data
    sudah direplikasi) dan cuma respons baliknya yang gagal terkirim.
    Retry di kondisi itu berisiko memproses request yang sama dua kali
    (duplikat), dan di beban tinggi malah menambah beban ke server yang
    sudah lambat -- membuat masalah makin parah (retry storm)."""
    host = models.UNIT_HOST
    port = models.UNIT_PORTS[unit]

    _tambah_beban(unit, 1)
    try:
        percobaan = 0
        while True:
            percobaan += 1
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                    sock.settimeout(30)
                    sock.connect((host, port))
                    netutil.send_json(sock, request_data)
                    return netutil.recv_json(sock)
            except ConnectionRefusedError:
                if percobaan >= max_percobaan:
                    raise
                time.sleep(0.05 * percobaan)
    finally:
        _tambah_beban(unit, -1)


def worker():
    """Loop worker: ambil satu job dari antrian (prioritas tertinggi
    diambil duluan), proses, kirim balasan ke client, lalu ambil job
    berikutnya. Jalan selamanya di background."""
    while True:
        prioritas, urutan, conn, addr, request_data = antrian_masuk.get()
        try:
            jenis_layanan = request_data.get("jenis_layanan")
            unit = tentukan_unit_tujuan(jenis_layanan)

            if unit is None:
                netutil.send_json(conn, {
                    "status": "error",
                    "pesan": f"jenis_layanan '{jenis_layanan}' tidak dikenal",
                })
                continue

            print(f"[gateway] {addr} -> {jenis_layanan} (prioritas {prioritas}) -> unit {unit} "
                  f"(beban unit saat ini: {beban_unit.get(unit, 0)}, "
                  f"antrian gateway: {antrian_masuk.qsize()})")

            response = teruskan_ke_unit(unit, request_data)
            if response is None:
                response = {"status": "error", "pesan": "unit server tidak merespons"}
            netutil.send_json(conn, response)

        except Exception as e:
            try:
                netutil.send_json(conn, {"status": "error", "pesan": str(e)})
            except OSError:
                pass
        finally:
            conn.close()
            antrian_masuk.task_done()


def terima_koneksi(conn, addr):
    """Terima satu koneksi client, baca request JSON-nya, tentukan
    prioritasnya, lalu masukkan ke antrian internal buat diproses worker.
    Ini yang bikin gateway tidak langsung memblokir/kewalahan walau
    banyak client connect sekaligus."""
    global _urutan_masuk
    try:
        request_data = netutil.recv_json(conn)
        if request_data is None:
            conn.close()
            return

        prioritas = models.PRIORITAS_LAYANAN.get(request_data.get("jenis_layanan"), 99)
        with _urutan_lock:
            urutan = _urutan_masuk
            _urutan_masuk += 1

        antrian_masuk.put((prioritas, urutan, conn, addr, request_data))
    except Exception as e:
        try:
            netutil.send_json(conn, {"status": "error", "pesan": str(e)})
        except OSError:
            pass
        conn.close()


def jalankan_gateway():
    for _ in range(JUMLAH_WORKER):
        t = threading.Thread(target=worker, daemon=True)
        t.start()

    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, PORT))
    server.listen(256)
    print(f"[gateway] Server jalan di {HOST}:{PORT} dengan {JUMLAH_WORKER} worker (prioritas aktif)")

    while True:
        conn, addr = server.accept()
        # thread ringan cuma buat nerima data & masukin ke antrian,
        # bukan yang memproses request-nya
        threading.Thread(target=terima_koneksi, args=(conn, addr), daemon=True).start()


if __name__ == "__main__":
    jalankan_gateway()