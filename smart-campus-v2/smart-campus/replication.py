"""
replication.py
Simulasi replikasi data antar node database (akademik, tatausaha, dekan).

Setiap kali ada perubahan (insert/update) pada satu node, perubahan itu
dipropagasi ke 2 node lain sebagai salinan, supaya semua node punya
gambaran data yang sama walau record itu aslinya "milik" unit lain.

Konflik antar node diselesaikan pakai validasi timestamp: replikasi
cuma diterima kalau timestamp-nya lebih baru dari yang sudah tersimpan
di node tujuan (Last-Write-Wins). Ini solusi untuk Tantangan 2
(Inkonsistensi Data Antar Node) di rancangan project.
"""

import time
import storage

ALL_UNITS = storage.UNITS  # ["akademik", "tatausaha", "dekan"]


def replicate(record, source_unit, max_percobaan=3):
    """Propagasi satu record ke node lain selain source_unit.
    Tiap target dicoba independen -- kalau satu target gagal, target
    lain tetap dicoba (tidak saling menjatuhkan). Return list unit
    yang berhasil menerima replikasi."""
    berhasil = []
    for target_unit in ALL_UNITS:
        if target_unit == source_unit:
            continue
        if _replicate_to_dengan_retry(target_unit, record, max_percobaan):
            berhasil.append(target_unit)
    return berhasil


def _replicate_to(target_unit, record):
    """Tulis record ke target_unit kalau timestamp-nya lebih baru
    dari record yang sudah ada (Last-Write-Wins). Return True kalau ditulis."""
    existing = storage.get_record(target_unit, record["id"])

    if existing is not None and existing.get("timestamp", 0) >= record["timestamp"]:
        return False  # data tujuan sudah lebih baru/sama, skip

    storage.upsert_record(target_unit, record)
    return True


def _replicate_to_dengan_retry(target_unit, record, max_percobaan=3):
    """Bungkus _replicate_to dengan retry, supaya kegagalan sementara
    (misal Windows PermissionError sesaat di beban tinggi) tidak
    membuat record gagal direplikasi permanen ke node itu."""
    for percobaan in range(1, max_percobaan + 1):
        try:
            return _replicate_to(target_unit, record)
        except Exception as e:
            if percobaan >= max_percobaan:
                print(f"[replication] GAGAL replikasi {record['id']} ke {target_unit} "
                      f"setelah {max_percobaan}x percobaan: {e}")
                return False
            time.sleep(0.1 * percobaan)


def create_record(record):
    """Simpan record baru di unit asalnya, lalu replikasi ke node lain.
    record wajib sudah lewat models.proses_request() (punya field 'unit')."""
    unit = record["unit"]
    storage.upsert_record(unit, record)
    return replicate(record, source_unit=unit)


def update_status(unit, record_id, new_status):
    """Update status record di unit asal, lalu replikasi ke node lain.
    Dipanggil saat status layanan berubah, misal 'pending' -> 'selesai'."""
    record = storage.get_record(unit, record_id)
    if record is None:
        raise ValueError(f"Record {record_id} tidak ditemukan di unit {unit}")

    record["status"] = new_status
    record["timestamp"] = time.time()

    storage.upsert_record(unit, record)
    direplikasi_ke = replicate(record, source_unit=unit)

    return {
        "record_id": record_id,
        "status_baru": new_status,
        "direplikasi_ke": direplikasi_ke,
    }


if __name__ == "__main__":
    import models

    r = models.buat_request("2021530002", "krs", "tambah mata kuliah")
    hasil_proses = models.proses_request(r)
    direplikasi_ke = create_record(hasil_proses)
    print("Disimpan di unit:", hasil_proses["unit"])
    print("Direplikasi ke:", direplikasi_ke)

    hasil_update = update_status(hasil_proses["unit"], hasil_proses["id"], "selesai")
    print("Hasil update status:", hasil_update)

    print("\nCek isi tiap node:")
    for unit in ALL_UNITS:
        rec = storage.get_record(unit, hasil_proses["id"])
        print(f"  {unit}: {rec['status'] if rec else 'tidak ada'}")