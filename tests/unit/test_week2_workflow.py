from tools_week2.run_week2 import comparable


def test_result_order_does_not_change_equivalence():
    rows = [{"static_edge": "a", "label": "UNKNOWN"}, {"static_edge": "b", "label": "CONFIRMED_ENDPOINT"}]
    assert comparable(rows) == comparable(list(reversed(rows)))


def test_different_result_is_not_hidden_by_order_normalization():
    a = [{"static_edge": "a", "label": "UNKNOWN"}]
    b = [{"static_edge": "a", "label": "CONFIRMED_ENDPOINT"}]
    assert comparable(a) != comparable(b)
