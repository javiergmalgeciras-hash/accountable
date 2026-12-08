from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from backend.app.services.common import (
    BUSINESS_ZONE,
    add_elapsed,
    as_instant,
    as_local,
    to_iso,
)


def test_datetime_api_values_include_an_explicit_business_offset():
    instant = datetime(2026, 11, 17, 11, 0, tzinfo=UTC)
    value = to_iso(instant)

    assert value.startswith("2026-11-17T")
    assert "+" in value or value.endswith("Z")
    assert as_local(instant).hour == instant.astimezone(BUSINESS_ZONE).hour


@pytest.mark.skipif(
    not isinstance(BUSINESS_ZONE, ZoneInfo),
    reason="La base IANA de zonas no está disponible en este sistema.",
)
def test_center_local_time_tracks_the_spring_daylight_transition():
    before = datetime(2026, 3, 29, 0, 30, tzinfo=UTC)
    after = datetime(2026, 3, 29, 1, 30, tzinfo=UTC)

    assert to_iso(before) == "2026-03-29T01:30:00+01:00"
    assert to_iso(after) == "2026-03-29T03:30:00+02:00"


@pytest.mark.skipif(
    not isinstance(BUSINESS_ZONE, ZoneInfo),
    reason="La base IANA de zonas no está disponible en este sistema.",
)
def test_elapsed_duration_crosses_spring_and_autumn_transitions_in_real_time():
    spring_start = datetime(2026, 3, 29, 1, 30)
    autumn_start = datetime(2026, 10, 25, 1, 30)

    spring_end = add_elapsed(spring_start, timedelta(minutes=120))
    autumn_end = add_elapsed(autumn_start, timedelta(minutes=120))

    assert spring_end.isoformat() == "2026-03-29T04:30:00+02:00"
    assert autumn_end.isoformat() == "2026-10-25T02:30:00+01:00"
    assert as_instant(spring_end) - as_instant(spring_start) == timedelta(minutes=120)
    assert as_instant(autumn_end) - as_instant(autumn_start) == timedelta(minutes=120)


@pytest.mark.skipif(
    not isinstance(BUSINESS_ZONE, ZoneInfo),
    reason="La base IANA de zonas no está disponible en este sistema.",
)
def test_ambiguous_autumn_candidate_uses_the_first_occurrence():
    origin = datetime(2026, 10, 25, 1, 30)
    duration = timedelta(minutes=120)
    before_end = datetime(2026, 10, 25, 2, 45, tzinfo=BUSINESS_ZONE, fold=0)
    after_end = datetime(2026, 10, 25, 2, 45, tzinfo=BUSINESS_ZONE, fold=1)
    end = add_elapsed(origin, duration)

    assert as_instant(before_end) < as_instant(end)
    assert as_instant(after_end) > as_instant(end)
