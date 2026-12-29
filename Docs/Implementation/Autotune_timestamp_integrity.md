# AUTOTUNE timestamp integrity

M5 is confined to AUTOTUNE. Shared DataFlash decoding, parameter history,
flight windows and other analyses retain their existing contracts.

## Firmware and decoded evidence

Released Plane-4.7.0 writes ATRP `time_us` using `AP_HAL::micros64()` in
`libraries/APM_Control/AP_AutoTune.cpp:257-276`. MSG chunks and PARM packets
also timestamp at construction in `libraries/AP_Logger/LogFile.cpp`.
`libraries/AP_HAL_ChibiOS/hwdef/common/hrt.c:82-119` obtains a 64-bit timestamp
with wrap handling and locking. This is an elapsed clock, not UTC; a normal
32-bit microsecond wrap does not explain a regressing 64-bit TimeUS.

Timestamps precede the semaphore in
`libraries/AP_Logger/AP_Logger_File.cpp:443-445`. A producer can be delayed
between timestamp capture and writing. Cross-stream inversion is therefore
possible without a clock reset. Buffering does not make source order identical
to measurement time. There is no source-backed maximum delay that safely
separates every delayed record from a reset, so no magnitude threshold is used.

The AUTOTUNE reader preserves raw `to_dict()` TimeUS and a decoded source index
for every retained packet. BAD_DATA does not increment that index, matching the
shared reader. No FMTU fallback, clock repair or shared parser change is made.
Integral TimeUS values are consumed without float rounding.

## Policy

- Equal timestamps are valid; unique source positions break ties.
- Assess each stream in decoded source order before chronological sorting.
  If source indices are missing, retained per-stream row order can reveal a
  regression, but cannot locate a reliable cross-stream cut.
- Any within-stream regression is an uncertainty boundary. It proves that
  timestamp order and recording order disagree; it does not prove a hardware
  reset. Regressions in multiple streams support a possible discontinuity.
- Split evidence at each regressing record's source position. An open session
  before the cut has TIME_UNCERTAIN termination and no elapsed session duration.
  After a cut, only another explicit Started message can establish ownership.
  Regressing records and previous records remain in structured diagnostics.
- Streams can reveal a possible discontinuity at different source positions.
  For each regression, records from its stream after an earlier regression in
  another stream may still carry the older clock. They are retained as
  STAGGERED_STREAM_UNCERTAIN evidence, without session ownership or save
  correlation. This applies to repeated regressions in the same streams. A
  complete explicit AUTOTUNE session after the first observed regression of
  every stream involved, with no boundary inside that session, separates later
  episodes. It keeps that independently established session's evidence from
  being quarantined by a subsequent episode. Each later boundary independently
  interrupts any open session. Recovery requires a fresh explicit Started
  message after the last observed boundary and evidence consistent within its
  interval. No elapsed-time threshold merges boundaries or asserts a common
  physical clock reset.
- Independently supported telemetry, demand periods, gain values, milestones
  and save requests within one interval survive. Correlation, exit inference,
  runtime continuity and session duration never bridge a cut. A firmware save
  request never proves physical persistence.
- A cross-stream inversion alone emits CROSS_STREAM_TIME_INVERSION and does
  not split a session. Sample ownership must agree with both timestamp and
  available source boundaries. A save correlation cannot span the inversion;
  restore inference and inter-session continuity are withheld when such
  inversions are present. These latter two conservative checks are log-wide.
- Missing source order without a regression retains existing uncertainty rules.
  A regression with incomplete order, or duplicate source positions, cannot
  establish safe cuts: retain starts with unavailable duration, unassigned ATRP
  records and refusal evidence, without dependent calculations.
- Shared ParameterHistory raises on backward PARM timestamps. AUTOTUNE uses a
  scoped decoder that retains raw PARM and leaves configuration unavailable
  for such input. It does not alter the shared class or catch unrelated errors.
- If there are cuts, timestamp-indexed configuration and shared flight-window
  context are withheld throughout that analysis, because later records may
  overlap earlier clock ranges. Within-interval observations still survive.
  Shared flight/segment reconstruction is bypassed by the AUTOTUNE subclass
  for these inputs. No global clock repair is inferred.

## Presentation and limitations

CLI and GUI use the same detector and formatter. Warnings expose both original
timestamps and source positions; structured evidence retains the original
records. Session duration is unavailable across an uncertain boundary.

A forward-only clock jump with no contradictory record cannot be distinguished
from a logging gap. A reset with no repeated message stream and no observed
regression is likewise not identifiable from these packets. Cross-stream
inversions cannot establish their physical cause. This policy reports observed
contradictions rather than asserting a reset based on elapsed magnitude.
Stream-level cuts can conservatively interrupt otherwise unaffected axes.
Recovery requires a new explicit session start; no start or parameter baseline
is invented. Missing configuration and flight attribution after a discontinuity
remain explicit limitations rather than values copied from another clock epoch.

The scoped reader currently assesses timing twice before the detector assesses
it once. On the two real logs, these assessments are small beside BIN decoding
(about 6–8 seconds per read and 0.05–0.06 seconds per detector pass in the
local benchmark). They are left in place to avoid a broader metadata cache.
For disordered logs, interval reconstruction partitions decoded rows once by
source order; it does not scan and rebuild the complete set of DataFrames for
every boundary. The benchmark and inputs are included in the review evidence.
