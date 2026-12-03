"""Download and translate with one real Mozilla Bergamot model.

Run from the project root after fetching the pinned runtime:
    py scripts/bergamot_model_smoke.py

The first run downloads the official zh -> en model. Later runs reuse it.
Translation itself uses only local files and the local Qt WebEngine Worker.
"""

from __future__ import annotations

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import signal
import sys
from threading import Thread
from urllib.parse import unquote, urlsplit

os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu --no-sandbox")

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtWebEngineCore import QWebEnginePage
from PySide6.QtWidgets import QApplication

from snaptranslate.core.translation.bergamot_model_store import (
    BergamotModelCatalog,
    BergamotModelStore,
)


ROOT = Path(__file__).resolve().parents[1]
RUNTIME_DIR = ROOT / "vendor" / "bergamot"
WASM_PATH = RUNTIME_DIR / "bergamot-translator.wasm"
GLUE_PATH = RUNTIME_DIR / "bergamot-translator.js"
WORKER_PATH = RUNTIME_DIR / "translation-worker.js"
SOURCE = "zh"
TARGET = "en"
SAMPLE_TEXT = "你好，欢迎使用 SnapTranslate。这是一段完全离线的中文翻译测试。"


def build_html(file_map: dict[str, str], precision: str) -> str:
    files_json = json.dumps(file_map, ensure_ascii=False)
    precision_json = json.dumps(precision)
    sample_json = json.dumps(SAMPLE_TEXT, ensure_ascii=False)
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><link rel="icon" href="data:,"></head><body>
<script>
(async () => {{
  const worker = new Worker("/vendor/bergamot/translation-worker.js");
  let nextRequestId = 1;
  const waitFor = (expectedType, requestId, timeoutMs = 180000) =>
    new Promise((resolve, reject) => {{
      const timer = setTimeout(() => reject(new Error("等待 " + expectedType + " 超时")), timeoutMs);
      const handler = event => {{
        const message = event.data || {{}};
        if (message.type === "log") return;
        if (message.requestId !== requestId) return;
        if (message.type === "error") {{
          clearTimeout(timer);
          worker.removeEventListener("message", handler);
          reject(new Error(message.message || "Bergamot Worker 发生错误"));
        }} else if (message.type === expectedType) {{
          clearTimeout(timer);
          worker.removeEventListener("message", handler);
          resolve(message);
        }}
      }};
      worker.addEventListener("message", handler);
    }});
  worker.onerror = event => {{
    window.__bergamotModelSmokeResult = {{ error: event.message || "Worker 启动失败" }};
  }};

  try {{
    const wasmResponse = await fetch("/vendor/bergamot/bergamot-translator.wasm");
    if (!wasmResponse.ok) throw new Error("无法读取本地 Bergamot WASM");
    const wasmBinary = await wasmResponse.arrayBuffer();
    const initId = nextRequestId++;
    const initialized = waitFor("initialized", initId);
    worker.postMessage({{ type: "init", requestId: initId, wasmBinary }}, [wasmBinary]);
    await initialized;

    const fileNames = {files_json};
    const modelFiles = {{}};
    const transfer = [];
    for (const [key, filename] of Object.entries(fileNames)) {{
      const response = await fetch("/installed-model/" + encodeURIComponent(filename));
      if (!response.ok) throw new Error("无法读取模型文件：" + filename);
      const buffer = await response.arrayBuffer();
      modelFiles[key] = buffer;
      transfer.push(buffer);
    }}

    const loadId = nextRequestId++;
    const modelLoaded = waitFor("model-loaded", loadId);
    worker.postMessage({{
      type: "load-model",
      requestId: loadId,
      source: "{SOURCE}",
      target: "{TARGET}",
      precision: {precision_json},
      files: modelFiles
    }}, transfer);
    await modelLoaded;

    const translateId = nextRequestId++;
    const translated = waitFor("translated", translateId);
    worker.postMessage({{
      type: "translate",
      requestId: translateId,
      source: "{SOURCE}",
      target: "{TARGET}",
      text: {sample_json}
    }});
    const result = await translated;
    window.__bergamotModelSmokeResult = {{
      initialized: true,
      modelLoaded: true,
      source: "{SOURCE}",
      target: "{TARGET}",
      original: {sample_json},
      translated: result.text
    }};
  }} catch (error) {{
    window.__bergamotModelSmokeResult = {{ error: String(error) }};
  }} finally {{
    worker.terminate();
  }}
}})();
</script>
</body></html>"""


def main() -> int:
    missing = [
        str(path)
        for path in (WASM_PATH, GLUE_PATH, WORKER_PATH)
        if not path.is_file()
    ]
    if missing:
        print(json.dumps(
            {"error": "缺少本地 Bergamot 运行文件", "missing": missing},
            ensure_ascii=False,
        ))
        return 1

    print("正在读取 Mozilla 官方模型目录……", flush=True)
    models = BergamotModelCatalog().refresh()
    model = next(
        (item for item in models if item.direction == (SOURCE, TARGET)),
        None,
    )
    if model is None:
        print(json.dumps(
            {"error": f"Mozilla 模型目录当前没有 {SOURCE} → {TARGET} 正式模型"},
            ensure_ascii=False,
        ))
        return 1

    store = BergamotModelStore()
    if store.is_installed(model):
        model_dir = store.model_path(model)
        print(f"复用已安装模型：{model_dir}", flush=True)
    else:
        print(
            f"正在下载 {model.label}（{model.architecture}）模型文件，"
            "首次运行需要联网，请保持窗口开启……",
            flush=True,
        )

        last_report: dict[str, int] = {}

        def report_progress(filename: str, received: int, total: int) -> None:
            if total <= 0:
                return
            percent = int(received * 100 / total)
            milestone = percent // 10
            if last_report.get(filename) != milestone:
                last_report[filename] = milestone
                print(f"  {filename}: {percent}%", flush=True)

        model_dir = store.download(model, on_progress=report_progress)
        print("模型下载、解压及可用校验完成。", flush=True)

    manifest = json.loads((model_dir / "manifest.json").read_text(encoding="utf-8"))
    file_map = manifest.get("files", {})
    required = {"model", "lex"}
    if not required.issubset(file_map):
        print(json.dumps({"error": "模型清单缺少 model 或 lex 文件", "files": file_map}))
        return 1
    if not ("vocab" in file_map or {"srcvocab", "trgvocab"}.issubset(file_map)):
        print(json.dumps({"error": "模型清单缺少词表文件", "files": file_map}))
        return 1

    model_filename = file_map["model"].lower()
    precision = (
        "int8shiftAlphaAll"
        if ".alphas." in model_filename
        else "int8shiftAll"
    )

    class Handler(SimpleHTTPRequestHandler):
        def translate_path(self, request_path: str) -> str:
            parsed_path = unquote(urlsplit(request_path).path)
            prefix = "/installed-model/"
            if parsed_path.startswith(prefix):
                filename = Path(parsed_path[len(prefix):]).name
                if filename in set(file_map.values()):
                    return str(model_dir / filename)
                return str(model_dir / "__not_found__")
            return super().translate_path(request_path)

        def log_message(self, _format: str, *_args: object) -> None:
            return

    handler = partial(Handler, directory=str(ROOT))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    server_thread = Thread(target=server.serve_forever, daemon=True)
    server_thread.start()

    app = QApplication(sys.argv)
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
            print(json.dumps(result, ensure_ascii=False), flush=True)
        page.stop()
        app.exit(exit_code)

    def poll_result() -> None:
        page.runJavaScript(
            "JSON.stringify(window.__bergamotModelSmokeResult ?? null)",
            handle_result,
        )

    def handle_result(raw_result: object | None) -> None:
        if raw_result is None or raw_result == "" or raw_result == "null":
            QTimer.singleShot(200, poll_result)
            return
        try:
            result = json.loads(raw_result) if isinstance(raw_result, str) else raw_result
        except json.JSONDecodeError as exc:
            finish(1, {"error": "WebEngine 返回了无效 JSON", "detail": str(exc)})
            return
        if isinstance(result, dict) and result.get("modelLoaded") is True:
            finish(0, result)
        else:
            finish(1, result)

    def on_load_finished(ok: bool) -> None:
        if not ok:
            finish(1, {"error": "Qt WebEngine 无法加载本地模型测试页面"})
            return
        QTimer.singleShot(200, poll_result)

    timeout.timeout.connect(
        lambda: finish(1, {"error": "等待真实模型加载或翻译超时"})
    )
    page.loadFinished.connect(on_load_finished)
    base_url = f"http://127.0.0.1:{server.server_port}/"
    page.setHtml(build_html(file_map, precision), QUrl(base_url))
    timeout.start(300000)

    def force_interrupt(_signum: int, _frame: object) -> None:
        # Qt WebEngine can hold the Windows console process during teardown.
        # This is a standalone diagnostic script, so Ctrl+C should terminate it
        # immediately instead of leaving Chromium child processes behind.
        print("\\n收到 Ctrl+C，正在强制结束模型测试进程。", flush=True)
        os._exit(130)

    signal.signal(signal.SIGINT, force_interrupt)

    try:
        app.exec()
    finally:
        page.stop()
        server.shutdown()
        server.server_close()
        server_thread.join(timeout=2)

    # Avoid Qt WebEngine's deferred QObject/profile destruction hanging the
    # short-lived CLI process after the test result has already been printed.
    # All explicit server cleanup above has completed before this hard exit.
    os._exit(exit_code)


if __name__ == "__main__":
    raise SystemExit(main())
