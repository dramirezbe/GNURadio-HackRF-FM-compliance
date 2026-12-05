"""In-memory, frequency-based comparison with the ANE FM station catalog."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import math
import sqlite3
from typing import Iterable


@dataclass(frozen=True, slots=True)
class _Station:
    ane_id: int
    freq_mhz: float
    status: str | None
    call_sign: str | None
    municipality: str | None
    dane: str | None
    is_local: bool


class AneComparison:
    """A catalog snapshot plus per-channel two-block candidate persistence.

    ``available`` distinguishes a readable empty catalog from a failed load.
    Only integer tenths-of-MHz keys are indexed. Off-raster frequencies are
    not rounded into another channel.
    """

    def __init__(self, *, available: bool, stations: Iterable[_Station] = ()):
        self.available = bool(available)
        self._local: dict[int, list[_Station]] = {}
        self._national: dict[int, list[_Station]] = {}
        for station in stations:
            key = self._raster_key(station.freq_mhz)
            if key is not None:
                index = self._local if station.is_local else self._national
                index.setdefault(key, []).append(station)
        for entries in self._local.values():
            entries.sort(key=lambda s: (s.ane_id, s.freq_mhz))
        self._streaks: dict[int, int] = {}
        self._last_block_index: int | None = None

    @staticmethod
    def _raster_key(frequency: float) -> int | None:
        if not math.isfinite(frequency):
            return None
        tenths = frequency * 10.0
        nearest = round(tenths)
        # Permit floating point representation noise, never snap an actual
        # off-raster database value (for example 107.999 MHz).
        if abs(tenths - nearest) > 1e-7:
            return None
        return int(nearest)

    @classmethod
    def from_sqlite(cls, path, site_dane="17001") -> "AneComparison":
        """Load the broadcast-band projection using a read-only SQLite URI."""
        try:
            db_path = Path(path).expanduser().resolve(strict=True)
            connection = sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True)
            connection.row_factory = sqlite3.Row
            try:
                rows = connection.execute(
                    "SELECT e.id AS ane_id, e.frecuencia_mhz AS freq_mhz, "
                    "e.estado_canal AS status, e.distintivo_llamada AS call_sign, "
                    "e.division_territorial AS municipality, e.codigo_dane AS dane, "
                    "(e.codigo_dane = ? OR EXISTS (SELECT 1 FROM area_servicio a "
                    "WHERE a.emisora_id = e.id AND a.codigo_dane = ?)) AS is_local "
                    "FROM emisoras e "
                    "WHERE e.frecuencia_mhz >= 88 AND e.frecuencia_mhz < 108",
                    (str(site_dane), str(site_dane)),
                ).fetchall()
                stations = [
                    _Station(
                        ane_id=int(row["ane_id"]),
                        freq_mhz=float(row["freq_mhz"]),
                        status=row["status"],
                        call_sign=row["call_sign"],
                        municipality=row["municipality"],
                        dane=row["dane"],
                        is_local=bool(row["is_local"]),
                    )
                    for row in rows
                ]
            finally:
                connection.close()
            return cls(available=True, stations=stations)
        except (OSError, sqlite3.Error, ValueError, TypeError, KeyError):
            return cls(available=False)

    @staticmethod
    def _local_dict(station: _Station) -> dict:
        return {
            "ane_id": station.ane_id,
            "freq_mhz": station.freq_mhz,
            "status": station.status,
            "call_sign": station.call_sign,
            "licensed_in": station.municipality,
            "licensed_dane": station.dane,
        }

    def for_block(self, block_index, window_count, channels):
        """Return comparison records keyed by each supplied integer channel key.

        ``channels`` contains ``(key, usable, detection_fraction)`` tuples.
        A national candidate requires two consecutive complete blocks at 50%+
        detection. Missing keys and incomplete blocks reset its persistence.
        """
        block_index = int(block_index)
        complete = window_count == 100
        consecutive = self._last_block_index is None or block_index == self._last_block_index + 1
        if not complete or not consecutive:
            self._streaks.clear()

        supplied = {}
        for key, usable, fraction in channels:
            if isinstance(key, bool) or not isinstance(key, int):
                continue
            supplied[key] = (bool(usable), fraction)

        result = {}
        next_streaks = {}
        for key, (usable, fraction) in supplied.items():
            if not usable:
                result[key] = {
                    "ane_match": "not_evaluated",
                    "ane_candidate_count": None,
                    "ane_local_matches": [],
                }
                continue
            if not self.available:
                result[key] = {
                    "ane_match": "catalog_unavailable",
                    "ane_candidate_count": None,
                    "ane_local_matches": [],
                }
                continue

            local = self._local.get(key)
            if local:
                result[key] = {
                    "ane_match": "local",
                    "ane_candidate_count": None,
                    "ane_local_matches": [self._local_dict(station) for station in local],
                }
                continue

            observed = fraction is not None and math.isfinite(fraction) and fraction > 0
            qualifies = complete and observed and fraction >= 0.5
            streak = min(2, self._streaks.get(key, 0) + 1) if qualifies else 0
            if streak:
                next_streaks[key] = streak
            if qualifies and streak >= 2:
                count = len(self._national.get(key, ()))
                result[key] = {
                    "ane_match": "national_candidates" if count else "no_catalog_match",
                    "ane_candidate_count": count,
                    "ane_local_matches": [],
                }
            else:
                result[key] = {
                    "ane_match": "pending" if observed else "not_evaluated",
                    "ane_candidate_count": None,
                    "ane_local_matches": [],
                }

        self._streaks = next_streaks
        self._last_block_index = block_index
        return result
