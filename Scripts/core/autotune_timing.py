"""AUTOTUNE source-order timing assessment; never normalize recorded clocks."""

import math
from bisect import bisect_right
from dataclasses import replace
from itertools import pairwise
from numbers import Integral

import pandas as pd

from .autotune import AutotuneTerminationReason, AutotuneWarning, EvidencePosition
from .flight_data import FlightLog
from .params import ParameterHistory

STREAMS = ("MSG", "ATRP", "PARM", "MODE", "MAVC", "MISE")


def integer(value):
    if isinstance(value, Integral):
        return int(value) if value >= 0 else None
    try:
        number = float(value)
        return (
            int(number)
            if math.isfinite(number) and number.is_integer() and number >= 0
            else None
        )
    except (TypeError, ValueError, OverflowError):
        return None


def assess(flight):
    """Return source boundaries and original regression evidence before sorting.

    Cross-stream inversions alone do not prove a reset: firmware timestamps
    precede the backend semaphore. A within-stream regression is an uncertainty
    boundary, not a claim that the hardware clock has reset.
    """
    boundaries, warnings = set(), []
    ordered = []
    insufficient = False
    for name in STREAMS:
        records = flight.get(name).to_dict("records")
        complete = all(integer(r.get("_SourceOrder")) is not None for r in records)
        if complete:
            records.sort(key=lambda r: integer(r["_SourceOrder"]))
        previous = None
        for row in records:
            time, order = integer(row.get("TimeUS")), integer(row.get("_SourceOrder"))
            if time is None:
                continue
            if order is not None:
                ordered.append((order, time, name, row))
            if previous and time < integer(previous["TimeUS"]):
                if complete:
                    boundaries.add(order)
                else:
                    insufficient = True
                warnings.append(
                    AutotuneWarning(
                        "TIMESTAMP_REGRESSION",
                        f"{name}: TimeUS {previous['TimeUS']} (source {previous.get('_SourceOrder')}) -> {time} (source {order}); temporal ownership across this boundary is unavailable",
                        EvidencePosition(time, order),
                        record={"stream": name, "previous": previous, "current": row},
                    )
                )
            previous = row
    ordered.sort(key=lambda item: item[0])
    if any(a[0] == b[0] for a, b in pairwise(ordered)):
        insufficient = True
        warnings.append(
            AutotuneWarning(
                "SOURCE_ORDER_AMBIGUOUS",
                "Duplicate source positions cannot establish cross-stream ownership",
                record={name: flight.get(name).to_dict("records") for name in STREAMS},
            )
        )
    if boundaries and any(
        integer(r.get("_SourceOrder")) is None
        for name in STREAMS
        for r in flight.get(name).to_dict("records")
    ):
        insufficient = True
    for before, after in pairwise(ordered):
        if after[2] != before[2] and after[1] < before[1]:
            warnings.append(
                AutotuneWarning(
                    "CROSS_STREAM_TIME_INVERSION",
                    f"{before[2]} TimeUS {before[1]} (source {before[0]}) -> {after[2]} TimeUS {after[1]} (source {after[0]}); asynchronous logging is possible, not proof of clock reset",
                    EvidencePosition(after[1], after[0]),
                    record={
                        "previous_stream": before[2],
                        "previous": before[3],
                        "current_stream": after[2],
                        "current": after[3],
                    },
                )
            )
    regressions = [w for w in warnings if w.code == "TIMESTAMP_REGRESSION"]
    if len({w.record["stream"] for w in regressions}) > 1:
        warnings.append(
            AutotuneWarning(
                "CLOCK_DISCONTINUITY_POSSIBLE",
                "Regressions in multiple streams are credible discontinuity evidence; clock reset versus delayed logging remains unresolved",
                regressions[0].position,
                record={"regressions": [w.record for w in regressions]},
            )
        )
    return sorted(boundaries), warnings, insufficient


def analyse_with_integrity(detector, flight):
    """Run unchanged calculations only inside independently ordered intervals."""
    boundaries, warnings, insufficient = assess(flight)
    if not boundaries and not insufficient:
        return detector._detect_chronological(flight, warnings)
    if insufficient:
        # Without cross-stream source order no safe cut can be located. Keep
        # individual starts/refusals but assign no dependent samples or saves.
        from .autotune import AutotuneAnalysisResult, AutotuneSessionResult

        version = (
            flight.firmware_version()
            if not flight.metadata.get("autotune_firmware_display")
            and not flight.get("VER").empty
            else None
        )
        result = AutotuneAnalysisResult(
            firmware=(
                flight.metadata.get("autotune_firmware_display")
                or (version["version"] if version else None)
            )
        )
        for row in flight.get("MSG").to_dict("records"):
            if (
                row.get("Message") == "Started autotune"
                and integer(row.get("TimeUS")) is not None
            ):
                result.sessions.append(
                    AutotuneSessionResult(
                        len(result.sessions) + 1,
                        EvidencePosition(
                            integer(row["TimeUS"]), integer(row.get("_SourceOrder"))
                        ),
                        termination_reason=AutotuneTerminationReason.TIME_UNCERTAIN,
                    )
                )
            elif (
                row.get("Message") == "Autotuning not allowed in this mode!"
                and integer(row.get("TimeUS")) is not None
            ):
                warnings.append(
                    AutotuneWarning(
                        "FIRMWARE_REFUSAL",
                        row["Message"],
                        EvidencePosition(
                            integer(row["TimeUS"]), integer(row.get("_SourceOrder"))
                        ),
                        record=row,
                    )
                )
        for row in flight.get("ATRP").to_dict("records"):
            warnings.append(
                AutotuneWarning(
                    "ORPHAN_ATRP",
                    f"ATRP axis {row.get('Axis')}: temporal ownership unavailable",
                    EvidencePosition(
                        integer(row["TimeUS"]), integer(row.get("_SourceOrder"))
                    )
                    if integer(row.get("TimeUS")) is not None
                    else None,
                    record=row,
                )
            )
        result.warnings = warnings + [
            AutotuneWarning(
                "TEMPORAL_OWNERSHIP_UNAVAILABLE",
                "Regression with incomplete source order: sessions retained without duration, sample ownership or persistence inference",
                record={name: flight.get(name).to_dict("records") for name in STREAMS},
            )
        ]
        return result
    # Each stream can reveal a discontinuity later than another stream. A
    # complete session after every stream's first observed regression separates
    # independent episodes; no elapsed-time threshold or shared reset is used.
    regressions_by_stream = {}
    boundary_stream = {}
    for warning in warnings:
        if warning.code == "TIMESTAMP_REGRESSION":
            name, order = warning.record["stream"], warning.position.source_order
            regressions_by_stream.setdefault(name, []).append(order)
            boundary_stream.setdefault(order, set()).add(name)
    first_regression = {
        name: orders[0] for name, orders in regressions_by_stream.items()
    }
    completed = []
    opened = None
    for row in sorted(
        flight.get("MSG").to_dict("records"), key=lambda r: integer(r["_SourceOrder"])
    ):
        order, message = integer(row["_SourceOrder"]), row.get("Message")
        if message == "Started autotune":
            opened = order
        elif message == "Stopped autotune" and opened is not None:
            if bisect_right(boundaries, opened) == bisect_right(boundaries, order):
                completed.append((opened, order))
            opened = None
    quarantine = {}
    for name, orders in regressions_by_stream.items():
        previous_own = -1
        for order in orders:
            latest_first = max(
                first for first in first_regression.values() if first <= order
            )
            recovery = max(
                (
                    stop
                    for start, stop in completed
                    if start > latest_first and stop < order
                ),
                default=-1,
            )
            episode_first = boundaries[bisect_right(boundaries, recovery)]
            prior_other = [
                boundary
                for boundary in boundaries
                if episode_first <= boundary < order
                and boundary > previous_own
                and name not in boundary_stream[boundary]
            ]
            if prior_other:
                quarantine.setdefault(name, []).append((prior_other[0], order))
            previous_own = order
    quarantine_starts = {
        name: [start for start, _ in intervals]
        for name, intervals in quarantine.items()
    }
    epochs = [{} for _ in range(len(boundaries) + 1)]
    for name, frame in flight.messages.items():
        for row in frame.to_dict("records"):
            order = integer(row.get("_SourceOrder"))
            if order is None:
                continue
            index = bisect_right(quarantine_starts.get(name, ()), order) - 1
            if index >= 0 and order < quarantine[name][index][1]:
                warnings.append(
                    AutotuneWarning(
                        "STAGGERED_STREAM_UNCERTAIN",
                        f"{name}: record between an earlier stream regression and this stream's own regression; ownership unavailable",
                        EvidencePosition(integer(row["TimeUS"]), order)
                        if integer(row.get("TimeUS")) is not None
                        else None,
                        record={"stream": name, "row": row},
                    )
                )
                continue
            epoch = bisect_right(boundaries, order)
            epochs[epoch].setdefault(name, []).append(row)
    combined = None
    for epoch, grouped in enumerate(epochs):
        messages = {
            name: pd.DataFrame(grouped.get(name, [])) for name in flight.messages
        }
        metadata = dict(flight.metadata)
        if epoch < len(boundaries):
            metadata.pop("last_decoded_time_us", None)
            metadata.pop("last_decoded_source_order", None)
        metadata["autotune_uncertain_end"] = epoch < len(boundaries)
        # Shared history/flight windows are timestamp-indexed across the whole
        # file. They cannot safely supply configuration or context after a cut.
        part = FlightLog(
            messages=messages,
            metadata=metadata,
            parameter_history=ParameterHistory(),
            flights=[],
        )
        local = detector._detect_chronological(
            part,
            [
                w
                for w in warnings
                if w.code == "CROSS_STREAM_TIME_INVERSION"
                and bisect_right(boundaries, w.position.source_order) == epoch
            ],
        )
        offset = len(combined.sessions) if combined else 0
        for session in local.sessions:
            session.number += offset
            for evidence in session.axes.values():
                if evidence.persistence.runtime_continuity_from_session is not None:
                    evidence.persistence.runtime_continuity_from_session += offset
        local.warnings = [
            replace(
                w,
                session_number=w.session_number + offset if w.session_number else None,
            )
            for w in local.warnings
        ]
        if combined is None:
            combined = local
        else:
            combined.sessions.extend(local.sessions)
            combined.warnings.extend(local.warnings)
    combined.warnings.extend(
        w for w in warnings if w.code != "CROSS_STREAM_TIME_INVERSION"
    )
    combined.warnings.append(
        AutotuneWarning(
            "TEMPORAL_CONTEXT_UNAVAILABLE",
            "Clock intervals analysed independently; timestamp-indexed configuration and flight association withheld",
        )
    )
    return combined
