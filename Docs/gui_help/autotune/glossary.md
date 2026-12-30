# AUTOTUNE glossary

- **Session** — A bounded AUTOTUNE interval established by authoritative mode and tuning evidence.
- **Configured axes** — Axes enabled by configuration at session start.
- **Selected axes** — Axes selected for the observed tune.
- **Active axis** — An axis with retained ATRP tuner telemetry records (the internal active flag).
- **ATRP** — ArduPlane AUTOTUNE rate-process log records used for axis tuner telemetry and runtime gains.
- **Demand period** — A bounded interval of positive or negative tuning demand.
- **Action baseline / transition** — Logged AUTOTUNE action state and observed changes.
- **Runtime gains** — Gain values observed during execution; they need not be persisted parameters.
- **Completion milestone** — Firmware evidence that an axis reached a tune milestone.
- **Finished** — A firmware completion milestone for an axis; it does not establish that gains were saved.
- **Save requested** — Firmware save intent, not confirmation of persistent storage.
- **Correlated PARM** — Observed parameter-save processing evidence correlated with the tune; persistent storage is not independently verified.
- **Persistent storage** — Not independently verified by this analysis.
- **Save requested / restore inferred** — Evidence classifications for exit persistence behavior.
- **Normal stop not observed** — The session ended without the detector's authoritative normal-stop evidence.


AUTOTUNE evidence presentation: ATRP presence means tuner telemetry observed, not accepted learning or pilot excitation. IDLE telemetry is retained, including changing runtime gains. State, Action, demand periods, completion milestones and parameter-save evidence remain separate. The exact firmware message `Autotuning not allowed in this mode!` is firmware refusal evidence; it cannot start a session or select axes. Firmware axis selection lists nonempty roll, pitch, yaw subsets in that order. Completion is not proof of persistence or controller quality.
