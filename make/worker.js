// Runs build/build.py, the same builder that makes Uh-Oh Mono, inside the browser.
const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/";
const MAX_WORDS = 500;
const bases = {};

async function get(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url}: ${response.status}`);
  return new Uint8Array(await response.arrayBuffer());
}

const start = (async () => {
  const { loadPyodide } = await import(PYODIDE + "pyodide.mjs");
  const [python, builder] = await Promise.all([loadPyodide({ indexURL: PYODIDE }), get("../build/build.py")]);
  await python.loadPackage("fonttools", { messageCallback: () => {} });
  python.FS.mkdirTree("/app/build");
  python.FS.writeFile("/app/build/build.py", builder);
  python.runPython(`
import sys
sys.path.insert(0, "/app/build")
from build import build, hex_color, parse_words
from fontTools.ttLib import TTLibError

def make(words, color, name, limit):
    if len(parse_words(words)) > limit:
        return f"Use up to {limit} words."
    try:
        build("/in.ttf", "/out.ttf", name, words=words, color=hex_color(color))
    except ValueError as error:
        return str(error)
    except TTLibError:
        return "That file could not be read as a font. Use a .ttf file."
`);
  postMessage({ ready: true });
  return python;
})();
start.catch((error) => { console.error(error); postMessage({ fatal: true }); });

let waiting = null, busy = false;
onmessage = ({ data }) => { waiting = data; if (!busy) work(); };

async function work() {
  busy = true;
  try {
    const python = await start;
    while (waiting) {
      const job = waiting; // only the newest request matters
      waiting = null;
      try {
        const source = job.own ? new Uint8Array(job.own) : (bases[job.base] ??= await get("fonts/" + job.base));
        python.FS.writeFile("/in.ttf", source);
        const error = python.globals.get("make")(job.words, job.color, job.name, MAX_WORDS);
        postMessage(error ? { id: job.id, error } : { id: job.id, font: python.FS.readFile("/out.ttf").slice().buffer });
      } catch (error) {
        console.error(error);
        postMessage({ id: job.id, error: "This font could not be changed. Try another .ttf file." });
      }
      await new Promise((resolve) => setTimeout(resolve)); // let newer requests arrive
    }
  } catch { /* already reported */ }
  busy = false;
}
