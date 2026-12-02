#!/usr/bin/env python3
"""Search FM stations (ANE, Appendix A) in stations.db.

The database keeps its original Spanish table and column names, so the SQL below uses them.

Examples:
    python search_stations.py --municipality leticia
    python search_stations.py --department antioquia --municipality "santa fe"
    python search_stations.py --dane 05001
    python search_stations.py --municipality medellin --exact
"""
import argparse
import os
import sqlite3
import sys
import unicodedata


def normalize(text):
    """Upper case without accents (same as the *_norm columns written by the extractor)."""
    nfd = unicodedata.normalize("NFD", text.strip())
    return "".join(c for c in nfd if not unicodedata.combining(c)).upper()


def build_query(args):
    where, params = [], []
    if args.municipality:
        if args.exact:
            where.append("e.division_norm = ?")
            params.append(normalize(args.municipality))
        else:
            where.append("e.division_norm LIKE ?")
            params.append(f"%{normalize(args.municipality)}%")
    if args.department:
        if args.exact:
            where.append("e.departamento_norm = ?")
            params.append(normalize(args.department))
        else:
            where.append("e.departamento_norm LIKE ?")
            params.append(f"%{normalize(args.department)}%")
    if args.dane:
        dane = args.dane.strip()
        where.append("(e.codigo_dane = ? OR EXISTS (SELECT 1 FROM area_servicio a "
                     "WHERE a.emisora_id = e.id AND a.codigo_dane = ?))")
        params += [dane, dane]
    sql = ("SELECT e.* FROM emisoras e WHERE " + " AND ".join(where) +
           " ORDER BY e.departamento_norm, e.division_norm, e.frecuencia_mhz, e.id")
    return sql, params


def fmt(value, unit=""):
    if value is None:
        return "—"
    return f"{value:g} {unit}".strip() if isinstance(value, float) else f"{value} {unit}".strip()


def print_station(i, r):
    codes = (r["codigos_dane_servicio"] or "").split("|") if r["codigos_dane_servicio"] else []
    area = ", ".join(codes) if codes else "—"
    print(f"[{i}] {r['division_territorial']} ({r['departamento']}) – {r['tipo_division']} "
          f"– DANE {r['codigo_dane']}")
    print(f"    Class: {fmt(r['clase_estacion'])} | Frequency: {fmt(r['frecuencia_mhz'], 'MHz')} "
          f"| Power: {fmt(r['potencia_kw'], 'kW')}")
    print(f"    Status: {fmt(r['estado_canal'])} | Link: {fmt(r['frecuencia_enlace_mhz'], 'MHz')} "
          f"| Call sign: {fmt(r['distintivo_llamada'])}")
    print(f"    Service area: {fmt(r['num_divisiones_servicio'])} division(s): {area} "
          f"| Page: {r['pagina']}")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--municipality", help="municipality or territorial division")
    ap.add_argument("--department")
    ap.add_argument("--dane", help="DANE code (of the station or of its service area)")
    ap.add_argument("--exact", action="store_true",
                    help="exact match instead of partial (LIKE %%text%%)")
    ap.add_argument("--db", default="stations.db")
    args = ap.parse_args()

    if not (args.municipality or args.department or args.dane):
        ap.error("at least one filter is required: --municipality, --department or --dane")
    if not os.path.exists(args.db):
        print(f"{args.db} does not exist.", file=sys.stderr)
        return 2

    con = sqlite3.connect(f"file:{args.db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        sql, params = build_query(args)
        rows = con.execute(sql, params).fetchall()
    finally:
        con.close()

    if not rows:
        print("No matches.")
        return 1
    for i, r in enumerate(rows, 1):
        print_station(i, r)
        print()
    print(f"Total results: {len(rows)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
