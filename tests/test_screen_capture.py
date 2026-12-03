import pytest

from snaptranslate.core.capture.screen_capture import capture_region


@pytest.mark.parametrize(("width", "height"), [(0, 10), (10, 0), (-1, 5)])
def test_capture_rejects_empty_or_negative_regions(width: int, height: int) -> None:
    with pytest.raises(ValueError, match="positive"):
        capture_region(0, 0, width, height)
