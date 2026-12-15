from __future__ import annotations

import zipfile

import pytest

from gcl_transcriber import updater


def test_version_tuple_parses_release_versions() -> None:
    assert updater._version_tuple("v1.12.3") == (1, 12, 3)


@pytest.mark.parametrize("value", ["", "1.x", "1..2", "1.2-beta"])
def test_version_tuple_rejects_non_numeric_versions(value: str) -> None:
    with pytest.raises(ValueError):
        updater._version_tuple(value)


def test_check_for_update_returns_none_for_current_release(monkeypatch) -> None:
    monkeypatch.setattr(
        updater,
        "_read_json",
        lambda *_args: {"tag_name": f"v{updater.APP_VERSION}", "assets": []},
    )
    assert updater.check_for_update() is None


def test_check_for_update_validates_manifest_and_release_asset(monkeypatch) -> None:
    archive_url = (
        "https://github.com/linhnhimdzno1-web/"
        "GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/releases/download/v0.3.0/"
        "GIA-CAT-LINH-Windows.zip"
    )
    manifest_url = "https://github.com/example/release/download/manifest.json"
    digest = "a" * 64
    responses = iter(
        [
            {
                "tag_name": "v0.3.0",
                "assets": [
                    {"name": updater.MANIFEST_NAME, "browser_download_url": manifest_url},
                    {"name": "GIA-CAT-LINH-Windows.zip", "browser_download_url": archive_url},
                ],
                "body": "Improvements",
            },
            {"version": "0.3.0", "download_url": archive_url, "sha256": digest},
        ]
    )
    monkeypatch.setattr(updater, "_read_json", lambda *_args: next(responses))
    result = updater.check_for_update()
    assert result is not None
    assert result.version == "0.3.0"
    assert result.sha256 == digest


def test_check_for_update_rejects_download_outside_release_assets(monkeypatch) -> None:
    manifest_url = "https://github.com/example/release/download/manifest.json"
    responses = iter(
        [
            {
                "tag_name": "v0.3.0",
                "assets": [{"name": updater.MANIFEST_NAME, "browser_download_url": manifest_url}],
            },
            {
                "version": "0.3.0",
                "download_url": "https://example.com/app.zip",
                "sha256": "b" * 64,
            },
        ]
    )
    monkeypatch.setattr(updater, "_read_json", lambda *_args: next(responses))
    with pytest.raises(RuntimeError):
        updater.check_for_update()


def test_safe_extract_rejects_zip_path_traversal(tmp_path) -> None:
    archive = tmp_path / "bad.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("../escape.txt", "not safe")
    with pytest.raises(RuntimeError, match="không an toàn"):
        updater._safe_extract(archive, tmp_path / "out")


def test_safe_extract_requires_expected_portable_executable(tmp_path) -> None:
    archive = tmp_path / "wrong.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("folder/readme.txt", "no executable")
    with pytest.raises(RuntimeError, match="định dạng portable"):
        updater._safe_extract(archive, tmp_path / "out")


def test_updater_executable_matches_windows_studio_build_name() -> None:
    # Keep the updater's expected filename aligned with both PyInstaller
    # workflows; otherwise a valid release archive cannot be installed.
    assert updater.APP_EXE == "GIA_CAT_LINH_AI_MUSIC_STUDIO.exe"


def test_safe_extract_finds_windows_studio_executable(tmp_path) -> None:
    archive = tmp_path / "studio.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr(
            f"GIA_CAT_LINH_AI_MUSIC_STUDIO/{updater.APP_EXE}",
            "portable executable placeholder",
        )

    extracted = updater._safe_extract(archive, tmp_path / "staging")

    assert extracted.name == "GIA_CAT_LINH_AI_MUSIC_STUDIO"
    assert (extracted / "GIA_CAT_LINH_AI_MUSIC_STUDIO.exe").is_file()
