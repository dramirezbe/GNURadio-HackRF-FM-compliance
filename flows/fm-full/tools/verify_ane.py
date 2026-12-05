#!/usr/bin/env python3
"""Headless checks for the read-only ANE FM catalog comparison.

Run from flows/fm-full after the GRC blocks have been built:
    uv run python tools/verify_ane.py

No Qt widget or audio sink is constructed. This focuses on catalog loading,
candidate persistence and the comparison fields carried in record blocks.
"""

import json
import sqlite3
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "generated"))


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def channel(freq, usable=True, presence=1.0):
    return (round(freq * 10), usable, presence)


def make_catalog(path):
    """Small catalog including range, area-service and co-frequency edges."""
    with sqlite3.connect(path) as db:
        db.executescript("""
            CREATE TABLE emisoras (
              id INTEGER PRIMARY KEY, clase_estacion TEXT, departamento TEXT,
              division_territorial TEXT, tipo_division TEXT, codigo_dane TEXT,
              frecuencia_mhz REAL, potencia_kw REAL, estado_canal TEXT,
              frecuencia_enlace_mhz REAL, distintivo_llamada TEXT,
              num_divisiones_servicio INTEGER, codigos_dane_servicio TEXT, pagina INTEGER,
              departamento_norm TEXT, division_norm TEXT
            );
            CREATE TABLE area_servicio (emisora_id INTEGER, codigo_dane TEXT);
        """)
        rows = [
            (1, "ASIGNADO", "17001", 95.7, "LOCAL95"),
            (2, "PROYECTADO", "17001", 103.2, "PROJ103"),
            (3, "ASIGNADO", "05001", 100.0, "NAT100A"),
            (4, "ASIGNADO", "11001", 100.0, "NAT100B"),
            (5, "ASIGNADO", "76001", 100.0, "NAT100C"),
            (6, "ASIGNADO", "08001", 100.0, "NAT100D"),
            (7, "ASIGNADO", "13001", 100.0, "NAT100E"),
            (8, "ASIGNADO", "05001", 88.0, "LOWEDGE"),
            (9, "ASIGNADO", "05001", 87.9, "BELOW"),
            (10, "ASIGNADO", "05001", 107.9, "HIGHEDGE"),
            (11, "ASIGNADO", "05001", 108.0, "ABOVE"),
            (12, "ASIGNADO", "05001", 101.1, "AREALOC"),
            (13, "ASIGNADO", "05001", 101.1, "SAMEFREQ"),
        ]
        for ident, status, dane, freq, call in rows:
            db.execute("""INSERT INTO emisoras
                (id, clase_estacion, codigo_dane, frecuencia_mhz, estado_canal,
                 frecuencia_enlace_mhz, distintivo_llamada, potencia_kw)
                 VALUES (?, 'FM', ?, ?, ?, 999.9, ?, 1.0)""",
                       (ident, dane, freq, status, call))
        db.execute("INSERT INTO area_servicio VALUES (12, '17001')")


def expected(result, state, count, local):
    check(result["ane_match"] == state,
          f"expected state {state}, got {result['ane_match']!r}")
    check(result["ane_candidate_count"] == count,
          f"expected candidate count {count}, got {result['ane_candidate_count']!r}")
    check(result["ane_local_matches"] == local,
          f"unexpected local matches: {result['ane_local_matches']!r}")


def verify_fixture():
    from fm_ane import AneComparison

    with tempfile.TemporaryDirectory(prefix="fm-full-ane-") as tmp:
        path = Path(tmp) / "catalog.db"
        make_catalog(path)
        queries = []
        open_sqlite = sqlite3.connect

        def connect(path_uri, **kwargs):
            check(kwargs.get("uri") and path_uri.endswith("?mode=ro"), "catalog was not opened read-only")
            connection = open_sqlite(path_uri, **kwargs)
            connection.set_trace_callback(queries.append)
            return connection

        with patch.object(sqlite3, "connect", side_effect=connect) as opened:
            comparison = AneComparison.from_sqlite(path, site_dane="17001")
        check(opened.call_count == 1 and len(queries) == 1 and "e.frecuencia_mhz >= 88" in queries[0]
              and "e.frecuencia_mhz < 108" in queries[0] and "frecuencia_enlace_mhz" not in queries[0],
              f"expected one FM-only broadcast-frequency query, got {queries!r}")
        # Startup owns the only database read. Subsequent queries must come
        # from the in-memory index; removing the file makes accidental SQL fail.
        path.unlink()

        first = comparison.for_block(0, 100, [
            channel(95.7), channel(103.2), channel(100.0), channel(101.1),
            channel(99.9), channel(88.0), channel(107.9), channel(87.9),
            channel(108.0), channel(105.0, usable=False),
        ])
        expected(first[957], "local", None, first[957]["ane_local_matches"])
        check(first[957]["ane_local_matches"][0]["status"] == "ASIGNADO", "95.7 local assignment missing")
        check(first[1032]["ane_local_matches"][0]["status"] == "PROYECTADO", "103.2 projected local missing")
        expected(first[1000], "pending", None, [])
        expected(first[1011], "local", None, first[1011]["ane_local_matches"])
        check(len(first[1011]["ane_local_matches"]) == 1, "area-service local match was dropped")
        expected(first[999], "pending", None, [])
        check(first[1050]["ane_match"] == "not_evaluated", "unusable edge channel was evaluated")

        second = comparison.for_block(1, 100, [channel(100.0), channel(99.9), channel(88.0), channel(107.9),
                                              channel(87.9), channel(108.0)])
        expected(second[1000], "national_candidates", 5, [])
        expected(second[999], "no_catalog_match", 0, [])
        expected(second[880], "national_candidates", 1, [])
        expected(second[1079], "national_candidates", 1, [])
        expected(second[879], "no_catalog_match", 0, [])
        expected(second[1080], "no_catalog_match", 0, [])
        third = comparison.for_block(2, 100, [channel(100.0, presence=0.49), channel(99.9, presence=0.49)])
        check(third[1000]["ane_match"] == "pending", "low presence did not reset candidate streak")
        check(third[999]["ane_match"] == "pending", "low presence did not reset unknown-frequency streak")
        fourth = comparison.for_block(3, 100, [channel(100.0), channel(99.9)])
        check(fourth[1000]["ane_match"] == "pending", "first qualifying block after reset confirmed too early")
        check(fourth[999]["ane_match"] == "pending", "first unknown-frequency block after reset confirmed too early")
        fifth = comparison.for_block(4, 100, [channel(100.0), channel(99.9)])
        expected(fifth[1000], "national_candidates", 5, [])
        expected(fifth[999], "no_catalog_match", 0, [])

        # Incomplete, missing and unusable blocks break the confirmation run.
        c = AneComparison.from_sqlite(ROOT / "db_ANE" / "stations.db", site_dane="17001")
        a = c.for_block(0, 100, [channel(100.0)])[1000]
        check(a["ane_match"] == "pending", "first transient candidate was not pending")
        check(c.for_block(2, 100, [channel(100.0)])[1000]["ane_match"] == "pending",
              "gap did not reset streak")
        check(c.for_block(3, 99, [channel(100.0)])[1000]["ane_match"] == "pending",
              "partial block incorrectly confirmed candidate")
        check(c.for_block(4, 100, [channel(100.0)])[1000]["ane_match"] == "pending",
              "partial block did not reset streak")
        actual = c.for_block(5, 100, [channel(100.0)])[1000]
        check(actual["ane_match"] == "national_candidates" and actual["ane_candidate_count"] == 5,
              "real catalog should have five 100.0 MHz national candidates")
        expected(c.for_block(6, 100, [channel(100.0, presence=0)])[1000], "not_evaluated", None, [])
        expected(c.for_block(7, 100, [channel(100.0)])[1000], "pending", None, [])
        expected(c.for_block(8, 100, [channel(100.0, usable=False)])[1000], "not_evaluated", None, [])
        expected(c.for_block(9, 100, [channel(100.0)])[1000], "pending", None, [])
        c.for_block(10, 100, [])
        expected(c.for_block(11, 100, [channel(100.0)])[1000], "pending", None, [])
        print("PASS  in-memory SQLite range, local/co-frequency joins, candidate persistence and resets")


def verify_unavailable_states():
    from fm_ane import AneComparison

    absent = AneComparison.from_sqlite(Path("/definitely/missing/fm-full-catalog.db"), site_dane="17001")
    result = absent.for_block(0, 10, [channel(95.7)])[957]
    check(result["ane_match"] == "catalog_unavailable", "missing database was not marked unavailable")
    with tempfile.TemporaryDirectory(prefix="fm-full-ane-bad-") as tmp:
        bad = Path(tmp) / "bad.db"
        bad.write_bytes(b"not a sqlite database")
        broken = AneComparison.from_sqlite(bad, site_dane="17001")
        check(broken.for_block(0, 10, [channel(95.7)])[957]["ane_match"] == "catalog_unavailable",
              "corrupt database was not marked unavailable")
        empty = Path(tmp) / "empty.db"
        make_catalog(empty)
        with sqlite3.connect(empty) as db:
            db.execute("DELETE FROM emisoras")
        readable_empty = AneComparison.from_sqlite(empty, site_dane="17001")
        one = readable_empty.for_block(0, 100, [channel(99.9)])[999]
        two = readable_empty.for_block(1, 100, [channel(99.9)])[999]
        check(one["ane_match"] == "pending" and two["ane_match"] == "no_catalog_match"
              and two["ane_candidate_count"] == 0, "readable empty catalog was confused with unavailable")
    print("PASS  absent and corrupt catalogs remain unavailable without failing comparison")


def verify_record_payload():
    """Emit a real ``record_block`` PMT and compare it with its NDJSON rows."""
    import pmt
    from fm_records_join import blk

    with tempfile.TemporaryDirectory(prefix="fm-full-ane-record-") as tmp:
        catalog = Path(tmp) / "catalog.db"
        make_catalog(catalog)
        stations = Path(tmp) / "stations.json"
        stations.write_text('{"stations": []}', encoding="utf-8")
        block = blk(source="synth", centre_hz=97_700_000, sample_rate=20_000_000,
                    stations_file=str(stations), work=str(Path(tmp) / "run"),
                    run_id="20261204_000000_synth", ane_catalog_file=str(catalog))

        rows = [
            (100.0, True, 0.8), (103.2, True, 0.0),
            (105.7, False, 0.8), (99.9, True, 0.8),
        ]
        by_field = {
            "freq_mhz": [row[0] for row in rows], "usable": [row[1] for row in rows],
            "detection_fraction": [row[2] for row in rows],
            "channel_power_dbfs": [-40.0] * len(rows), "local_floor_dbfs": [-60.0] * len(rows),
            "threshold_db": [3.0] * len(rows), "margin_db": [20.0] * len(rows),
            "obw_khz": [None, None, None, 150.0],
            "obw_status": ["invalid_low_margin", "not_measured", "not_measured", "ok"],
            "windows": 100,
        }
        block._psd[0] = by_field
        block._emit(0)
        message = pmt.to_python(block.last_record_block)
        check(message["block_index"] == 0, "record_block PMT lost its index")
        emitted = {round(record["freq_mhz"] * 10): record for record in message["records"]}
        check(emitted[1000]["ane_match"] == "pending", "first block national candidate not pending")
        block._psd[1] = dict(by_field)
        block._emit(1)
        message = pmt.to_python(block.last_record_block)
        emitted = {round(record["freq_mhz"] * 10): record for record in message["records"]}
        check(emitted[1000]["ane_match"] == "national_candidates" and
              emitted[1000]["ane_candidate_count"] == 5, "record_block lacks national candidate count")
        check(emitted[1032]["ane_match"] == "local" and emitted[1032]["ane_local_matches"][0]["status"] == "PROYECTADO",
              "record_block lacks local projected match")
        check(emitted[1057]["ane_match"] == "not_evaluated", "record_block evaluated receiver edge")
        check(emitted[999]["ane_match"] == "no_catalog_match", "record_block unknown frequency state missing")
        ndjson = [json.loads(line) for line in (Path(tmp) / "run" / "records.ndjson").read_text().splitlines()]
        last_rows = [row for row in ndjson if row["block_index"] == 1]
        from_ndjson = {round(row["freq_mhz"] * 10): row for row in last_rows}
        for key in (1000, 1032, 1057, 999):
            for field in ("ane_match", "ane_candidate_count", "ane_local_matches"):
                check(from_ndjson[key][field] == emitted[key][field],
                      f"record_block and NDJSON disagree at {key}/{field}")
        check(all(type(record["detection_fraction"]) in (int, float) for record in emitted.values()),
              "record payload contains an unexpected detection fraction")
    print("PASS  actual record_block PMT and NDJSON agree for projected, national, unknown and edge records")


if __name__ == "__main__":
    verify_fixture()
    verify_unavailable_states()
    verify_record_payload()
