"""Aircraft photo URLs with a doubled scheme from FR24's side-view fallback."""

from unittest.mock import MagicMock

import pytest

from custom_components.flightradar24.api.flight import FlightProcessor
from custom_components.flightradar24.api.helper import normalize_url

SIDEVIEW_URL = "https://www.flightradar24.com/static/images/sideviews/thumbnails/P28A.jpg"

# FR24 flight details (trimmed) for a private Piper with no JetPhotos picture:
# the side-view fallback thumbnail arrives with the scheme twice.
DETAILS = {
    "identification": {"id": "3d9a1f2b", "number": {"default": None}, "callsign": "N6942J"},
    "aircraft": {
        "registration": "N6942J",
        "model": {"text": "Piper Cherokee Archer II", "code": "P28A"},
        "images": {"thumbnails": [{"src": "https:" + SIDEVIEW_URL}], "medium": None, "large": None},
    },
}


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("https:" + SIDEVIEW_URL, SIDEVIEW_URL),
        ("http:" + SIDEVIEW_URL, SIDEVIEW_URL),
        (SIDEVIEW_URL, SIDEVIEW_URL),
        ("https://cdn.jetphotos.com/200/5/1_tb.jpg", "https://cdn.jetphotos.com/200/5/1_tb.jpg"),
        ("https://https.example.com/a.jpg", "https://https.example.com/a.jpg"),
        (None, None),
    ],
)
def test_normalize_url(raw, expected):
    assert normalize_url(raw) == expected


def test_flight_data_fixes_sideview_thumbnail():
    processor = FlightProcessor(
        MagicMock(), MagicMock(), -1, 100000, MagicMock(), "1,1,-1,-1"
    )
    data = processor._get_flight_data(DETAILS)
    assert data["aircraft_photo_small"] == SIDEVIEW_URL
    assert data["aircraft_photo_medium"] is None
    assert data["aircraft_photo_large"] is None
