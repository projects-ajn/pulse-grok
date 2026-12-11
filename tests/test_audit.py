from pulse.audit import PROVINCES, duplicate_observations, with_province


def row(city: str, observed: str | None) -> dict:
    r = {"city": city, "temp_c": 1.0}
    if observed is not None:
        r["observed_at"] = observed
    return r


def test_no_duplicates() -> None:
    assert duplicate_observations([row("toronto", "a"), row("toronto", "b")]) == {}


def test_finds_a_repeated_observation() -> None:
    rows = [row("toronto", "a"), row("toronto", "b"), row("toronto", "a")]
    assert duplicate_observations(rows) == {"a": 2}


def test_rows_without_observed_at_are_ignored() -> None:
    assert duplicate_observations([row("toronto", None), row("toronto", None)]) == {}


def test_join_attaches_province() -> None:
    joined = with_province([row("toronto", "a"), row("halifax", "b")], PROVINCES)
    assert [r["province"] for r in joined] == ["ON", "NS"]


def test_join_leaves_unknown_city_empty() -> None:
    joined = with_province([row("atlantis", "a")], PROVINCES)
    assert joined[0]["province"] is None
