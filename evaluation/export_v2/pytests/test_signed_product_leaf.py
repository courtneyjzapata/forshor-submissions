"""The signed-product leaf declaration (`export_v2.signed_product_leaf`) and its arithmetic: the compiled object is exactly
`{schema, form}`, every other spelling is refused by name, the other forms are read exactly as `phase_leaf` reads them, the
T and qubit formulas agree with the engine's own bloqs, and the results contract's block checker refuses a tampered block.
Each test names the production change that would fail it. The engine-reading tests are marked slow (`--runslow`)."""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from export_v2 import mapping, phase_leaf as L, signed_product_leaf as S  # noqa: E402

SEL = {"schema": L.SCHEMA, "form": S.FORM}


# ----------------------------------------------------------------------------------------------- the declaration
def test_the_declaration_prints_exactly_its_form():
    # Fails if the leaf prints a method or a ceiling, or loses its schema.
    leaf = S.leaf_of_selection(dict(SEL))
    assert isinstance(leaf, S.SignedProductLeaf) and leaf.form == S.FORM and leaf.printed
    assert leaf.selection() == SEL and leaf.label() == {"form": S.FORM} and leaf.declared() == {}
    assert leaf.canonical() is leaf and leaf.declared_kind() == "deterministic"
    assert leaf.params_sha256() == S.leaf_of_selection(dict(SEL)).params_sha256()
    assert leaf.params_sha256() != L.Leaf("rotations", method="fallback").params_sha256()


@pytest.mark.parametrize("bad", [
    {**SEL, "method": "fallback"}, {**SEL, "max_error": "1e-7"}, {**SEL, "extra": 1}, {"form": S.FORM},
    {"schema": "forshor.phase-leaf/v0", "form": S.FORM}, {"schema": L.SCHEMA, "form": S.FORM, "rest": "direct"},
])
def test_every_other_spelling_of_the_form_is_refused_by_name(bad):
    # Fails if a compiled object that is not exactly {schema, form} is read as the signed-product leaf.
    with pytest.raises(L.LeafRefused) as e:
        S.leaf_of_selection(bad)
    assert e.value.cls == f"{S.CLASS}-malformed"


@pytest.mark.parametrize("sel", [
    {"schema": L.SCHEMA, "form": "rotations", "method": "fallback"},
    {"schema": L.SCHEMA, "form": "cma", "max_error": "25e-5", "max_leaf_bits": 24, "rest": "mixed_fallback"},
    {"schema": L.SCHEMA, "form": "cma", "max_error": "1e-7"},
])
def test_the_other_forms_are_read_exactly_as_phase_leaf_reads_them(sel):
    # Fails if the dispatcher changes what an existing form parses to (the byte-identity of every non-shell leaf).
    assert S.leaf_of_selection(copy.deepcopy(sel)) == L.leaf_of_selection(copy.deepcopy(sel))
    doc = {L.LEAF_KEY: copy.deepcopy(sel)}
    assert S.parse_leaf(doc) == L.parse_leaf(copy.deepcopy(doc)) and S.printed_leaf(doc) == L.printed_leaf(copy.deepcopy(doc))


@pytest.mark.parametrize("bad", [{**SEL, "form": "rotations"}, {"schema": L.SCHEMA, "form": "signedproduct"},
                                 {"schema": L.SCHEMA, "form": "signed-product"}])
def test_phase_leaf_alone_refuses_the_form_so_an_unwired_reader_fails_closed(bad):
    # Fails if `phase_leaf` (frozen, hashed into a fingerprint) learned the form: a reader that was not updated must refuse.
    with pytest.raises(L.LeafRefused):
        L.leaf_of_selection(bad)


def test_the_form_on_a_triple_product_document_or_beside_a_primitive_is_refused():
    # Fails if the leaf is read on a PhaseTripleProduct document, or beside the legacy submitted_primitive selector.
    with pytest.raises(L.LeafRefused) as e:
        S.parse_leaf({"schema": "forshor.ptp-policy/v1", L.LEAF_KEY: dict(SEL)})
    assert e.value.cls == f"{S.CLASS}-ptp"
    with pytest.raises(L.LeafRefused) as e:
        S.parse_leaf({L.LEAF_KEY: dict(SEL), L.PRIMITIVE_KEY: dict(L.UNIFORM_SELECTION)})
    assert e.value.cls == f"{S.CLASS}-twice"
    assert S.parse_leaf({}) is None and S.parse_leaf({L.PRIMITIVE_KEY: L.UNIFORM_SELECTION}).form == "uniform"


def test_the_variant_key_separates_the_leaf_row_from_the_plain_row():
    # Fails if the shell leaf's result could be a repeat of the plain result or of another leaf of the same tables.
    plain = L.variant_key("Ada", "d" * 64, None)
    shell = L.variant_key("Ada", "d" * 64, S.SignedProductLeaf())
    rot = L.variant_key("Ada", "d" * 64, L.Leaf("rotations", method="fallback"))
    assert shell["leafForm"] == S.FORM and plain != shell != rot
    assert shell == L.variant_key("ada", "d" * 64, S.leaf_of_selection(dict(SEL)))


def test_the_name_is_held_in_one_constant_per_layer():
    # Fails if the form label is spelled outside its layer's one constant (a rename must be a mechanical edit).
    root = Path(__file__).resolve().parents[2]
    from scripts.ci import policy_source
    import archive_policy
    assert policy_source.SHELL_LEAF_FORM == S.FORM == archive_policy.SHELL_LEAF_FORM
    assert policy_source.SHELL_LEAF_CLASS == S.CLASS and policy_source.SHELL_LEAF_CTOR == S.NAME
    for name in ("signed_product_overlay.py", "mapping.py", "pricing.py", "request.py"):
        text = (root / "export_v2" / name).read_text()
        assert '"signed_product"' not in text and "'signed_product'" not in text, name


# ----------------------------------------------------------------------------------------------- the formulas
def test_closed_forms_at_the_published_widths():
    # Fails if a closed form moves: 24 w - 16 at 11, 29, 31 are the scope's published 248, 680, 728.
    assert [S.shell_saving_square(w) for w in (11, 29, 31)] == [248, 680, 728]
    assert S.board_leaf_t_square(11) == 2184 and S.shell_leaf_t_square(11) == 1936
    assert all(S.shell_qubit_charge(w, w) == 2 * w + 1 for w in range(1, 80))
    assert S.shell_qubits_total(11, 11) == 67 and S.board_leaf_qubits(11, 11) == 44
    assert [S.shell_qubit_charge(a, b) for a, b in ((3, 5), (5, 3), (11, 10), (10, 11), (20, 8), (8, 20), (2, 2050))] == \
        [7, 3, 19, 21, 0, 17, 5]


@pytest.mark.parametrize("bad", [(0, 3), (3, 0), (-1, 2)])
def test_a_non_positive_width_is_refused(bad):
    # Fails if a degenerate leaf is charged a qubit count.
    with pytest.raises(L.LeafRefused):
        S.shell_qubit_charge(*bad)


@pytest.mark.slow
@pytest.mark.parametrize("w", [2, 3, 5, 8, 11, 16, 29, 31, 35, 48])
def test_the_t_closed_form_is_the_engines_own_split(w):
    # Fails if the engine's SignedProduct or ProductPhaseLeaf cost moves from 16 w^2 and 16 w^2 + 24 w - 16.
    shell, board = S.leaf_costs(w, w)
    assert (shell, board) == (S.shell_leaf_t_square(w), S.board_leaf_t_square(w))
    assert board - shell == 24 * w - 16
    cshell, cboard = S.leaf_costs(w, w, controlled=True)
    assert (cshell, cboard) == (shell, board)               # the controlled leaves differ from the plain ones by the same 4 (lx + lz)


@pytest.mark.slow
@pytest.mark.parametrize("shape", [(3, 5), (5, 3), (11, 10), (20, 8), (8, 20), (64, 64), (2, 100)])
def test_lopsided_leaves_cost_what_the_engine_says(shape):
    # Fails if the shell saves nothing on a leaf it is applied to (every shape must be strictly cheaper).
    shell, board = S.leaf_costs(*shape)
    assert shell < board and (board - shell) % 8 == 0


@pytest.mark.slow
def test_the_qubit_formulas_are_the_engines_qubit_counts():
    # Fails if Qualtran's QubitCount of SignedProduct or of the board leaf is no longer the formula the charge is built from.
    from export_v2 import engine
    fa = engine.load().fullalg
    from l2q_full.catalysis.leaf import SignedProduct
    from qualtran.resource_counting import QubitCount, get_cost_value
    for lx in (1, 2, 3, 5, 8, 11, 20, 29):
        for lz in (1, 2, 3, 5, 8, 11, 20, 29):
            assert get_cost_value(SignedProduct(lx, lz), QubitCount()) == S.shell_qubits_total(lx, lz), (lx, lz)
            assert get_cost_value(fa.cc.ProductPhaseLeaf(lx, lz), QubitCount()) == S.board_leaf_qubits(lx, lz), (lx, lz)


@pytest.mark.slow
def test_the_shell_is_exact_on_every_small_input():
    # Fails if SignedProduct stops computing p = s(x) s(z) mod 2^(lx + lz) and uncomputing it (the scope's 1,616 pairs).
    from export_v2 import engine
    engine.load()
    from l2q_full.catalysis.leaf import SignedProduct
    n = 0
    for lx, lz in ((2, 2), (3, 3), (3, 4), (4, 3), (4, 4), (5, 5)):
        bloq, inv = SignedProduct(lx, lz), SignedProduct(lx, lz, uncompute=True)
        for x in range(1 << lx):
            for z in range(1 << lz):
                sx = x - (1 << lx) if x >> (lx - 1) else x          # the registers are signed integers
                sz = z - (1 << lz) if z >> (lz - 1) else z
                p = int(bloq.call_classically(x=sx, z=sz, p=0)[2])
                assert p == (sx * sz) % (1 << (lx + lz)), (lx, lz, x, z)
                assert int(inv.call_classically(x=sx, z=sz, p=p)[2]) == 0, (lx, lz, x, z)
                n += 1
    assert n == 1616


# ----------------------------------------------------------------------------------------------- the contract
def block(**over):
    base = {"schema": L.PRICE_SCHEMA, "form": S.FORM, "rule": "signed-product-leaf-v1", "rankedT": 1.0e11, "tKind": "deterministic",
            "params": {"route": "reference-measured", "baseT": 1.1e11, "baseQubits": 9000, "shellDeltaT": -10, "extraQubits": 5,
                       "baseExpected": False}, "ledger": {"rule": "x"}, "sites": {"step1": {"leaves": 1}}, "qubits": 9005}
    out = copy.deepcopy(base)
    for k, v in over.items():
        if k.startswith("params."):
            out["params"][k.split(".", 1)[1]] = v
        else:
            out[k] = v
    return out


def test_a_well_formed_block_passes_and_reads_as_its_declaration():
    # Fails if the contract refuses the form it is meant to carry.
    assert mapping.check_leaf_block(block(), "full")
    assert mapping.leaf_declaration_of(block()) == {"form": S.FORM}
    assert mapping.leaf_declared_kind({"form": S.FORM}) == "deterministic"
    pp = block(qubits=9005)
    del pp["sites"]
    assert mapping.check_leaf_block(pp, "pp")


@pytest.mark.parametrize("tamper", [
    {"params.shellDeltaT": 10}, {"params.shellDeltaT": 0}, {"params.shellDeltaT": -10.0}, {"params.extraQubits": -1},
    {"params.extraQubits": 6}, {"qubits": 9006}, {"tKind": "expected"}, {"method": "fallback"}, {"form": "cma"},
    {"rankedT": -1.0}, {"schema": "x"}, {"params.baseQubits": "9000"},
])
def test_a_tampered_block_is_refused(tamper):
    # Fails if the contract accepts a block whose T saving, Q arithmetic, kind, method or schema was forged.
    with pytest.raises(ValueError):
        mapping.check_leaf_block(block(**tamper), "full")


def test_a_full_block_beside_an_expected_run_price_must_say_so():
    # Fails if an expected base price is published as a deterministic leaf T, or a deterministic one as expected.
    exp = block(tKind="expected", **{"params.baseExpected": True})
    assert mapping.check_leaf_block(exp, "full")
    with pytest.raises(ValueError):
        mapping.check_leaf_block(block(**{"params.baseExpected": True}), "full")
    with pytest.raises(ValueError):
        mapping.check_leaf_block(block(tKind="expected"), "full")
    assert mapping.check_leaf_pairing([block(), block(**{"params.route": "x"})]) == {"form": S.FORM}
    assert mapping.check_leaf_pairing([block(), exp]) == {"form": S.FORM}


def test_pairing_refuses_a_submission_whose_panels_name_different_declarations():
    # Fails if one submission can carry a shell block on one board and another leaf (or none) on the other.
    other = {"schema": L.PRICE_SCHEMA, "form": "rotations", "method": "fallback", "rule": "r", "rankedT": 1.0, "tKind": "expected",
             "params": {}, "ledger": {}}
    with pytest.raises(ValueError):
        mapping.check_leaf_pairing([block(), other])
    with pytest.raises(ValueError):
        mapping.check_leaf_pairing([block(), None])


def test_the_leaf_record_grammar_is_the_results_contracts():
    """Fails if the producer admits a record the results contract's leaf grammar refuses (prose, a nested list of lists, a key that
    starts with a digit, a label that starts with a digit, too many entries) or refuses one it admits."""
    ok = mapping.leaf_record_ok
    assert ok({"route": "reference-coherent", "shellDeltaT": -5, "baseT": 1.5e12, "flag": True, "none": None, "sha": "sha256:ab12"})
    assert ok({"shapes": [{"lx": 3, "lz": 3, "leaves": 2}], "ratio": "1/3", "ceiling": "25e-5", "xs": [1, 2, 3]})
    assert not ok({"rule": "unchanged: the rotations stay"})          # prose
    assert not ok({"shapes": [[1, 2, 3]]})                            # a list of lists
    assert not ok({"1bad": 1})                                        # a key that starts with a digit
    assert not ok({"sha": "3abc"})                                    # neither a rational nor a label
    assert not ok({"xs": list(range(257))})                           # too long
    assert not ok({"a": {"b": {"c": 1}}})                             # a record of records of records
    assert not ok({"x": float("nan")})
