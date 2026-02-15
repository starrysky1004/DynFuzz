# Historical mathematical notes on dynamic weights

These notes describe the early dynamic-weight design. They are retained for
historical context. They are not a proof of the current implementation's
convergence or scheduling fairness. Use the root README and current source code
for the supported interface.

## Weight model

For target i at execution t, the proposed model is

    W_i(t) = W_static,i * S_i(t) * E_i(t) * D_i(t).

W_static,i represents a user-supplied target priority. The three factors use
execution feedback to adjust that priority.

## Success factor

The early design tracks successful executions (alpha), unsuccessful executions
(beta), and whether a crash has been associated with a target:

    S_i(t) = 0.1                              if triggered
             (alpha_i + 1)/(alpha_i + beta_i + 2) otherwise.

The untriggered expression is a Beta-Bernoulli posterior-mean heuristic.
Initial counter values and update events must be read from the implementation.
A crash association alone does not confirm a vulnerability at that target.

## Efficiency factor

The simplified early implementation uses the rate eta of new-coverage events
over an execution window:

    E_i(t) = 0.2 + min(1.3, 10 * eta_i(t)).

The resulting range is [0.2, 1.5]. A moving-window approximation and an
exponential moving average are different estimators; this formula alone does
not establish that an exponential moving average is implemented.

## Distance-progress factor

The early design compares recent and previous distances relative to an initial
distance, with a positive denominator guard required in code:

    trend = (distance_now - distance_previous)/distance_initial.

Its piecewise implementation assigns:

| Trend | Factor | Interpretation |
| --- | --- | --- |
| below -0.1 | 1.8 | Rapid progress |
| below 0 | 1.3 | Slower progress |
| equal to 0 | 1.0 | No change |
| at most 0.1 | 0.7 | Slight regression |
| above 0.1 | 0.3 | Larger regression |

An alternative continuous expression discussed in the design was
`1.0 + 0.8 * sigmoid(-5 * trend)`. This expression is not equivalent to the
piecewise rule and has a different range. It should not be substituted for the
runtime rule when describing measurements.

## Seed energy

The early integration scales AFL's performance score using a clipped weight:

    energy_multiplier = clip(W_dynamic/50, 0.5, 2.0).

The exact seed-to-target selection and state updates determine the resulting
allocation. Bounds on individual factors do not prove a minimum execution share
for every target. Statistical convergence would require assumptions about the
observation process, which adaptive fuzzing does not automatically satisfy.

## Experimental reporting

Record execution budgets, target definitions, independent runs, coverage, and
time-to-target measurements before drawing performance conclusions. These
notes contain no validated benchmark results or formal fairness proof.
