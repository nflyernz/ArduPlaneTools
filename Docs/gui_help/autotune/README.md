# AUTOTUNE Review

AUTOTUNE Review examines authoritative tuning-session evidence in one ArduPlane DataFlash BIN. It is connected to the GUI: select an existing BIN and choose **Analyse**.

The report identifies sessions, start and end positions, duration, termination reason, configured and selected axes, axes with observed tuner telemetry, flight-window association, configuration values, demand periods, action transitions, runtime gains, gain-limit events, completion milestones, and save/restore evidence where supported. Evidence warnings remain attached to the relevant session.

The analysis reports what the firmware logged. A selected axis without tuner telemetry is distinguished from an axis with telemetry, and an incomplete or interrupted session is not promoted to a normal completion. Runtime gain observations are not automatically equivalent to saved parameter values.

The review does not judge tuning quality, recommend gains, or guarantee that a tune was safely flown or persisted. Missing records and unsupported firmware limit what can be concluded.

**Evidence guide:** Finished is a firmware completion milestone. Save requested records firmware save intent. A correlated PARM record is observed parameter-save processing evidence. Persistent storage is not independently verified. A timestamp discontinuity can leave the exact session end and duration unavailable without proving a physical clock reset.


AUTOTUNE evidence presentation: ATRP presence means tuner telemetry observed, not accepted learning or pilot excitation. IDLE telemetry is retained, including changing runtime gains. State, Action, demand periods, completion milestones and parameter-save evidence remain separate. The exact firmware message `Autotuning not allowed in this mode!` is firmware refusal evidence; it cannot start a session or select axes. Firmware axis selection lists nonempty roll, pitch, yaw subsets in that order. Completion is not proof of persistence or controller quality.
