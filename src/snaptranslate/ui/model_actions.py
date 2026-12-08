"""Visibility rules for translation-model actions in the settings UI."""

from __future__ import annotations

from collections.abc import Collection


def model_action_visibility(
    model_id: str,
    installed_model_ids: Collection[str],
    downloadable_model_ids: Collection[str],
    protected_model_ids: Collection[str],
    active_model_id: str,
) -> tuple[bool, bool, bool, bool]:
    """Return visibility for download, import, activate, and remove actions."""
    if not model_id or model_id == active_model_id:
        return False, False, False, False

    is_installed = model_id in installed_model_ids
    can_download = model_id in downloadable_model_ids and not is_installed
    can_import = not is_installed
    can_activate = is_installed
    can_remove = is_installed and model_id not in protected_model_ids
    return can_download, can_import, can_activate, can_remove
