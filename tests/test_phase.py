from wgs.stages.phase import relation


def test_relation_needs_both_changes_in_one_phase_block():
    a = {"ps": 100, "alt_on": 0}
    assert relation(a, {"ps": 100, "alt_on": 0}) == "same_copy"
    assert relation(a, {"ps": 100, "alt_on": 1}) == "different_copies"
    assert relation(a, {"ps": 200, "alt_on": 1}) == "not_linked"  # different blocks: no read links them
    assert relation(a, None) == "not_linked"  # one change unphased
    assert relation({"ps": None, "alt_on": 0}, {"ps": None, "alt_on": 1}) == "not_linked"


def test_only_genes_with_two_changes_are_read_and_only_between_them():
    import pandas as pd

    from wgs.stages.phase import pairable, spans

    want = pd.DataFrame({"gene": ["A", "A", "A", "B"], "chrom": ["1", "1", "1", "2"],
                         "pos": [5000, 9000, 7000, 100]})
    kept = pairable(want)
    assert set(kept["gene"]) == {"A"}  # one change can't form a pair: B is not read at all
    assert spans(kept, "chr", pad=1000) == "chr1\t3999\t10000\n"  # BED is 0-based, padded on both sides
