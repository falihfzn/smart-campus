"""
storage.py
Baca/tulis data unit dari file JSON (berfungsi sebagai "Node Database").
Setiap unit (akademik, tatausaha, dekan) punya file JSON sendiri di folder data/.

Node database di sini diakses dari BANYAK PROSES python berbeda sekaligus
(unit_akademik.py, unit_tatausaha.py, unit_dekan.py masing-masing proses
sendiri, saling replikasi ke file satu sama lain), bukan cuma banyak thread
dalam satu proses. threading.Lock() saja tidak cukup karena cuma berlaku
dalam satu proses.

Untuk lock LINTAS PROSES, dipakai lock level OS (msvcrt.locking di Windows,
fcntl.flock di Linux/Mac) pada SATU file handle yang dibuka sekali saat
modul di-import, bukan dengan cara bikin-lalu-hapus file ".lock" setiap kali
mau menulis. Alasannya: create/delete file berulang-ulang itu mahal di
Windows (NTFS overhead + antivirus scan tiap file baru dibuat), dan makin
parah kalau banyak proses melakukannya bersamaan di beban tinggi. Lock level
OS ini blocking secara native (menunggu di level kernel, tidak polling
berulang tiap beberapa milidetik) dan otomatis terlepas kalau proses yang
memegangnya crash/mati, jadi tidak ada risiko lock nyangkut permanen.
"""

import json
import os
import sys
import threading
from contextlib import contextmanager

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
UNITS = ["akademik", "tatausaha", "dekan"]

# lock terpisah per unit, buat thread DALAM proses yang sama
_locks = {unit: threading.Lock() for unit in UNITS}

# file handle lock lintas-proses, dibuka sekali per proses per unit
_lock_fds = {}
_lock_fds_guard = threading.Lock()


if sys.platform == "win32":
    import msvcrt

    def _lock_region(fd):
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_LOCK, 1)

    def _unlock_region(fd):
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
else:
    import fcntl

    def _lock_region(fd):
        fcntl.flock(fd, fcntl.LOCK_EX)

    def _unlock_region(fd):
        fcntl.flock(fd, fcntl.LOCK_UN)


def _file_path(unit):
    return os.path.join(DATA_DIR, f"{unit}.json")


def _get_lock_fd(unit):
    """Buka (sekali saja per proses) file handle yang dipakai sebagai
    objek lock lintas-proses untuk satu unit. Dipakai ulang terus,
    tidak pernah dibuat/dihapus berulang seperti skema lama."""
    with _lock_fds_guard:
        if unit not in _lock_fds:
            lock_path = _file_path(unit) + ".lock"
            fd = os.open(lock_path, os.O_CREAT | os.O_RDWR)
            try:
                os.write(fd, b"0")
            except OSError:
                pass
            _lock_fds[unit] = fd
        return _lock_fds[unit]


@contextmanager
def _cross_process_lock(unit):
    fd = _get_lock_fd(unit)
    _lock_region(fd)
    try:
        yield
    finally:
        _unlock_region(fd)


def _atomic_write_json(path, data, max_percobaan=5):
    """Tulis JSON dengan aman: tulis ke file sementara dulu, baru
    os.replace() ke nama file aslinya (atomic di level OS), supaya
    proses lain yang kebetulan baca file ini tidak pernah dapat isi
    yang setengah-tertulis.

    os.replace() di Windows kadang gagal SEMENTARA dengan PermissionError
    kalau file tujuan lagi dipegang proses lain sepersekian detik
    (misal antivirus real-time scan pada file yang baru dibuat).
    Bukan error permanen, jadi di-retry beberapa kali dengan jeda kecil."""
    tmp_path = f"{path}.tmp.{os.getpid()}.{threading.get_ident()}"
    with open(tmp_path, "w") as f:
        json.dump(data, f, indent=2)

    percobaan = 0
    while True:
        percobaan += 1
        try:
            os.replace(tmp_path, path)
            return
        except PermissionError:
            if percobaan >= max_percobaan:
                raise
            import time
            time.sleep(0.05 * percobaan)


def init_storage():
    """Bikin folder data/ dan file JSON kosong tiap unit kalau belum ada."""
    os.makedirs(DATA_DIR, exist_ok=True)
    for unit in UNITS:
        path = _file_path(unit)
        if not os.path.exists(path):
            with open(path, "w") as f:
                json.dump({}, f, indent=2)


def load_data(unit):
    """Baca seluruh isi node database satu unit. Return dict {id: record}."""
    path = _file_path(unit)
    with _locks[unit]:
        if not os.path.exists(path):
            return {}
        with open(path, "r") as f:
            try:
                return json.load(f)
            except json.JSONDecodeError:
                return {}


def save_data(unit, data):
    """Timpa seluruh isi node database satu unit."""
    path = _file_path(unit)
    with _locks[unit]:
        with _cross_process_lock(unit):
            _atomic_write_json(path, data)


def upsert_record(unit, record):
    """Simpan satu record: insert baru kalau id belum ada, update kalau sudah ada.
    record wajib punya field 'id'. Read-modify-write dilindungi lock ganda
    (threading.Lock untuk thread dalam proses yang sama, lock level OS untuk
    lintas proses) supaya tidak ada update yang hilang saat beberapa unit
    server menulis ke file yang sama secara bersamaan."""
    path = _file_path(unit)
    with _locks[unit]:
        with _cross_process_lock(unit):
            if os.path.exists(path):
                with open(path, "r") as f:
                    try:
                        data = json.load(f)
                    except json.JSONDecodeError:
                        data = {}
            else:
                data = {}

            data[record["id"]] = record
            _atomic_write_json(path, data)


def get_record(unit, record_id):
    data = load_data(unit)
    return data.get(record_id)


init_storage()


if __name__ == "__main__":
    contoh = {
        "id": "test-001",
        "nim": "2021530001",
        "jenis_layanan": "krs",
        "status": "pending",
    }
    upsert_record("akademik", contoh)
    print(get_record("akademik", "test-001"))