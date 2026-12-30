"""Source-order clock integrity contracts scoped to AUTOTUNE."""

import dataclasses
import json
from pathlib import Path

import pytest
from analyses.autotune import format_autotune_report
from core.autotune import AutotuneAxis, AutotuneTerminationReason
from core.autotune_detector import AutotuneDetector
from core.autotune_identity import AutotuneFlightReader
from test_autotune import _log, atrp, msg, parm


def analyse(*events):
    return AutotuneDetector().detect(_log(*events))


def test_timestamp_boundary_presentation_preserves_structured_evidence():
    result = analyse(msg(1000, "Started autotune"), msg(900, "Autotuning roll"))
    before = json.dumps(dataclasses.asdict(result), sort_keys=True, default=str)
    report = format_autotune_report(result)
    after = json.dumps(dataclasses.asdict(result), sort_keys=True, default=str)
    assert before == after
    assert any(w.code == "LOG_END_UNAVAILABLE" for w in result.warnings)
    assert "Timestamp discontinuity — exact session end and duration unavailable." in report
    assert "LOG_END_UNAVAILABLE" not in report
    assert "Timestamp boundary detail: Session 1:" in report
    assert report.index("Timestamp discontinuity") < report.index("Evidence warnings:")


def test_genuine_log_end_uncertainty_retains_original_warning():
    result = AutotuneDetector().detect(
        _log(msg(100, "Started autotune"), end=(None, None))
    )
    assert result.sessions[0].termination_reason is AutotuneTerminationReason.LOG_END
    report = format_autotune_report(result)
    assert "LOG_END_UNAVAILABLE: Session 1:" in report
    assert "Timestamp discontinuity — exact session end" not in report


def test_valid_and_equal_times_keep_deterministic_ownership():
    result = analyse(
        msg(100, "Started autotune"), atrp(100), msg(100, "Stopped autotune"), atrp(100)
    )
    assert result.sessions[0].duration_s == 0
    assert result.sessions[0].axes[AutotuneAxis.ROLL].atrp_count == 1
    assert not any("TIME" in w.code for w in result.warnings)


@pytest.mark.parametrize("kind", ["MSG", "ATRP", "PARM"])
def test_regression_is_detected_before_sort_and_preserves_original_rows(kind):
    first = {"MSG": msg(200, "Autotuning roll"), "ATRP": atrp(200), "PARM": parm(200)}[
        kind
    ]
    later = {"MSG": msg(150, "Roll: Finished"), "ATRP": atrp(150), "PARM": parm(150)}[
        kind
    ]
    result = analyse(
        msg(100, "Started autotune"), first, later, msg(300, "Stopped autotune")
    )
    session = result.sessions[0]
    assert session.duration_s is None
    assert session.termination_reason is AutotuneTerminationReason.TIME_UNCERTAIN
    assert not session.axes[AutotuneAxis.ROLL].persistence.parameter_save_observations
    warning = next(w for w in result.warnings if w.code == "TIMESTAMP_REGRESSION")
    assert warning.record["previous"]["TimeUS"] == 200
    assert warning.record["current"]["TimeUS"] == 150
    assert warning.position.source_order == 2
    assert "source 2" in format_autotune_report(result)


def test_clock_reset_does_not_reconstruct_session_or_save_across_boundary():
    result = analyse(
        msg(1_000_000, "Started autotune"),
        atrp(1_010_000),
        msg(1_020_000, "Roll: Finished"),
        parm(100),
        atrp(200),
        msg(300, "Stopped autotune"),
    )
    session = result.sessions[0]
    assert session.duration_s is None
    assert session.axes[AutotuneAxis.ROLL].atrp_count == 1
    assert not session.axes[AutotuneAxis.ROLL].persistence.parameter_save_observations
    assert not session.axes[AutotuneAxis.ROLL].persistence.physical_persistence_verified
    assert any(w.code == "ORPHAN_ATRP" for w in result.warnings)


def test_new_explicit_session_after_reset_can_be_analysed_independently():
    result = analyse(
        msg(1000, "Started autotune"),
        atrp(1100),
        msg(1200, "Autotuning roll"),
        msg(10, "Stopped autotune"),
        atrp(20),
        msg(30, "Started autotune"),
        atrp(40),
        msg(50, "Stopped autotune"),
    )
    assert len(result.sessions) == 2
    assert result.sessions[0].duration_s is None
    assert result.sessions[1].duration_s == 20 / 1e6
    assert result.sessions[1].axes[AutotuneAxis.ROLL].atrp_count == 1
    assert (
        result.sessions[1]
        .axes[AutotuneAxis.ROLL]
        .persistence.runtime_continuity_from_session
        is None
    )
    assert result.sessions[1].configured_axes is None


def test_cross_stream_inversion_is_not_called_a_clock_reset():
    result = analyse(
        msg(100, "Started autotune"), atrp(200), parm(190), msg(300, "Stopped autotune")
    )
    assert result.sessions[0].duration_s == 200 / 1e6
    assert result.sessions[0].axes[AutotuneAxis.ROLL].atrp_count == 1
    assert any(w.code == "CROSS_STREAM_TIME_INVERSION" for w in result.warnings)
    assert not any(
        w.code in ("TIMESTAMP_REGRESSION", "CLOCK_DISCONTINUITY_POSSIBLE")
        for w in result.warnings
    )


def test_timestamp_cannot_assign_sample_before_source_start():
    result = analyse(
        atrp(150), msg(100, "Started autotune"), msg(200, "Stopped autotune")
    )
    assert result.sessions[0].axes[AutotuneAxis.ROLL].atrp_count == 0
    assert any(w.code == "ORPHAN_ATRP" for w in result.warnings)


def test_timestamp_cannot_assign_sample_after_source_stop():
    result = analyse(
        msg(100, "Started autotune"), msg(200, "Stopped autotune"), atrp(150)
    )
    assert result.sessions[0].axes[AutotuneAxis.ROLL].atrp_count == 0


def test_missing_source_order_with_regression_retains_starts_without_inferences():
    log = _log(
        msg(100, "Started autotune"), atrp(200), atrp(150), msg(300, "Stopped autotune")
    )
    log.messages["ATRP"] = log.get("ATRP").drop(columns="_SourceOrder")
    result = AutotuneDetector().detect(log)
    assert result.sessions[0].duration_s is None
    assert result.sessions[0].axes[AutotuneAxis.ROLL].atrp_count == 0
    assert any(w.code == "TEMPORAL_OWNERSHIP_UNAVAILABLE" for w in result.warnings)


def test_missing_source_order_without_regression_keeps_existing_uncertainty():
    log = _log(msg(100, "Started autotune"), atrp(150), msg(200, "Stopped autotune"))
    log.messages["ATRP"] = log.get("ATRP").drop(columns="_SourceOrder")
    result = AutotuneDetector().detect(log)
    assert any(w.code == "SOURCE_ORDER_UNAVAILABLE" for w in result.warnings)
    assert result.sessions[0].duration_s == 100 / 1e6


def test_completion_request_survives_but_processing_does_not_cross_reset():
    result = analyse(
        msg(100, "Started autotune"),
        atrp(110),
        parm(115),
        msg(120, "Roll: Finished"),
        parm(10),
        atrp(20),
        msg(30, "Stopped autotune"),
    )
    evidence = result.sessions[0].axes[AutotuneAxis.ROLL]
    assert len(evidence.completion_events) == 1
    assert len(evidence.persistence.save_requests) == 1
    assert evidence.persistence.parameter_save_observations == []
    assert evidence.persistence.physical_persistence_verified is False


def test_regressing_parm_is_retained_by_autotune_reader(monkeypatch):
    from test_log_reader_mise import _Connection, _record

    events = [
        _record("VER", TimeUS=1, Maj=4, Min=7, Pat=0, FWS="ArduPlane V4.7.0"),
        _record("PARM", TimeUS=100, Name="AUTOTUNE_AXES", Value=7),
        _record("PARM", TimeUS=10, Name="AUTOTUNE_AXES", Value=1),
    ]
    monkeypatch.setattr(
        "core.autotune_identity.mavutil.mavlink_connection",
        lambda _: _Connection(events),
    )
    log = AutotuneFlightReader("unused.bin").read()
    assert list(log.get("PARM")["TimeUS"]) == [100, 10]
    assert not log.parameter_history.initial_values
    assert any(
        w.code == "TIMESTAMP_REGRESSION"
        for w in AutotuneDetector().detect(log).warnings
    )


def test_gui_and_cli_share_integrity_diagnostics(monkeypatch):
    pytest.importorskip("PySide6")
    from gui import autotune_adapter

    log = _log(
        msg(100, "Started autotune"), atrp(200), atrp(150), msg(300, "Stopped autotune")
    )
    monkeypatch.setattr(autotune_adapter.FlightReader, "read", lambda _: log)
    assert autotune_adapter.analyse_autotune_log(
        Path("test.bin")
    ) == format_autotune_report(AutotuneDetector().detect(log), Path("test.bin"))


def test_regressions_in_multiple_streams_support_discontinuity_warning():
    result = analyse(
        msg(1000, "Started autotune"),
        atrp(1100),
        parm(1200),
        msg(10, "Stopped autotune"),
        atrp(20),
        parm(30),
    )
    assert any(w.code == "CLOCK_DISCONTINUITY_POSSIBLE" for w in result.warnings)
    assert result.sessions[0].duration_s is None


def test_correlated_save_cannot_bridge_cross_stream_inversion():
    result = analyse(
        msg(100, "Started autotune"),
        atrp(110),
        msg(120, "Roll: Finished"),
        ("MODE", {"TimeUS": 115, "ModeNum": 0}),
        parm(130),
        atrp(140),
        msg(150, "Stopped autotune"),
    )
    assert (
        result.sessions[0]
        .axes[AutotuneAxis.ROLL]
        .persistence.parameter_save_observations
        == []
    )


def test_unrelated_completed_session_survives_later_regression():
    result = analyse(
        msg(100, "Started autotune"),
        atrp(110),
        msg(120, "Stopped autotune"),
        msg(200, "Started autotune"),
        atrp(210),
        atrp(20),
    )
    assert result.sessions[0].duration_s == 20 / 1e6
    assert result.sessions[0].termination_reason is AutotuneTerminationReason.STOPPED
    assert result.sessions[1].duration_s is None


def test_duplicate_source_positions_do_not_assign_samples():
    log = _log(msg(100, "Started autotune"), atrp(150), msg(200, "Stopped autotune"))
    log.messages["ATRP"]["_SourceOrder"] = 0
    result = AutotuneDetector().detect(log)
    assert result.sessions[0].duration_s is None
    assert result.sessions[0].axes[AutotuneAxis.ROLL].atrp_count == 0
    assert any(w.code == "SOURCE_ORDER_AMBIGUOUS" for w in result.warnings)


def test_uint64_time_is_not_rounded_through_float():
    time = 2**53 + 1
    result = analyse(
        msg(time, "Started autotune"), atrp(time + 1), msg(time + 2, "Stopped autotune")
    )
    assert result.sessions[0].start.time_us == time
    assert result.sessions[0].duration_s == 2 / 1e6


def test_cli_presents_integrity_diagnostics(monkeypatch, capsys):
    from analyses import autotune

    log = _log(
        msg(100, "Started autotune"), atrp(200), atrp(150), msg(300, "Stopped autotune")
    )
    monkeypatch.setattr(autotune, "select_log_input", lambda: [Path("test.bin")])
    monkeypatch.setattr(autotune.FlightReader, "read", lambda _: log)
    autotune.AutotuneAnalysisPresentation().run()
    output = capsys.readouterr().out
    assert "TIMESTAMP_REGRESSION" in output
    assert "TIME_UNCERTAIN" in output
    assert "Evidence unavailable" in output


def test_supported_save_processing_before_boundary_is_retained():
    result = analyse(
        msg(100, "Started autotune"),
        atrp(110),
        msg(120, "Roll: Finished"),
        parm(130),
        atrp(140),
        msg(150, "Stopped autotune"),
        msg(10, "Autotuning roll"),
    )
    evidence = result.sessions[0].axes[AutotuneAxis.ROLL]
    assert len(evidence.persistence.parameter_save_observations) == 1
    assert evidence.persistence.physical_persistence_verified is False


def test_configuration_from_overlapping_clock_epoch_is_not_reused():
    result = analyse(
        parm(50, "AUTOTUNE_AXES", 7),
        msg(100, "Started autotune"),
        atrp(110),
        msg(10, "Stopped autotune"),
        parm(20, "AUTOTUNE_AXES", 1),
        msg(30, "Started autotune"),
        atrp(40),
        msg(50, "Stopped autotune"),
    )
    assert all(s.configured_axes is None for s in result.sessions)
    assert any(w.code == "TEMPORAL_CONTEXT_UNAVAILABLE" for w in result.warnings)


def test_staggered_stream_regressions_do_not_assign_delayed_evidence_to_new_start():
    result = analyse(
        msg(1_000, "Started autotune"),
        atrp(1_010),
        parm(1_020),
        msg(10, "Stopped autotune"),  # First boundary: MSG.
        msg(20, "Started autotune"),
        atrp(1_030),  # Old ATRP clock before its regression is visible.
        parm(1_040),  # Old PARM clock before its regression is visible.
        atrp(30),  # Second boundary: ATRP.
        msg(40, "Roll: Finished"),
        parm(50),  # Third boundary: PARM.
        msg(60, "Stopped autotune"),
        msg(70, "Started autotune"),  # Recovery after every boundary.
        atrp(80),
        msg(85, "Roll: Finished"),
        parm(86),
        atrp(87),
        msg(90, "Stopped autotune"),
    )
    assert len(result.sessions) == 3
    first, intermediate, recovered = result.sessions
    assert first.duration_s is None
    assert intermediate.duration_s is None
    assert intermediate.termination_reason is AutotuneTerminationReason.TIME_UNCERTAIN
    assert intermediate.axes[AutotuneAxis.ROLL].atrp_count == 0
    assert not intermediate.axes[AutotuneAxis.ROLL].completion_events
    assert not intermediate.axes[AutotuneAxis.ROLL].persistence.save_requests
    assert not intermediate.axes[
        AutotuneAxis.ROLL
    ].persistence.parameter_save_observations
    assert recovered.duration_s == 20 / 1e6
    assert recovered.axes[AutotuneAxis.ROLL].atrp_count == 2
    assert len(recovered.axes[AutotuneAxis.ROLL].completion_events) == 1
    assert (
        len(recovered.axes[AutotuneAxis.ROLL].persistence.parameter_save_observations)
        == 1
    )
    quarantined = [w for w in result.warnings if w.code == "STAGGERED_STREAM_UNCERTAIN"]
    assert {
        (w.record["stream"], w.record["row"]["_SourceOrder"]) for w in quarantined
    } == {
        ("ATRP", 5),
        ("PARM", 6),
    }
    assert any(
        w.code == "ORPHAN_MESSAGE" and "Finished" in w.detail for w in result.warnings
    )


def test_two_staggered_discontinuities_protect_each_intervening_session():
    result = analyse(
        msg(1_000, "Started autotune"),
        atrp(1_010),
        parm(1_020),
        msg(10, "Stopped autotune"),
        msg(20, "Started autotune"),
        atrp(1_030),
        parm(1_040),
        atrp(30),
        msg(40, "Roll: Finished"),
        parm(50),
        msg(60, "Stopped autotune"),
        msg(70, "Started autotune"),
        atrp(80),
        msg(85, "Roll: Finished"),
        parm(86),
        atrp(87),
        msg(90, "Stopped autotune"),
        msg(100, "Started autotune"),
        atrp(110),
        parm(120),
        msg(10, "Stopped autotune"),
        msg(20, "Started autotune"),
        atrp(130),
        parm(140),
        atrp(30),
        msg(40, "Roll: Finished"),
        parm(50),
        msg(60, "Stopped autotune"),
        msg(70, "Started autotune"),
        atrp(80),
        msg(90, "Stopped autotune"),
    )
    assert len(result.sessions) == 6
    for session in (result.sessions[1], result.sessions[4]):
        roll = session.axes[AutotuneAxis.ROLL]
        assert session.duration_s is None
        assert session.termination_reason is AutotuneTerminationReason.TIME_UNCERTAIN
        assert roll.atrp_count == 0
        assert not roll.completion_events
        assert not roll.persistence.parameter_save_observations
    for session in (result.sessions[2], result.sessions[5]):
        assert session.duration_s == 20 / 1e6
    recovered_between = result.sessions[2].axes[AutotuneAxis.ROLL]
    assert recovered_between.atrp_count == 2
    assert len(recovered_between.completion_events) == 1
    assert len(recovered_between.persistence.parameter_save_observations) == 1
    assert result.sessions[5].axes[AutotuneAxis.ROLL].atrp_count == 1
    quarantined = [w for w in result.warnings if w.code == "STAGGERED_STREAM_UNCERTAIN"]
    assert {(w.record["stream"], w.record["row"]["TimeUS"]) for w in quarantined} >= {
        ("ATRP", 1_030),
        ("PARM", 1_040),
        ("ATRP", 130),
        ("PARM", 140),
    }
