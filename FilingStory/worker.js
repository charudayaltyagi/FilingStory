/* All raw data and Python computation remain in this browser worker. */
let engine;
async function boot() {
  importScripts('./vendor/pyodide.js');
  const indexURL = new URL('./vendor/', self.location.href).href;
  const py = await loadPyodide({indexURL});
  for (const file of ['validation.py','story.py']) {
    const response = await fetch(new URL(file, self.location.href));
    if (!response.ok) throw Error('Local Python module missing');
    py.FS.writeFile('/home/pyodide/'+file, await response.text());
  }
  await py.runPythonAsync("import sys\nsys.path.insert(0, '/home/pyodide')\nfrom story import analyze_json");
  return py;
}
self.onmessage = async ({data}) => {
  const {id,text,today} = data;
  try {
    engine ||= boot();
    const py = await engine;
    py.globals.set('input_text', text);
    py.globals.set('analysis_today', today);
    let result;
    try { result = py.runPython('analyze_json(input_text, analysis_today)'); }
    finally { py.globals.delete('input_text'); py.globals.delete('analysis_today'); }
    self.postMessage({id,result:JSON.parse(result)});
  } catch (_) {
    self.postMessage({id,result:{state:'error',message:'The local Python engine could not process this file. Reload the page, check that all app files are present, or try a smaller JSON extract.'}});
  }
};
