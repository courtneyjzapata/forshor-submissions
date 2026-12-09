"""A full-run design with catalytic phase-product steps, priced on the COHERENT reference run (freeing row G1).

`qft_overlay.project` prices the QFT families (`data`, `work`, `scratch`, `exponent`, any combination) on the frozen
coherent census, and refuses a catalytic phase-product step there; `readout_qft_overlay._joint` refuses the same on the
coherent side. Neither refusal is about the circuit. `qft_overlay.price_design(..., phase_plan=...)` is readout-agnostic:
the steps' census patch, allowances, gradient width and live qubits are all read off the coherent parts, and the
semiclassical readout only changes which patch the census starts from. This module is `readout_qft_overlay._joint
(readout=False)` without its steps guard: `phase_overlay.phase_plan` on the coherent census, then ONE `price_design`
over the coherent `(T_base, rotations)`, the exponent register's IQFT still a site of the run.

It answers ONLY the designs `qft_overlay.project` refuses: a design that names no catalytic step is not this module's
(`applies`), so every design-only panel stays what `qft_overlay.project` made it, byte for byte, and `qft_overlay.py`,
`readout_qft_overlay.py` and `phase_overlay.py` are untouched (their fingerprints are published).

The block is `qft_overlay.project`'s, plus `phaseSteps` (the key `readoutQft` already carries), and rides in
`fullRun.qft`: the panel's field set is closed, so no new key exists. Its static text fields (`mode`, `pricingRule`,
`ruleSha256`, `epoch`, the notes) are `qft_overlay.project`'s own for the same coherent run, taken from it rather than
restated, so the published pricing rule stays `qft_overlay.RULE` (steps need `qft-design-axis-v5`).

The catalyst register is additional to the held exponent register: the exponent register is data, not a gradient, and
nothing is shared with it.
"""
from . import engine, phase_overlay, qft_overlay


def applies(design):
    """Whether `design` is a shape `qft_overlay.project` refuses on the coherent run: it names a catalytic
    phase-product step. Everything else is `qft_overlay.project`'s, unchanged."""
    return bool(design) and bool(phase_overlay.parse_phase(design))


def project(policy, coherent, design):
    """Price the coherent run with `design` (families and catalytic steps) applied, from the frozen coherent result.

    With no catalytic step this returns `qft_overlay.project`'s answer itself (the reduction the tests hold)."""
    if not applies(design):
        return qft_overlay.project(policy, coherent, design)
    fa = engine.load().fullalg
    qft_overlay._check_reference(fa, coherent, "QFT overlay")
    plan = qft_overlay.parse_design(design)
    steps = phase_overlay.parse_phase(design)
    phase_plan = phase_overlay.phase_plan(policy, coherent, steps, refuse=qft_overlay._refuse,
                                          cutoffs=phase_overlay.parse_cutoffs(design))
    j = qft_overlay.price_design(policy, coherent, plan, base=int(coherent["T_base"]), rotations=int(coherent["rotations"]),
                                 peak_extra=coherent["peak_extra"], phase_plan=phase_plan)
    added = j["catalystQubits"] + j["workspaceQubits"]
    peak = int(coherent["qubits_peak"]) + added
    out = qft_overlay.project(policy, coherent, None)          # the static text fields, as the same rule words them
    out.update({"T": j["T"], "TBase": j["TBase"], "rotations": j["rotations"], "tPerRotation": j["tPerRotation"],
                "eps": j["eps"], "families": j["families"], "substituted": j["substituted"],
                "catalysed": j["catalysed"], "catalyst": j["catalyst"], "identity": j["identity"],
                "budget": j["budget"], "catalystQubits": j["catalystQubits"], "workspaceQubits": j["workspaceQubits"],
                "qubitsPeak": peak, "qubitsUpperBound": int(coherent["qubits"]) + added, "qubitTimesT": peak * j["T"]})
    out.pop("qubits", None)
    if added:
        out["qubits"] = peak            # `mapping.ranked_price_of` ranks it: a catalyst always exists beside a step
    out["phaseSteps"] = j["phaseSteps"]
    return out


#: The keys of a coherent export's design body as ForShor prints it beside the coherent readout: the QFT families
#: (`qft`), the catalytic and method steps (`phase_product`) and the global method (`synthesis`). No `modmul`.
BODY_KEYS = ("schema", "qft", "phase_product", "synthesis")
FAMILIES = ("data", "work", "scratch", "exponent")
HYBRID_FAMILIES = ("data", "work", "comparator", "exponent")
SELECTION_SCHEMA = "forshor.full-run-selection/v1"
DESIGN_SCHEMA = "forshor.design-local/v1"


def export_problem(document, *, hybrid=False):
    """Why the full-run selection of a coherent export is not the shape ForShor prints for a design beside the coherent
    readout, or None when it is: a `forshor.full-run-selection/v1` object naming a `forshor.design-local/v1` body of
    `qft` (data, work, scratch and exponent, or comparator beside the hybrid instead of scratch), `phase_product` and
    `synthesis`, and nothing else. Shape only; the values are `full_run_design.design_of`'s and `fallback_overlay`'s."""
    selection = document.get("submitted_full_run") if isinstance(document, dict) else None
    body = selection.get("design") if isinstance(selection, dict) else None
    if not (isinstance(selection, dict) and set(selection) == {"schema", "design"} and selection.get("schema") == SELECTION_SCHEMA
            and isinstance(body, dict) and body.get("schema") == DESIGN_SCHEMA and set(body) <= set(BODY_KEYS)):
        return "it is not a `forshor.full-run-selection/v1` object naming a `forshor.design-local/v1` design body"
    if not any(body.get(key) for key in BODY_KEYS[1:]):
        return "the design body names nothing"
    families = body.get("qft", {})
    allowed = HYBRID_FAMILIES if hybrid else FAMILIES
    if not isinstance(families, dict) or not set(families) <= set(allowed):
        return f"its `qft` object names {sorted(set(families) - set(allowed)) if isinstance(families, dict) else families!r}, and offers {list(allowed)}"
    for key in ("phase_product", "synthesis"):
        if key in body and not isinstance(body[key], dict):
            return f"its `{key}` is not an object"
    return None
