"""
unit_tatausaha.py
Socket server Unit Tata Usaha: menangani layanan surat aktif dan legalisir.
Berjalan di port sendiri (lihat models.UNIT_PORTS).
"""

import socket
import threading

import models
import replication
import netutil

UNIT_NAME = "tatausaha"
HOST = models.UNIT_HOST
PORT = models.UNIT_PORTS[UNIT_NAME]

# tiap koneksi masuk ditangani thread sendiri (lihat jalankan_server), jadi
# generate nomor antrian wajib dibungkus Lock supaya tidak race (lihat
# models.QueueCounter dan demo di multithread.py soal ini). Tanpa Lock,
# dua mahasiswa yang connect bersamaan bisa dapat nomor_antrian yang sama
# -> id record-nya sama -> satu record saling menimpa yang lain.
_lock_antrian = threading.Lock()


def tangani_request(request_data):
    request = models.buat_request(
        request_data["nim"],
        request_data["jenis_layanan"],
        request_data["keperluan"],
    )
    with _lock_antrian:
        hasil = models.proses_request(request)
    direplikasi_ke = replication.create_record(hasil)

    return {
        "status": "ok",
        "nim": hasil["nim"],
        "jenis_layanan": hasil["jenis_layanan"],
        "nomor_antrian": hasil["nomor_antrian"],
        "estimasi_menit": hasil["estimasi_menit"],
        "unit": hasil["unit"],
        "direplikasi_ke": direplikasi_ke,
    }


def tangani_koneksi(conn, addr):
    try:
        request_data = netutil.recv_json(conn)
        if request_data is None:
            return
        print(f"[{UNIT_NAME}] Request dari {addr}: {request_data}")
        response = tangani_request(request_data)
        netutil.send_json(conn, response)
    except Exception as e:
        netutil.send_json(conn, {"status": "error", "pesan": str(e)})
    finally:
        conn.close()


def jalankan_server():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, PORT))
    server.listen(256)
    print(f"[{UNIT_NAME}] Server jalan di {HOST}:{PORT}")

    while True:
        conn, addr = server.accept()
        thread = threading.Thread(target=tangani_koneksi, args=(conn, addr))
        thread.start()


if __name__ == "__main__":
    jalankan_server()