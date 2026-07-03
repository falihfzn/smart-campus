"""
client.py
Simulasi mahasiswa: connect ke gateway server, kirim request layanan
akademik (NIM, jenis layanan, keperluan), lalu terima balasan berupa
nomor antrian dan estimasi waktu layanan.

Bisa dipakai dua cara:
1. Kirim satu request manual lewat argumen command line.
2. Simulasikan banyak "mahasiswa" connect bersamaan ke gateway (mirip
   kondisi nyata saat periode KRS), pakai --simulasi N.
"""

import argparse
import random
import socket
import threading
import time

import models
import netutil

HOST = models.UNIT_HOST
PORT = models.GATEWAY_PORT


def kirim_request(nim, jenis_layanan, keperluan, timeout=90):
    """Kirim satu request ke gateway, return balasannya (dict)."""
    request_data = {
        "nim": nim,
        "jenis_layanan": jenis_layanan,
        "keperluan": keperluan,
    }
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(timeout)
        sock.connect((HOST, PORT))
        netutil.send_json(sock, request_data)
        return netutil.recv_json(sock)


def _mahasiswa_acak(index):
    jenis_list = list(models.LAYANAN_KE_UNIT.keys())
    nim = f"2021{random.randint(100000, 999999)}"
    jenis = random.choice(jenis_list)
    keperluan = f"pengajuan {jenis} #{index}"
    return nim, jenis, keperluan


def simulasikan_banyak_client(jumlah):
    """Simulasikan `jumlah` mahasiswa connect ke gateway secara bersamaan,
    tiap mahasiswa jalan di thread-nya sendiri. Dipakai buat menguji
    queue-based load balancing di gateway.py saat lonjakan request."""
    hasil = [None] * jumlah
    gagal = [0]
    lock = threading.Lock()

    def worker(i):
        nim, jenis, keperluan = _mahasiswa_acak(i)
        try:
            response = kirim_request(nim, jenis, keperluan)
            hasil[i] = response
        except (ConnectionError, socket.timeout, OSError) as e:
            with lock:
                gagal[0] += 1
            hasil[i] = {"status": "error", "pesan": f"{type(e).__name__}: {e}"}

    mulai = time.perf_counter()
    threads = [threading.Thread(target=worker, args=(i,)) for i in range(jumlah)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    selesai = time.perf_counter()

    waktu = selesai - mulai
    berhasil = jumlah - gagal[0]
    print(f"\n[client] Simulasi {jumlah} mahasiswa selesai dalam {waktu:.4f} detik")
    print(f"[client] Berhasil: {berhasil} | Gagal: {gagal[0]}")
    if waktu > 0:
        print(f"[client] Throughput: {berhasil / waktu:.2f} request/detik")

    if gagal[0] > 0:
        from collections import Counter
        tipe_error = Counter(
            h["pesan"] for h in hasil if h and h.get("status") == "error"
        )
        print("[client] Rincian error:")
        for pesan, jumlah_error in tipe_error.most_common():
            print(f"    {jumlah_error}x  {pesan}")

    return hasil, waktu


def main():
    parser = argparse.ArgumentParser(description="Simulasi client mahasiswa untuk Smart Campus")
    parser.add_argument("--nim", type=str, help="NIM mahasiswa")
    parser.add_argument("--jenis", type=str, choices=list(models.LAYANAN_KE_UNIT.keys()),
                         help="Jenis layanan yang diminta")
    parser.add_argument("--keperluan", type=str, default="", help="Keterangan keperluan")
    parser.add_argument("--simulasi", type=int, default=0,
                         help="Jalankan simulasi N mahasiswa connect bersamaan ke gateway")

    args = parser.parse_args()

    if args.simulasi > 0:
        simulasikan_banyak_client(args.simulasi)
        return

    if not args.nim or not args.jenis:
        print("Gunakan --nim dan --jenis untuk kirim satu request, "
              "atau --simulasi N untuk simulasi banyak mahasiswa.")
        print("Contoh: python client.py --nim 2021530001 --jenis krs --keperluan \"tambah mata kuliah\"")
        return

    response = kirim_request(args.nim, args.jenis, args.keperluan or f"pengajuan {args.jenis}")
    print("Balasan dari gateway:", response)


if __name__ == "__main__":
    main()