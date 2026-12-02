"use strict";

const classroomDemo = (() => {
  const pending = new Map();
  const base = new URL("./", location.href);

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

  async function request(path, data) {
    if (path === "/api/info") return load("info");
    if (path === "/api/runs") return load("runs");
    if (path === "/api/architecture" || path === "/api/validate") {
      const experiment = path.endsWith("validate") ? data : data?.experiment;
      if (!/^[a-z0-9_]+$/.test(experiment?.lesson ?? "")) throw Error(translateUI("نمونه پیدا نشد."));
      const model = await load("models/" + experiment.lesson);
      if (path.endsWith("validate")) return {experiment:model.experiment, count:model.cases.length};
      const index = data.case ?? 1;
      const field = data.field || model.field;
      const picture = model.scenes[field]?.[index - 1];
      if (!picture) throw Error(translateUI("نمونه پیدا نشد."));
      return {scene:{...picture, internals:model.internals[picture.internals]}, cases:model.cases, case:index};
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

  function freezeInputs() {
    for (const control of document.querySelectorAll("#form-pane select, #form-pane input, #cpu-controls select, #cpu-controls input")) {
      control.disabled = true;
    }
  }

  return {request, resultPath, freezeInputs, samples:{"commit": true, "cpu": true, "cache": true, "ram": true, "l3": true, "minor_pipeline": true, "processes": true, "coherence": true, "energy": true}};
})();
