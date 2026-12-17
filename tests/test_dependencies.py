import importlib.util


def test_tzdata_is_installed():
    # Vercel images may lack /usr/share/zoneinfo; ZoneInfo then needs the tzdata package.
    assert importlib.util.find_spec("tzdata") is not None
