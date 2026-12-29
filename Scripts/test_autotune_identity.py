"""Firmware evidence admission tests for AUTOTUNE only."""
from pathlib import Path

import pandas as pd
import pytest
from core.autotune_identity import validate_autotune_identity
from core.flight_data import FlightLog
from core.log_reader import UnsupportedFirmwareError


def flight(*rows, messages=()):
    return FlightLog(messages={'VER': pd.DataFrame(rows), 'MSG': pd.DataFrame(messages)})


def valid(**changes):
    return {'Maj': 4, 'Min': 7, 'Pat': 0, 'FWS': 'ArduPlane V4.7.0',
            'GH': 1234, 'FWT': 128, 'BU': 3, **changes}


def test_single_repeated_and_incomplete():
    row = valid()
    for rows in [(row,), (row, row), (row, {'Maj': 4, 'Min': 7})]:
        validate_autotune_identity(flight(*rows))


@pytest.mark.parametrize('field,value', [('Pat', 1), ('FWS', 'ArduCopter V4.7.0'), ('GH', 5678), ('FWT', 255), ('BU', 2)])
def test_later_conflict_preserves_records(field, value):
    first = valid()
    later = {**first, field: value, '_SourceOrder': 20, 'TimeUS': 100}
    with pytest.raises(UnsupportedFirmwareError, match='Contradictory') as error:
        validate_autotune_identity(flight(first, later))
    assert field in str(error.value)
    assert str(value) in str(error.value)
    assert '_SourceOrder' in str(error.value)


@pytest.mark.parametrize('rows', [(), ({'Maj': 4},), ({'Maj': 4, 'Min': 6, 'Pat': 0, 'FWS': 'ArduPlane V4.6.0'},)])
def test_missing_incomplete_and_unsupported(rows):
    with pytest.raises(UnsupportedFirmwareError):
        validate_autotune_identity(flight(*rows))


def test_msg_conflict_after_valid_ver():
    with pytest.raises(UnsupportedFirmwareError, match='Contradictory'):
        validate_autotune_identity(flight(valid(), messages=[{'Message': 'ArduPlane V4.7.1', 'TimeUS': 200}]))


@pytest.mark.parametrize('rows', [
    (valid(BU=1),),
    (valid(), {'BU': 2, 'TimeUS': 200}),
    (valid(FWS='ArduCopter V4.7.0'),),
])
def test_numeric_and_text_vehicle_contradictions_are_rejected(rows):
    with pytest.raises(UnsupportedFirmwareError, match='BU versus textual vehicle') as error:
        validate_autotune_identity(flight(*rows))
    assert 'Original identity evidence:' in str(error.value)


# Plane-4.7.0 libraries/AP_Vehicle/AP_Vehicle_Type.h, @LoggerEnum: APM_BUILD.
@pytest.mark.parametrize(('build', 'name'), [
    (1, 'Rover'), (2, 'ArduCopter'), (3, 'ArduPlane'),
    (4, 'AntennaTracker'), (5, 'UNKNOWN'), (6, 'Replay'),
    (7, 'ArduSub'), (8, 'iofirmware'), (9, 'AP_Periph'),
    (10, 'AP_DAL_Standalone'), (11, 'AP_Bootloader'),
    (12, 'Blimp'), (13, 'Heli'),
])
def test_complete_released_build_enumeration_against_plane_text(build, name):
    log = flight(valid(BU=build, TimeUS=20, _SourceOrder=4))
    if build in (3, 5):  # Plane agrees; UNKNOWN cannot contradict known text.
        validate_autotune_identity(log)
    else:
        with pytest.raises(UnsupportedFirmwareError, match='BU versus textual vehicle') as error:
            validate_autotune_identity(log)
        assert f"'BU': {build}" in str(error.value), name
        assert "'_SourceOrder': 4" in str(error.value)


@pytest.mark.parametrize('build', [None, 0, 5, 99])
def test_unavailable_or_unrecognized_build_does_not_invent_vehicle(build):
    validate_autotune_identity(flight(valid(BU=build)))
    with pytest.raises(UnsupportedFirmwareError, match='unavailable'):
        validate_autotune_identity(flight({'BU': build, 'Maj': 4, 'Min': 7}))


@pytest.mark.parametrize('version', [
    'ArduPlane V4.7.0',
    'ArduPlane V4.7.0-beta7 (97775f82)',
    'ArduPlane V4.7.0-dev',
    'ArduPlane V4.7.1 (1511f271)',
])
def test_released_and_source_backed_version_suffixes_remain_usable(version):
    validate_autotune_identity(flight(valid(FWS=version, Pat=int(version.split('.')[2].split('-')[0].split(' ')[0]))))


@pytest.mark.parametrize('version', [
    'ArduPlane V4.7garbage', 'ArduPlane V4.7.0garbage',
    'ArduPlane V4.7.0-beta7garbage!', 'ArduPlane V4.7.0 (',
])
def test_malformed_version_cannot_establish_support(version):
    with pytest.raises(UnsupportedFirmwareError):
        validate_autotune_identity(flight(valid(FWS=version)))


def test_incomplete_leading_record_is_preserved_and_display_is_safe():
    from core.autotune_detector import AutotuneDetector
    from core.autotune_identity import AutotuneFlightReader
    log = flight({'Maj': 4, 'Min': 7}, valid())
    AutotuneFlightReader('unused')._validate_firmware(log)
    assert len(log.get('VER')) == 2
    assert AutotuneDetector().detect(log).firmware == 'ArduPlane V4.7.0'


def test_cli_rejects_contradiction_with_original_evidence(monkeypatch, capsys):
    from analyses import autotune
    from core.autotune_identity import AutotuneFlightReader

    def decoded(_self):
        return flight(valid(TimeUS=10, _SourceOrder=1),
                      valid(BU=2, TimeUS=20, _SourceOrder=9)).messages, None, {}

    monkeypatch.setattr(AutotuneFlightReader, '_read_messages', decoded)
    monkeypatch.setattr(autotune, 'select_log_input', lambda: [Path('synthetic.bin')])
    autotune.AutotuneAnalysisPresentation().run()
    output = capsys.readouterr().out
    assert 'Unsupported firmware.' in output
    assert 'BU versus textual vehicle' in output
    assert "'_SourceOrder': 9" in output
    assert 'AUTOTUNE Review' not in output
