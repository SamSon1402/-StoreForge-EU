from storeforge.transform.dedupe import Store, deduplicate, haversine_km, normalize


def _store(**kw) -> Store:
    base = dict(
        source_id="x",
        source="retailer_master",
        name="Intermarché",
        address="1 rue de la Paix",
        postal_code="93200",
        country="FR",
        lat=48.9300,
        lon=2.3500,
        siret=None,
    )
    base.update(kw)
    return Store(**base)


def test_normalize_strips_accents_and_noise():
    assert normalize("Intermarché SA Saint-Denis") == "intermarche saint denis"


def test_haversine_is_zero_for_same_point():
    assert haversine_km((48.0, 2.0), (48.0, 2.0)) == 0.0


def test_merges_same_store_across_feeds():
    stores = [
        _store(source_id="r1", source="retailer_master",
               name="Intermarché Saint-Denis", address="1 Rue de la Paix"),
        _store(source_id="p1", source="pos_export",
               name="ITM SAINT DENIS", address="1 rue de la paix",
               lat=48.9301, lon=2.3502),
        _store(source_id="far", name="Intermarché Lyon Confluence",
               address="5 Quai Perrache", postal_code="69002",
               lat=45.7400, lon=4.8200),
    ]
    merged = deduplicate(stores)
    assert len(merged) == 2  # the two Saint-Denis rows collapse; Lyon stays apart
    assert sorted(len(m.merged_source_ids) for m in merged) == [1, 2]


def test_siret_forces_match_across_postal_codes():
    stores = [
        _store(source_id="a", name="Foo", siret="12345678900011"),
        _store(source_id="b", name="Totally Different", address="elsewhere",
               postal_code="99999", lat=10.0, lon=10.0, siret="12345678900011"),
    ]
    assert len(deduplicate(stores)) == 1


def test_survivor_is_most_complete_record():
    stores = [
        _store(source_id="sparse", source="azure_iot",
               name="Intermarché Saint-Denis", address="", siret=None),
        _store(source_id="full", source="retailer_master",
               name="Intermarché Saint-Denis", address="1 rue de la Paix",
               siret="12345678900011"),
    ]
    [merged] = deduplicate(stores)
    assert merged.survivor.source_id == "full"
