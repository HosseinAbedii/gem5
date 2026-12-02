"use strict";

const classroomDemo = (() => {
  const pending = new Map();
  const base = new URL("./", location.href);
  const libraryKey = "gem5-demo-processors-v1";
  let library = Object.create(null);
  try { Object.assign(library, JSON.parse(localStorage.getItem(libraryKey) ?? "{}")); } catch {}
  let worker, sequence = 0;
  const calls = new Map();

  async function load(path) {
    const url = new URL("demo-data/" + labLanguage + "/" + path + ".json", base);
    if (!pending.has(url.href)) {
      pending.set(url.href, fetch(url).then(response => {
        if (!response.ok) throw Error(translateUI("نمونه پیدا نشد."));
        return response.json();
      }).catch(error => {
        pending.delete(url.href);
        throw error;
      }));
    }
    return pending.get(url.href);
  }

  function resultPath(id, name) {
    return new URL("demo-data/" + labLanguage + "/runs/" + id + "/" + name, base).href;
  }

  function unavailable() {
    return Error(translateUI("ویرایشگر دمو بارگذاری نشد. صفحه را دوباره باز کنید."));
  }

  function calculate(action, data, classes = {}) {
    if (!worker) {
      worker = new Worker(new URL("./sandbox-worker.js?v=sandbox-1", base));
      worker.onmessage = ({data: result}) => {
        const call = calls.get(result.id);
        if (!call) return;
        calls.delete(result.id);
        if (result.unavailable) call.reject(unavailable());
        else if (result.error) call.reject(Error(result.error));
        else call.resolve(result.value);
      };
      worker.onerror = () => {
        for (const call of calls.values()) call.reject(unavailable());
        calls.clear();
        worker.terminate();
        worker = undefined;
      };
    }
    const id = ++sequence;
    const message = {id, action, payload:JSON.stringify(data), profiles:JSON.stringify(library),
                     classes:JSON.stringify(classes), locale:labLanguage};
    return new Promise((resolve, reject) => {
      calls.set(id, {resolve, reject});
      worker.postMessage(message);
    });
  }

  async function request(path, data) {
    if (path === "/api/info") return {...await load("info"), processor_library:library};
    if (path === "/api/runs") return load("runs");
    if (path === "/api/processor-classes") return load("processor-classes");
    if (path.startsWith("/api/processor-stats?")) return {stats:[]};
    if (path === "/api/processor-check" || path === "/api/processors") {
      const probe = await load("processor-classes");
      const value = await calculate(path.slice(5), data, probe.classes);
      if (path === "/api/processors") {
        library[value.id] = value.processor;
        try { localStorage.setItem(libraryKey, JSON.stringify(library)); } catch {}
      }
      return value;
    }
    if (path === "/api/validate") return calculate("validate", data);
    if (path === "/api/architecture") {
      const lesson = data?.experiment?.lesson;
      if (!/^[a-z0-9_]+$/.test(lesson ?? "")) throw Error(translateUI("نمونه پیدا نشد."));
      const model = await load("models/" + lesson);
      const index = data.case ?? 1;
      const field = data.field || model.field;
      const picture = model.scenes[field]?.[index - 1];
      // The untouched template displays immediately. Edited configurations use
      // the same catalogue expansion and circuit renderer as the local lab.
      if (picture && (JSON.stringify(data.experiment) === JSON.stringify(model.experiment) ||
                      JSON.stringify(data.experiment) === JSON.stringify(model.template))) {
        return {scene:{...picture, internals:model.internals[picture.internals]}, cases:model.cases, case:index};
      }
      return calculate("architecture", data);
    }
    const match = /^\/api\/runs\/([a-z0-9_]+)(\/architecture)?$/.exec(path);
    if (match) {
      const run = await load("runs/" + match[1] + "/result");
      if (!match[2]) return run;
      const scenes = await load("runs/" + match[1] + "/architecture");
      const picture = scenes[data.field || run.default_field]?.[String(data.case ?? "default")];
      if (!picture) throw Error(translateUI("نمونه پیدا نشد."));
      return picture;
    }
    throw Error(translateUI("اجرای واقعی از طریق ویزارد روی کامپیوتر شما انجام می‌شود."));
  }

  return {request, resultPath};
})();
