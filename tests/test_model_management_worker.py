from snaptranslate.ui.translation_worker import ModelManagementWorker


def test_model_management_worker_cancel_sets_thread_safe_event() -> None:
    worker = ModelManagementWorker("install", "m2m100-1-2b-int8")

    assert not worker.cancel_event.is_set()
    worker.cancel()
    assert worker.cancel_event.is_set()
