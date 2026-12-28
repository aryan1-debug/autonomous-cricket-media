from cricket_media.video.media_assets import _is_reusable_license


def test_accepts_attribution_and_sharealike_commons_licenses():
    assert _is_reusable_license("CC BY 4.0")
    assert _is_reusable_license("CC BY-SA 4.0")
    assert _is_reusable_license("", "https://creativecommons.org/licenses/by/4.0/")


def test_rejects_noncommercial_and_no_derivatives_licenses():
    assert not _is_reusable_license("CC BY-NC-SA 4.0")
    assert not _is_reusable_license("CC BY-ND 4.0")
    assert not _is_reusable_license("", "https://creativecommons.org/licenses/by-nc/4.0/")
    assert not _is_reusable_license("", "https://creativecommons.org/licenses/by-nd/4.0/")


def test_accepts_public_domain_but_rejects_unknown_licenses():
    assert _is_reusable_license("Public domain")
    assert _is_reusable_license("CC0 1.0")
    assert not _is_reusable_license("All rights reserved")
    assert not _is_reusable_license("")
