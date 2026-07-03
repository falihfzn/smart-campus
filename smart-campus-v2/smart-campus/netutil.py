"""
netutil.py
Helper untuk kirim/terima pesan JSON lewat socket TCP.
Dipakai bareng oleh gateway.py, unit_akademik.py, unit_tatausaha.py,
unit_dekan.py, dan client.py.

TCP itu stream, bukan message-based, jadi satu pesan JSON bisa datang
terpecah jadi beberapa potongan recv() atau malah nyambung dengan pesan
lain. Untuk itu tiap pesan dibungkus length-prefix: 4 byte pertama berisi
panjang payload JSON (big-endian), baru diikuti payload-nya. Penerima baca
4 byte itu dulu, jadi tahu persis berapa byte JSON yang harus dibaca.
"""

import json
import struct

HEADER_SIZE = 4


def send_json(conn, obj):
    """Kirim satu objek Python sebagai JSON, dibungkus length-prefix."""
    payload = json.dumps(obj).encode("utf-8")
    header = struct.pack(">I", len(payload))
    conn.sendall(header + payload)


def _recv_exact(conn, n):
    """Baca persis n byte dari socket. Return None kalau koneksi
    putus sebelum n byte terkumpul."""
    buf = b""
    while len(buf) < n:
        chunk = conn.recv(n - len(buf))
        if not chunk:
            return None
        buf += chunk
    return buf


def recv_json(conn):
    """Terima satu objek JSON yang dibungkus length-prefix.
    Return None kalau koneksi ditutup sebelum data lengkap diterima."""
    header = _recv_exact(conn, HEADER_SIZE)
    if header is None:
        return None
    (length,) = struct.unpack(">I", header)
    payload = _recv_exact(conn, length)
    if payload is None:
        return None
    return json.loads(payload.decode("utf-8"))
