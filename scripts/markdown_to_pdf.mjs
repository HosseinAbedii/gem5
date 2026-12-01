#!/usr/bin/env node
/*
 * Convert project Markdown into styled HTML and a print-ready PDF.
 *
 * Run this through markdown_to_pdf.ps1 so it uses the bundled Codex Node
 * runtime and its Playwright Core package. Mermaid is rendered from the
 * project-local vendor bundle when present. If it is missing or a diagram
 * fails to render, the original Mermaid source stays visible in the output.
 */

import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";
import path from "node:path";
import fsSync from "node:fs";
import fs from "node:fs/promises";

const scriptDir = path.dirname(fileURLToPath(import.meta.url));
const projectRoot = path.resolve(scriptDir, "..");
const runtimeRequire = createRequire(
    path.join(path.dirname(process.execPath), "__pdf_generator__.cjs"),
);

const { marked } = runtimeRequire("marked");
const { chromium } = runtimeRequire("playwright-core");

function usage() {
    return `Usage: powershell -ExecutionPolicy Bypass -File scripts/markdown_to_pdf.ps1 -InputMarkdown <file.md> [options]

Options:
  -PdfOutput <file.pdf>     PDF destination (default: output/pdf/<stem>.pdf)
  -HtmlOutput <file.html>   HTML destination (default: alongside the PDF)
  -Direction <rtl|ltr>     Text direction (default: rtl)
  -Language <tag>          Document language (default: fa)
  -Browser <path>           Chromium browser path (default: installed Edge)
  -NodePath <path>          Bundled Node executable from the dependency loader

The generated PDF is independent of DOCX and does not use LibreOffice.
`;
}

function parseArgs(argv) {
    const args = {
        input: null,
        pdf: null,
        html: null,
        direction: "rtl",
        language: "fa",
        browser: null,
    };

    for (let i = 0; i < argv.length; i += 1) {
        const name = argv[i];
        if (name === "--help" || name === "-h") {
            console.log(usage());
            process.exit(0);
        }
        const value = argv[i + 1];
        if (!value || value.startsWith("--")) {
            throw new Error(`Missing value for ${name}`);
        }
        if (name === "--input") args.input = value;
        else if (name === "--pdf") args.pdf = value;
        else if (name === "--html") args.html = value;
        else if (name === "--direction") args.direction = value;
        else if (name === "--language") args.language = value;
        else if (name === "--browser") args.browser = value;
        else throw new Error(`Unknown option: ${name}`);
        i += 1;
    }

    if (!args.input) throw new Error("--input is required");
    if (!["rtl", "ltr"].includes(args.direction)) {
        throw new Error("--direction must be rtl or ltr");
    }
    return args;
}

function findBrowser(override) {
    if (override) return override;
    const candidates = [
        path.join(
            process.env["ProgramFiles(x86)"] || "C:\\Program Files (x86)",
            "Microsoft",
            "Edge",
            "Application",
            "msedge.exe",
        ),
        path.join(
            process.env.ProgramFiles || "C:\\Program Files",
            "Microsoft",
            "Edge",
            "Application",
            "msedge.exe",
        ),
        path.join(
            process.env.ProgramFiles || "C:\\Program Files",
            "Google",
            "Chrome",
            "Application",
            "chrome.exe",
        ),
    ];
    return candidates.find((candidate) => fsSync.existsSync(candidate));
}

function markdownTitle(markdown, inputPath) {
    const heading = markdown.match(/^\s*#\s+(.+?)\s*#*\s*$/m);
    if (!heading) return path.basename(inputPath, path.extname(inputPath));
    return heading[1]
        .replace(/`([^`]*)`/g, "$1")
        .replace(/\[([^\]]+)\]\([^)]*\)/g, "$1")
        .replace(/[*_~]/g, "")
        .trim();
}

function escapeHtml(value) {
    return value
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;");
}

function findMermaidBundle() {
    const configured = process.env.GEM5_MERMAID_BUNDLE;
    const candidates = [
        configured,
        path.join(
            projectRoot,
            ".local",
            "pdf-tools",
            "vendor",
            "mermaid",
            "mermaid.min.js",
        ),
    ].filter(Boolean);
    return candidates.find((candidate) => fsSync.existsSync(candidate));
}

function makeMermaidBlock(code, index, renderAvailable) {
    const caption = renderAvailable
        ? "نمودار Mermaid"
        : "سورس Mermaid (کتابخانهٔ رندر در دسترس نیست)";
    return `<figure class="mermaid-figure" data-mermaid-index="${index}">
  <figcaption>${caption}</figcaption>
  <div class="mermaid-output" aria-label="Mermaid diagram"></div>
  <div class="mermaid-source"><pre><code class="language-mermaid" dir="ltr">${code}</code></pre></div>
</figure>`;
}

function replaceMermaidBlocks(markdownHtml, renderAvailable) {
    let index = 0;
    const html = markdownHtml.replace(
        /<pre><code class="language-mermaid">([\s\S]*?)<\/code><\/pre>/gi,
        (_match, code) => {
            const block = makeMermaidBlock(code, index, renderAvailable);
            index += 1;
            return block;
        },
    );
    return { html, count: index };
}

function styleSheet(direction) {
    const alignment = direction === "rtl" ? "right" : "left";
    return `
@page { size: A4 portrait; margin: 18mm 16mm 20mm; }
* { box-sizing: border-box; }
html { direction: ${direction}; background: #fff; }
body {
  margin: 0;
  color: #17212b;
  background: #fff;
  font-family: Tahoma, Arial, sans-serif;
  font-size: 11pt;
  line-height: 1.75;
  direction: ${direction};
  text-align: ${alignment};
  overflow-wrap: anywhere;
}
main { max-width: 100%; }
h1, h2, h3, h4, h5, h6 {
  color: #111;
  line-height: 1.35;
  font-weight: 700;
  break-after: avoid-page;
}
h1 { font-size: 22pt; margin: 0 0 1.2em; }
h2 { font-size: 16pt; margin: 1.5em 0 0.55em; }
h3 { font-size: 13pt; margin: 1.2em 0 0.45em; }
h4, h5, h6 { font-size: 11pt; margin: 1em 0 0.35em; }
p { margin: 0 0 0.8em; orphans: 3; widows: 3; }
ul, ol { margin: 0.25em 0 1em; padding-inline-start: 1.7em; }
li { margin: 0.15em 0; }
a { color: #174f7a; text-decoration: underline; text-underline-offset: 2px; }
blockquote {
  margin: 1em 0;
  padding: 0.35em 1em;
  border-inline-start: 3px solid #8aa6bf;
  color: #354654;
  background: #f5f8fa;
}
hr { border: 0; border-top: 1px solid #cad3dc; margin: 1.5em 0; }
table {
  width: 100%;
  border-collapse: collapse;
  margin: 1em 0 1.35em;
  font-size: 9.5pt;
  direction: ${direction};
  break-inside: auto;
}
thead { display: table-header-group; }
th, td {
  border: 1px solid #cbd3da;
  padding: 0.45em 0.6em;
  vertical-align: middle;
  text-align: ${alignment};
  overflow-wrap: anywhere;
}
table:has(thead th:nth-child(n + 7)) { font-size: 8pt; }
table:has(thead th:nth-child(n + 7)) th,
table:has(thead th:nth-child(n + 7)) td { padding-inline: 0.3em; }
th { color: #111; background: #eaf0f5; font-weight: 700; }
tr { break-inside: avoid; }
pre, code, kbd, samp {
  direction: ltr;
  unicode-bidi: isolate;
  font-family: Consolas, "Cascadia Mono", "Courier New", monospace;
  text-align: left;
}
code {
  font-size: 0.9em;
  line-height: 1.55;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
p > code, li > code, td > code {
  display: inline-block;
  padding: 0.05em 0.28em;
  border: 1px solid #e0e5e9;
  border-radius: 3px;
  background: #f5f7f8;
}
pre {
  margin: 0.8em 0 1.15em;
  padding: 0.8em 0.95em;
  border: 1px solid #d8dfe5;
  border-radius: 4px;
  background: #f6f8fa;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  break-inside: avoid;
}
pre code { font-size: 8.5pt; }
img, svg { max-width: 100%; height: auto; }
figure { margin: 1.2em auto; text-align: center; break-inside: avoid-page; }
figcaption { margin: 0 0 0.5em; color: #45545f; font-size: 9pt; }
.mermaid-figure { width: 100%; }
.mermaid-output { width: 100%; text-align: center; overflow: visible; }
.mermaid-output svg { display: inline-block; max-width: 100%; height: auto; }
.mermaid-source { margin-top: 0.7em; }
.mermaid-figure.is-rendered .mermaid-source { display: none; }
.mermaid-figure.is-fallback .mermaid-output { display: none; }
.mermaid-figure.is-fallback figcaption { color: #674f21; }
p:has(+ table), p:has(+ .mermaid-figure) { break-after: avoid-page; }
.task-list-item { list-style: none; }
input[type="checkbox"] { margin-inline-end: 0.4em; }
@media print {
  body { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  h2, h3 { break-after: avoid-page; }
  pre, figure, blockquote { break-inside: avoid-page; }
  a { color: #174f7a; }
}
`;
}

function rendererScript() {
    return `
(async () => {
  const figures = Array.from(document.querySelectorAll(".mermaid-figure"));
  let rendered = 0;
  let fallback = 0;
  if (!window.mermaid) {
    for (const figure of figures) {
      figure.classList.add("is-fallback");
    }
    window.__gem5MermaidResult = { rendered, fallback: figures.length };
    return;
  }

  window.mermaid.initialize({
    startOnLoad: false,
    securityLevel: "strict",
    theme: "neutral",
    fontFamily: "Tahoma, Arial, sans-serif",
    themeVariables: { fontFamily: "Tahoma, Arial, sans-serif" },
    flowchart: { htmlLabels: true, useMaxWidth: true, wrappingWidth: 200 },
  });

  for (let i = 0; i < figures.length; i += 1) {
    const figure = figures[i];
    const source = figure.querySelector("code")?.textContent || "";
    try {
      if (/^\s*(?:flowchart|graph)\s+(?:TD|TB)\b/im.test(source)) {
        window.mermaid.initialize({
          startOnLoad: false,
          securityLevel: "strict",
          theme: "neutral",
          fontFamily: "Tahoma, Arial, sans-serif",
          themeVariables: { fontFamily: "Tahoma, Arial, sans-serif" },
          flowchart: { htmlLabels: true, useMaxWidth: true, wrappingWidth: 280 },
        });
      }
      const result = await window.mermaid.render("gem5Diagram" + i, source);
      const output = figure.querySelector(".mermaid-output");
      output.innerHTML = result.svg;
      if (result.bindFunctions) result.bindFunctions(output);
      const svg = output.querySelector("svg");
      if (svg) {
        svg.style.maxWidth = "100%";
        svg.style.height = "auto";
        for (const label of svg.querySelectorAll("text, foreignObject div, foreignObject span")) {
          if (/[\\u0600-\\u06FF\\u0750-\\u077F\\u08A0-\\u08FF]/.test(label.textContent || "")) {
            label.setAttribute("direction", "rtl");
            label.setAttribute("unicode-bidi", "embed");
            label.style.direction = "rtl";
            label.style.unicodeBidi = "embed";
            if (label.matches("foreignObject div, foreignObject span")) {
              label.setAttribute("dir", "rtl");
              label.style.textAlign = "center";
            }
          }
        }
      }
      figure.classList.add("is-rendered");
      figure.querySelector(".mermaid-source")?.remove();
      rendered += 1;
    } catch (error) {
      figure.classList.add("is-fallback");
      figure.querySelector("figcaption").textContent =
        "سورس Mermaid (رندر نشد؛ متن اصلی حفظ شده است)";
      figure.querySelector(".mermaid-output")?.replaceChildren();
      fallback += 1;
      console.warn("Mermaid diagram " + (i + 1) + " was preserved as source.", error);
    }
  }
  window.__gem5MermaidResult = { rendered, fallback };
})().catch((error) => {
  window.__gem5MermaidFatal = String(error);
  window.__gem5MermaidResult = { rendered: 0, fallback: 0, error: String(error) };
});
`;
}

function buildHtml(markdown, options) {
    const bundle = options.mermaidBundle;
    const parsed = marked.parse(markdown, { gfm: true, breaks: false });
    const replaced = replaceMermaidBlocks(parsed, Boolean(bundle));
    const title = escapeHtml(markdownTitle(markdown, options.inputPath));
    const baseHref = escapeHtml(
        pathToFileURL(`${path.dirname(options.inputPath)}${path.sep}`).href,
    );
    const language = escapeHtml(options.language);
    const direction = options.direction;
    let scripts = "";

    if (bundle && replaced.count > 0) {
        const safeBundle = bundle.replace(/<\/script/gi, "<\\/script");
        scripts = `<script data-mermaid-runtime>${safeBundle}</script>
<script data-mermaid-renderer>${rendererScript()}</script>`;
    }

    return `<!doctype html>
<html lang="${language}" dir="${direction}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <base href="${baseHref}">
  <title>${title}</title>
  <style>${styleSheet(direction)}</style>
</head>
<body>
  <main>${replaced.html}</main>
  ${scripts}
</body>
</html>
`;
}

async function main() {
    const args = parseArgs(process.argv.slice(2));
    const inputPath = path.resolve(args.input);
    const markdown = (await fs.readFile(inputPath, "utf8")).replace(/^\uFEFF/, "");
    const title = markdownTitle(markdown, inputPath);
    const stem = path.basename(inputPath, path.extname(inputPath));
    const pdfPath = path.resolve(
        args.pdf || path.join(projectRoot, "output", "pdf", `${stem}.pdf`),
    );
    const htmlPath = path.resolve(
        args.html || path.join(path.dirname(pdfPath), `${path.basename(pdfPath, path.extname(pdfPath))}.html`),
    );
    const browserPath = findBrowser(args.browser);
    if (!browserPath) {
        throw new Error(
            "Chromium-based browser not found. Pass --browser with an Edge or Chrome executable path.",
        );
    }
    const mermaidBundlePath = findMermaidBundle();
    const mermaidBundle = mermaidBundlePath
        ? await fs.readFile(mermaidBundlePath, "utf8")
        : null;
    const html = buildHtml(markdown, {
        direction: args.direction,
        language: args.language,
        inputPath,
        mermaidBundle,
    });
    const mermaidCount = (html.match(/class="mermaid-figure"/g) || []).length;

    await fs.mkdir(path.dirname(pdfPath), { recursive: true });
    await fs.mkdir(path.dirname(htmlPath), { recursive: true });

    const browser = await chromium.launch({
        headless: true,
        executablePath: browserPath,
        args: ["--allow-file-access-from-files"],
    });
    try {
        const page = await browser.newPage({
            viewport: { width: 1280, height: 900 },
            deviceScaleFactor: 1,
        });
        await page.setContent(html, { waitUntil: "load" });
        if (mermaidBundle && mermaidCount > 0) {
            await page.waitForFunction(
                () => window.__gem5MermaidResult || window.__gem5MermaidFatal,
                null,
                { timeout: 120000 },
            );
        }
        await page.evaluate(async () => {
            await document.fonts.ready;
            await Promise.all(
                Array.from(document.images, (image) =>
                    image.decode().catch(() => undefined),
                ),
            );
        });

        const mermaidResult = await page.evaluate(() => {
            const result = window.__gem5MermaidResult || {
                rendered: 0,
                fallback: document.querySelectorAll(".mermaid-figure").length,
            };
            document
                .querySelectorAll("script[data-mermaid-runtime], script[data-mermaid-renderer]")
                .forEach((script) => script.remove());
            return result;
        });
        const finalHtml = await page.content();
        await fs.writeFile(htmlPath, finalHtml, "utf8");
        await page.pdf({
            path: pdfPath,
            format: "A4",
            printBackground: true,
            preferCSSPageSize: true,
            displayHeaderFooter: false,
        });

        console.log(`Title: ${title}`);
        console.log(`HTML: ${htmlPath}`);
        console.log(`PDF: ${pdfPath}`);
        console.log(
            `Mermaid: ${mermaidResult.rendered || 0} rendered, ${mermaidResult.fallback || 0} preserved as source` +
                (mermaidBundlePath ? ` (bundle: ${mermaidBundlePath})` : " (bundle unavailable)"),
        );
    } finally {
        await browser.close();
    }
}

main().catch((error) => {
    console.error(error?.stack || error);
    process.exitCode = 1;
});
