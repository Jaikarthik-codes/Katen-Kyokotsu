VALID_THEME = {
    "bg": "#000000",
    "card": "#111111",
    "text": "#FFFFFF",
    "muted": "#AAAAAA",
    "accent": "#FF7A1A",
    "accent_ink": "#000000",
    "done": "#FF7A1A",
    "warm": "#FACC15",
    "font": "Inter",
    "radius": 8,
}


def test_requires_device(client):
    assert client.get("/api/settings").status_code == 401
    assert client.patch("/api/settings", json={}).status_code == 401


def test_settings_defaults(unlocked_client):
    s = unlocked_client.get("/api/settings").json()
    assert (s["timezone"], s["week_start"], s["theme"]) == ("Asia/Kolkata", 0, "shinobi-ember")
    assert s["custom_theme"] is None
    assert "pin_hash" not in s
    assert set(s) == {
        "display_name",
        "timezone",
        "week_start",
        "theme",
        "custom_theme",
        "daily_summary_time",
        "reminders_enabled",
    }


def test_patch_settings_validates_timezone(unlocked_client):
    ok = unlocked_client.patch("/api/settings", json={"timezone": "Europe/London"})
    assert ok.status_code == 200
    assert ok.json()["timezone"] == "Europe/London"
    assert unlocked_client.patch("/api/settings", json={"timezone": "Mars/Base"}).status_code == 422


def test_patch_is_partial(unlocked_client):
    unlocked_client.patch("/api/settings", json={"display_name": "Naruto", "week_start": 6})
    s = unlocked_client.patch("/api/settings", json={"theme": "sunrise"}).json()
    assert (s["display_name"], s["week_start"], s["theme"]) == ("Naruto", 6, "sunrise")
    assert unlocked_client.get("/api/settings").json() == s


def test_patch_validation(unlocked_client):
    for body in ({"week_start": 7}, {"week_start": -1}, {"display_name": "x" * 41}):
        assert unlocked_client.patch("/api/settings", json=body).status_code == 422


def test_unknown_theme_rejected(unlocked_client):
    assert unlocked_client.patch("/api/settings", json={"theme": "neon"}).status_code == 422


def test_custom_theme_requires_hex(unlocked_client):
    bad = {**VALID_THEME, "bg": "black"}
    assert unlocked_client.patch("/api/settings", json={"custom_theme": bad}).status_code == 422
    bad_radius = {**VALID_THEME, "radius": 29}
    assert (
        unlocked_client.patch("/api/settings", json={"custom_theme": bad_radius}).status_code == 422
    )


def test_custom_theme_roundtrip_and_clear(unlocked_client):
    r = unlocked_client.patch(
        "/api/settings", json={"theme": "custom", "custom_theme": VALID_THEME}
    )
    assert r.status_code == 200
    assert r.json()["custom_theme"] == VALID_THEME
    cleared = unlocked_client.patch("/api/settings", json={"custom_theme": None}).json()
    assert cleared["custom_theme"] is None


def test_summary_time_and_reminders(unlocked_client):
    r = unlocked_client.patch(
        "/api/settings", json={"daily_summary_time": "20:15:00", "reminders_enabled": False}
    ).json()
    assert r["daily_summary_time"] == "20:15:00"
    assert r["reminders_enabled"] is False
    r = unlocked_client.patch("/api/settings", json={"daily_summary_time": None}).json()
    assert r["daily_summary_time"] is None
