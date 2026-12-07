from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pytest

from backend.app.services.common import BUSINESS_ZONE, as_local, to_iso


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
