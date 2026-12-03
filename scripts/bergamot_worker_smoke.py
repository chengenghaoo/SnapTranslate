"""Smoke-test the pinned Bergamot WASM runtime through the real Worker.

Requires the locally fetched vendor/bergamot/bergamot-translator.wasm:
    py scripts/bergamot_worker_smoke.py

This initializes the real Bergamot runtime but does not load a language model
or perform translation. It makes no external network requests.
"""

from __future__ import annotations

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
from threading import Thread

os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu --no-sandbox")

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtWebEngineCore import QWebEnginePage
from PySide6.QtWidgets import QApplication


ROOT = Path(__file__).resolve().parents[1]
RUNTIME_DIR = ROOT / "vendor" / "bergamot"
WASM_PATH = RUNTIME_DIR / "bergamot-translator.wasm"
GLUE_PATH = RUNTIME_DIR / "bergamot-translator.js"
WORKER_PATH = RUNTIME_DIR / "translation-worker.js"

HTML = """<!doctype html>
<html><head><meta charset="utf-8"><link rel="icon" href="data:,"></head><body>
<script>
(async () => {
  const response = await fetch("/vendor/bergamot/bergamot-translator.wasm");
  if (!response.ok) throw new Error("无法读取本地 Bergamot WASM 文件");
  const wasmBinary = await response.arrayBuffer();
  const worker = new Worker("/vendor/bergamot/translation-worker.js");
  const result = await new Promise((resolve, reject) => {
    const timeout = setTimeout(() => {
      worker.terminate();
      reject(new Error("等待 Bergamot Worker 初始化超时"));
    }, 60000);
    worker.onerror = event => {
      clearTimeout(timeout);
      worker.terminate();
      reject(new Error(event.message || "Bergamot Worker 启动失败"));
    };
    worker.onmessage = event => {
      const message = event.data || {};
      if (message.type === "initialized") {
        clearTimeout(timeout);
        worker.terminate();
        resolve({ initialized: true, message: message.type });
      } else if (message.type === "error") {
        clearTimeout(timeout);
        worker.terminate();
        reject(new Error(message.message || "Bergamot 初始化失败"));
      }
    };
    worker.postMessage({ type: "init", requestId: 1, wasmBinary }, [wasmBinary]);
  });
  window.__bergamotWorkerSmokeResult = result;
})().catch(error => {
  window.__bergamotWorkerSmokeResult = { error: String(error) };
});
</script>
</body></html>
"""


def main() -> int:
    missing = [str(path) for path in (WASM_PATH, GLUE_PATH, WORKER_PATH) if not path.is_file()]
    if missing:
        print(json.dumps({"error": "缺少本地 Bergamot 运行文件", "missing": missing}, ensure_ascii=False))
        return 1

    handler = partial(SimpleHTTPRequestHandler, directory=str(ROOT))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    server_thread = Thread(target=server.serve_forever, daemon=True)
    server_thread.start()

    app = QApplication(sys.argv)
    # Use Qt's application-wide default profile. It outlives this temporary
    # page, avoiding a separate profile teardown race in this short-lived test.
    page = QWebEnginePage(app)
    completed = False
    exit_code = 1
    timeout = QTimer()
    timeout.setSingleShot(True)

    def finish(code: int, result: object | None = None) -> None:
        nonlocal completed, exit_code
        if completed:
            return
        completed = True
        exit_code = code
        timeout.stop()
        if result is not None:
            print(json.dumps(result, ensure_ascii=False))
        # Do not wait for QObject.destroyed: Qt WebEngine may defer that signal
        # until its profile shuts down, which can keep this standalone smoke
        # test's event loop alive indefinitely. Stop the page and exit now;
        # QApplication owns the page and will tear it down during shutdown.
        page.stop()
        app.exit(exit_code)

    def poll_result() -> None:
        page.runJavaScript(
            "JSON.stringify(window.__bergamotWorkerSmokeResult ?? null)",
            handle_result,
        )

    def handle_result(raw_result: object | None) -> None:
        if raw_result is None or raw_result == "" or raw_result == "null":
            QTimer.singleShot(150, poll_result)
            return
        try:
            result = json.loads(raw_result) if isinstance(raw_result, str) else raw_result
        except json.JSONDecodeError as exc:
            finish(1, {"error": "WebEngine 返回了无效 JSON", "detail": str(exc)})
            return
        if isinstance(result, dict) and result.get("initialized") is True:
            finish(0, result)
        else:
            finish(1, result)

    def on_load_finished(ok: bool) -> None:
        if not ok:
            finish(1, {"error": "Qt WebEngine 无法加载本地测试页面"})
            return
        QTimer.singleShot(150, poll_result)

    timeout.timeout.connect(lambda: finish(1, {"error": "等待 Qt WebEngine 超时"}))
    page.loadFinished.connect(on_load_finished)
    base_url = f"http://127.0.0.1:{server.server_port}/"
    page.setHtml(HTML, QUrl(base_url))
    timeout.start(75000)

    try:
        return app.exec()
    finally:
        server.shutdown()
        server.server_close()
        server_thread.join(timeout=2)


if __name__ == "__main__":
    raise SystemExit(main())
