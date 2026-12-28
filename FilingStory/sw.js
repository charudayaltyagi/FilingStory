/* Cache only bundled application assets; raw uploaded/pasted JSON is never persisted. */
const CACHE='filingstory-v1';
const FILES=['./','./index.html','./styles.css','./app.js','./worker.js','./validation.py','./story.py',
 './assets/filings.json','./assets/favicon.svg','./vendor/pyodide.js','./vendor/pyodide.asm.js','./vendor/pyodide.asm.wasm','./vendor/python_stdlib.zip','./vendor/pyodide-lock.json'];
self.addEventListener('install',event=>event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(FILES)).then(()=>self.skipWaiting())));
self.addEventListener('activate',event=>event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('filingstory-')&&k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',event=>{
 if(event.request.method!=='GET'||new URL(event.request.url).origin!==self.location.origin||!event.request.url.startsWith(self.registration.scope))return;
 const url=new URL(event.request.url);const allowed=FILES.map(x=>new URL(x,self.registration.scope).href);
 if(!allowed.includes(url.href)&&event.request.mode!=='navigate')return;
 event.respondWith(caches.match(event.request).then(hit=>hit||fetch(event.request).catch(()=>event.request.mode==='navigate'?caches.match('./index.html'):Response.error())));
});
