from pulse.audit import (
    PROVINCES,
    duplicate_observations,
    find_gaps,
    merge_by_time,
    readings_until_warmer,
    rolling_avg,
    sliding_max,
    with_province,
)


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


def timed(observed: str, temp: float = 1.0, city: str = "toronto") -> dict:
    return {"city": city, "temp_c": temp, "observed_at": observed}


def test_no_gaps_when_readings_are_15_min_apart() -> None:
    rows = [timed("2026-12-18T10:00"), timed("2026-12-18T10:15"), timed("2026-12-18T10:30")]
    assert find_gaps(rows) == []


def test_finds_a_gap() -> None:
    rows = [timed("2026-12-18T10:00"), timed("2026-12-18T10:15"), timed("2026-12-18T11:00")]
    assert find_gaps(rows) == [("2026-12-18T10:15", "2026-12-18T11:00", 45.0)]


def test_rolling_avg_matches_recomputing_each_window() -> None:
    values = [-3.5, -3.1, -2.8, -2.0, -1.5, -1.9]
    expected = [round(sum(values[i:i + 3]) / 3, 2) for i in range(len(values) - 2)]
    assert rolling_avg(values, 3) == expected


def test_rolling_avg_needs_enough_values() -> None:
    assert rolling_avg([1.0, 2.0], 3) == []


def test_merge_interleaves_by_time() -> None:
    a = [timed("2026-12-18T10:00"), timed("2026-12-18T10:30")]
    b = [timed("2026-12-18T10:15", city="montreal"), timed("2026-12-18T10:45", city="montreal")]
    merged = merge_by_time(a, b)
    assert [r["city"] for r in merged] == ["toronto", "montreal", "toronto", "montreal"]


def test_merge_with_one_empty_list() -> None:
    a = [timed("2026-12-18T10:00")]
    assert merge_by_time(a, []) == a
    assert merge_by_time([], a) == a


def test_until_warmer_waits_through_a_cold_dip() -> None:
    temps = [-3.5, -3.2, -4.0, -3.6, -2.0]
    assert readings_until_warmer(temps) == [1, 3, 1, 1, 0]


def test_until_warmer_is_zero_when_it_only_gets_colder() -> None:
    assert readings_until_warmer([3.0, 2.0, 1.0]) == [0, 0, 0]


def test_until_warmer_ignores_an_equal_temperature() -> None:
    assert readings_until_warmer([1.0, 1.0, 2.0]) == [2, 1, 0]


def test_sliding_max_matches_recomputing_each_window() -> None:
    values = [-3.5, -3.2, -4.0, -3.6, -2.0, -2.4]
    expected = [max(values[i:i + 3]) for i in range(len(values) - 2)]
    assert sliding_max(values, 3) == expected


def test_sliding_max_needs_enough_values() -> None:
    assert sliding_max([1.0, 2.0], 3) == []


def test_sliding_max_window_of_one_is_the_values() -> None:
    assert sliding_max([1.0, -2.0, 3.0], 1) == [1.0, -2.0, 3.0]
