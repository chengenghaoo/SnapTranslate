"""Check that the bundled PySide6 Qt WebEngine can host local WASM and workers.

Run on Windows with:
    py scripts/bergamot_webengine_smoke.py

This test makes no network requests and does not download any translation models.
"""

from __future__ import annotations

import json
import os
import sys

os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu --no-sandbox")

from PySide6.QtCore import QTimer
from PySide6.QtWebEngineCore import QWebEnginePage
from PySide6.QtWidgets import QApplication


HTML = """<!doctype html>
<html><head><meta charset="utf-8"></head><body>
<script>
(async () => {
  const wasmBytes = new Uint8Array([0, 97, 115, 109, 1, 0, 0, 0]);
  await WebAssembly.compile(wasmBytes);

  const workerSource = "onmessage = event => postMessage(event.data + 1);";
  const workerUrl = URL.createObjectURL(
    new Blob([workerSource], { type: "text/javascript" })
  );
  const worker = new Worker(workerUrl);
  const workerResult = await new Promise((resolve, reject) => {
    const timeout = setTimeout(() => reject(new Error("Worker timed out")), 3000);
    worker.onerror = event => {
      clearTimeout(timeout);
      reject(new Error(event.message || "Worker failed"));
    };
    worker.onmessage = event => {
      clearTimeout(timeout);
      resolve(event.data);
    };
    worker.postMessage(41);
  });
  worker.terminate();
  URL.revokeObjectURL(workerUrl);

  window.__bergamotSmokeResult = {
    webAssembly: typeof WebAssembly === "object",
    wasmCompiled: true,
    worker: typeof Worker === "function",
    workerResult
  };
})().catch(error => {
  window.__bergamotSmokeResult = { error: String(error) };
});
</script>
</body></html>
"""


def main() -> int:
    app = QApplication(sys.argv)
    page = QWebEnginePage()
    completed = False
    timeout = QTimer()
    timeout.setSingleShot(True)

    def finish(code: int, result: object | None = None) -> None:
        nonlocal completed
        if completed:
            return
        completed = True
        timeout.stop()
        if result is not None:
            print(json.dumps(result, ensure_ascii=False))
        app.exit(code)

    def poll_result() -> None:
        page.runJavaScript(
            "window.__bergamotSmokeResult || null",
            lambda result: handle_result(result),
        )

    def handle_result(result: object | None) -> None:
        if result is None:
            QTimer.singleShot(100, poll_result)
            return
        if isinstance(result, dict) and result.get("error"):
            finish(1, result)
            return
        if not isinstance(result, dict) or result.get("workerResult") != 42:
            finish(1, {"error": "Unexpected WebEngine smoke result", "result": result})
            return
        finish(0, result)

    def on_load_finished(ok: bool) -> None:
        if not ok:
            finish(1, {"error": "Qt WebEngine failed to load its inline test page"})
            return
        QTimer.singleShot(100, poll_result)

    timeout.timeout.connect(
        lambda: finish(1, {"error": "Timed out waiting for Qt WebEngine"})
    )
    page.loadFinished.connect(on_load_finished)
    page.setHtml(HTML)
    timeout.start(15000)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
