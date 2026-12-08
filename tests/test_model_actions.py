from snaptranslate.ui.model_actions import model_action_visibility


BASE_MODEL = "m2m100-418m-int8"
HIGH_ACCURACY_MODEL = "m2m100-1-2b-int8"


def test_uninstalled_optional_model_shows_download_and_import():
    assert model_action_visibility(
        HIGH_ACCURACY_MODEL,
        installed_model_ids=set(),
        downloadable_model_ids={HIGH_ACCURACY_MODEL},
        protected_model_ids={BASE_MODEL},
        active_model_id=BASE_MODEL,
    ) == (True, True, False, False)


def test_embedded_base_model_can_be_activated_but_never_removed():
    assert model_action_visibility(
        BASE_MODEL,
        installed_model_ids={BASE_MODEL, HIGH_ACCURACY_MODEL},
        downloadable_model_ids=set(),
        protected_model_ids={BASE_MODEL},
        active_model_id=HIGH_ACCURACY_MODEL,
    ) == (False, False, True, False)


def test_installed_optional_model_can_be_activated_or_removed():
    assert model_action_visibility(
        HIGH_ACCURACY_MODEL,
        installed_model_ids={BASE_MODEL, HIGH_ACCURACY_MODEL},
        downloadable_model_ids=set(),
        protected_model_ids={BASE_MODEL},
        active_model_id=BASE_MODEL,
    ) == (False, False, True, True)


def test_active_model_has_no_actions_even_if_it_is_optional():
    assert model_action_visibility(
        HIGH_ACCURACY_MODEL,
        installed_model_ids={BASE_MODEL, HIGH_ACCURACY_MODEL},
        downloadable_model_ids=set(),
        protected_model_ids={BASE_MODEL},
        active_model_id=HIGH_ACCURACY_MODEL,
    ) == (False, False, False, False)


def test_active_embedded_model_has_no_actions():
    assert model_action_visibility(
        BASE_MODEL,
        installed_model_ids={BASE_MODEL, HIGH_ACCURACY_MODEL},
        downloadable_model_ids=set(),
        protected_model_ids={BASE_MODEL},
        active_model_id=BASE_MODEL,
    ) == (False, False, False, False)
