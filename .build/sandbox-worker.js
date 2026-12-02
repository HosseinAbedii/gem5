"use strict";

const runtimeURL = new URL("./runtime/pyodide/", self.location.href);
let loading;

async function start() {
  importScripts(new URL("pyodide.js", runtimeURL).href);
  const [python, sources] = await Promise.all([
    loadPyodide({indexURL:runtimeURL.href}),
    fetch(new URL("./sandbox-modules.json", self.location.href)).then(response => {
      if (!response.ok) throw Error("Sandbox resources unavailable");
      return response.json();
    }),
  ]);

  for (const [file, text] of Object.entries(sources)) {
    const target = "/classroom/" + file;
    python.FS.mkdirTree(target.slice(0, target.lastIndexOf("/")));
    python.FS.writeFile(target, text);
  }
  python.runPython("import sys\nsys.path.insert(0, '/classroom/student_lab')\nfrom sandbox import handle");
  return python.globals.get("handle");
}

self.onmessage = async ({data:{id, action, payload, profiles, classes, locale}}) => {
  try {
    loading ??= start();
    const handle = await loading;
    const result = JSON.parse(handle(action, payload, profiles, classes, locale));
    self.postMessage({id, ...result});
  } catch (error) {
    console.error(error);
    self.postMessage({id, unavailable:true});
  }
};
