importScripts("./bergamot-translator.js");

/* SnapTranslate Bergamot Web Worker.
 * Based on Mozilla Firefox Translations' public worker integration.
 * Keep this file beside bergamot-translator.js so importScripts resolves locally.
 */
"use strict";

let engine = null;
let service = null;
const models = new Map();
const pending = new Map();

function send(type, payload = {}) {
  self.postMessage({ type, ...payload });
}

function fail(requestId, error) {
  send("error", {
    requestId,
    message: error && error.message ? error.message : String(error),
  });
}

function alignedMemory(Module, buffer, alignment) {
  if (!(buffer instanceof ArrayBuffer) || buffer.byteLength === 0) {
    throw new Error("模型文件为空或不是有效的 ArrayBuffer。");
  }
  const bytes = new Int8Array(buffer);
  const memory = new Module.AlignedMemory(bytes.byteLength, alignment);
  memory.getByteArrayView().set(bytes);
  return memory;
}

function buildModel(source, target, direction, files, precision) {
  if (!engine) throw new Error("Bergamot WASM 尚未初始化。");
  const required = ["model", "lex"];
  for (const key of required) {
    if (!(files[key] instanceof ArrayBuffer)) {
      throw new Error("模型缺少必要文件：" + key);
    }
  }

  const memories = {
    model: alignedMemory(engine, files.model, 256),
    lex: alignedMemory(engine, files.lex, 64),
  };
  const vocabularies = new engine.AlignedMemoryList();

  if (files.vocab instanceof ArrayBuffer) {
    memories.vocab = alignedMemory(engine, files.vocab, 64);
    vocabularies.push_back(memories.vocab);
  } else if (
    files.srcvocab instanceof ArrayBuffer &&
    files.trgvocab instanceof ArrayBuffer
  ) {
    memories.srcvocab = alignedMemory(engine, files.srcvocab, 64);
    memories.trgvocab = alignedMemory(engine, files.trgvocab, 64);
    vocabularies.push_back(memories.srcvocab);
    vocabularies.push_back(memories.trgvocab);
  } else {
    throw new Error("模型缺少 vocab 或 srcvocab/trgvocab 文件。");
  }

  const config = [
    "beam-size: 1",
    "normalize: 1.0",
    "word-penalty: 0",
    "max-length-break: 128",
    "mini-batch-words: 1024",
    "workspace: 128",
    "max-length-factor: 2.0",
    "skip-cost: true",
    "cpu-threads: 0",
    "quiet: true",
    "quiet-translation: true",
    "gemm-precision: " + precision,
    "alignment: soft",
  ].join("\n");

  // The pinned Mozilla v0.6.0 runtime requires the language pair as
  // the first two constructor arguments (7 arguments total).
  const model = new engine.TranslationModel(
    source,
    target,
    config,
    memories.model,
    memories.lex,
    vocabularies,
    null
  );

  const previous = models.get(direction);
  if (previous && previous.model && typeof previous.model.delete === "function") {
    previous.model.delete();
  }
  models.set(direction, { model, memories, vocabularies });
  return direction;
}

function translate(direction, text) {
  const loaded = models.get(direction);
  if (!loaded) throw new Error("尚未加载 " + direction + " 方向的模型。");
  const input = new engine.VectorString();
  const options = new engine.VectorResponseOptions();
  let responses;
  try {
    input.push_back(text);
    options.push_back({ qualityScores: false, alignment: true, html: false });
    responses = service.translate(loaded.model, input, options);
    if (!responses || responses.size() < 1) {
      throw new Error("Bergamot 没有返回翻译结果。");
    }
    return responses.get(0).getTranslatedText();
  } finally {
    if (responses && typeof responses.delete === "function") responses.delete();
    if (typeof options.delete === "function") options.delete();
    if (typeof input.delete === "function") input.delete();
  }
}

function initialize(wasmBinary) {
  return new Promise((resolve, reject) => {
    if (typeof loadBergamot !== "function") {
      reject(new Error("找不到 Bergamot glue 函数 loadBergamot。"));
      return;
    }
    let settled = false;
    const moduleOptions = {
      wasmBinary,
      noExitRuntime: true,
      print: (message) => send("log", { message: String(message) }),
      printErr: (message) => send("log", { message: String(message) }),
      onAbort: (reason) => {
        if (!settled) {
          settled = true;
          reject(new Error("Bergamot WASM 初始化失败：" + String(reason || "unknown")));
        }
      },
      onRuntimeInitialized: () => {
        if (settled) return;
        settled = true;
        try {
          engine = moduleOptions;
          service = new engine.BlockingService({ cacheSize: 0 });
          resolve();
        } catch (error) {
          reject(error);
        }
      },
    };
    try {
      loadBergamot(moduleOptions);
    } catch (error) {
      if (!settled) {
        settled = true;
        reject(error);
      }
    }
  });
}

self.onmessage = async (event) => {
  const message = event.data || {};
  const requestId = message.requestId;
  try {
    switch (message.type) {
      case "init":
        if (!engine) {
          await initialize(message.wasmBinary);
        }
        send("initialized", { requestId });
        break;
      case "load-model": {
        if (!engine) throw new Error("请先初始化 Bergamot WASM。");
        const direction = String(message.source) + String(message.target);
        buildModel(
          String(message.source),
          String(message.target),
          direction,
          message.files || {},
          message.precision || "int8shiftAll"
        );
        send("model-loaded", { requestId, direction });
        break;
      }
      case "translate": {
        if (!engine) throw new Error("请先初始化 Bergamot WASM。");
        const source = String(message.source || "");
        const target = String(message.target || "");
        if (!source || !target || source === target) {
          throw new Error("翻译语言方向无效。");
        }
        const result = translate(source + target, String(message.text || ""));
        send("translated", { requestId, text: result });
        break;
      }
      default:
        throw new Error("不支持的 Worker 消息类型：" + String(message.type));
    }
  } catch (error) {
    fail(requestId, error);
  }
};
