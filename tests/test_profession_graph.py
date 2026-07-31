from _scripts.export_profession_graph import profession_group


def test_known_enrichment_group_wins():
    assert profession_group("sales_bd", "Founder") == "Sales & business development"


def test_title_fallback_groups_similar_roles():
    assert profession_group("", "VP Business Development") == "Sales & business development"
    assert profession_group("", "Machine Learning Engineer") == "Engineering & technology"


def test_unknown_title_is_kept_explicit():
    assert profession_group("", "") == "Other / unknown"
