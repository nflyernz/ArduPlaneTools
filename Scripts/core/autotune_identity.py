"""AUTOTUNE-only admission using all recorded firmware identity evidence."""

import math
import re
from itertools import pairwise

import pandas as pd
from pymavlink import mavutil

from .autotune_timing import assess, integer
from .log_reader import FlightReader, UnsupportedFirmwareError
from .params import ParameterHistory

# Plane-4.7.0 version.h supplies the release name; prereleases use e.g.
# V4.7.0-beta7, and AP_FWVersionDefine.h may append a parenthesized hash.
_VERSION = re.compile(
    r'^(ArduPlane|ArduCopter|ArduRover|ArduSub|AntennaTracker)\s+'
    r'V?(\d+)\.(\d+)(?:\.(\d+))?'
    r'(?:-[A-Za-z][A-Za-z0-9.-]*)?(?:\s+\([^()]+\))*$'
)
_FIELDS = ('Maj', 'Min', 'Pat', 'FWT', 'GH', 'BU')
# Plane-4.7.0 AP_Vehicle_Type.h APM_BUILD values. Even build types without
# a firmware-text name are known non-Plane identities. APM_BUILD_UNKNOWN (5)
# and values absent from that enumeration cannot establish an identity.
_BUILD_IDENTITY = {
    1: 'ArduRover', 2: 'ArduCopter', 3: 'ArduPlane',
    4: 'AntennaTracker', 6: 'Replay', 7: 'ArduSub',
    8: 'iofirmware', 9: 'AP_Periph', 10: 'AP_DAL_Standalone',
    11: 'AP_Bootloader', 12: 'Blimp', 13: 'Heli',
}


def _known(value):
    if value is None:
        return False
    if isinstance(value, float) and math.isnan(value):
        return False
    return str(value).strip() != ''


def validate_autotune_identity(flight):
    """Reject contradictions; incomplete rows may corroborate a full identity.

    GH/FWT/BU are firmware commit, release type and vehicle build type in VER.
    Board and IOMCU identities are intentionally not firmware build identities.
    """
    rows = flight.get('VER').to_dict('records')
    evidence = [('VER', row) for row in rows]
    evidence += [('MSG', row) for row in flight.get('MSG').to_dict('records')
                 if _VERSION.match(str(row.get('Message', '')).strip())]
    values = {key: set() for key in (*_FIELDS, 'vehicle')}
    numeric_vehicle = set()
    for kind, row in evidence:
        if kind == 'VER':
            for key in _FIELDS:
                value = row.get(key)
                if _known(value):
                    # A zero hash denotes unavailable provenance, not a commit.
                    if key == 'GH' and value == 0:
                        continue
                    try:
                        number = float(value)
                    except (TypeError, ValueError):
                        raise UnsupportedFirmwareError(
                            f'Unusable AUTOTUNE VER {key}: {row!r}'
                        ) from None
                    if not math.isfinite(number) or not number.is_integer():
                        raise UnsupportedFirmwareError(f'Unusable AUTOTUNE VER {key}: {row!r}')
                    values[key].add(number)
                    if key == 'BU' and number in _BUILD_IDENTITY:
                        numeric_vehicle.add(_BUILD_IDENTITY[int(number)])
        text = str(row.get('FWS' if kind == 'VER' else 'Message', '')).strip()
        match = _VERSION.match(text)
        if match:
            values['vehicle'].add(match[1])
            for key, component in zip(('Maj', 'Min', 'Pat'), match.groups()[1:]):
                if component is not None:
                    values[key].add(float(component))
    conflicts = [key for key, observed in values.items() if len(observed) > 1]
    if len(values['vehicle'] | numeric_vehicle) > 1:
        conflicts.append('BU versus textual vehicle')
    details = '\n'.join(f'{kind}: {row!r}' for kind, row in evidence)
    if conflicts:
        raise UnsupportedFirmwareError(
            'Contradictory AUTOTUNE firmware identity: ' + ', '.join(conflicts)
            + '\nOriginal identity evidence:\n' + details
        )
    if not rows or values['vehicle'] != {'ArduPlane'} or values['Maj'] != {4.0} or values['Min'] != {7.0}:
        raise UnsupportedFirmwareError('Unsupported or unavailable AUTOTUNE firmware identity.\n' + details)
    # Preserve the shared admission contract for a usable first record; incomplete
    # leading rows are checked above without requiring synthetic replacement rows.
    if not any(_VERSION.match(str(row.get('FWS', ''))) for row in rows):
        raise UnsupportedFirmwareError('AUTOTUNE requires a usable VER firmware identity.\n' + details)


class AutotuneFlightReader(FlightReader):
    """Keep other analyses' firmware admission unchanged."""

    def _build_flights(self, flight):
        boundaries, _, insufficient = assess(flight)
        if not boundaries and not insufficient:
            super()._build_flights(flight)

    def _build_segments(self, flight):
        boundaries, _, insufficient = assess(flight)
        if not boundaries and not insufficient:
            super()._build_segments(flight)

    def _read_messages(self):
        # AUTOTUNE must retain regressing raw PARM evidence instead of failing
        # in shared ParameterHistory before the timing assessor can see it.
        wanted = set(self.config.get('messages')) | {'MISE', 'PARM', 'POS', 'STAT', 'TECS'}
        rows = {name: [] for name in wanted}
        connection = mavutil.mavlink_connection(str(self.filename))
        source_order, last_time = -1, None
        try:
            while (message := connection.recv_match()) is not None:
                name = message.get_type()
                if name == 'BAD_DATA':
                    continue
                source_order += 1
                row = message.to_dict()
                time = integer(row.get('TimeUS'))
                if time is not None:
                    last_time = time
                if name in wanted:
                    rows[name].append({**row, '_SourceOrder': source_order})
        finally:
            if hasattr(connection, 'close'):
                connection.close()
        times = [integer(r.get('TimeUS')) for r in rows['PARM']]
        known_times = [t for t in times if t is not None]
        history = (ParameterHistory() if any(t is None for t in times)
                   or any(b < a for a, b in pairwise(known_times))
                   else ParameterHistory.from_records(rows['PARM']))
        return ({name: pd.DataFrame(records) for name, records in rows.items()}, history,
                {'last_decoded_source_order': source_order if source_order >= 0 else None,
                 'last_decoded_time_us': last_time})

    def _validate_firmware(self, flight):
        validate_autotune_identity(flight)
        # Keep incomplete leading VER rows intact; provide a safe display identity.
        flight.metadata['autotune_firmware_display'] = next(
            str(row['FWS']) for row in flight.get('VER').to_dict('records')
            if _VERSION.match(str(row.get('FWS', '')))
        )
