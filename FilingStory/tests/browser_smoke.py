"""Optional browser integration test. Requires playwright and Chromium.
Run BROWSER_PATH=/path/to/chromium python tests/browser_smoke.py
or install Playwright Chromium and omit BROWSER_PATH.
"""
import os, json, time
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from threading import Thread
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
class Quiet(SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw):super().__init__(*a,directory=str(ROOT),**kw)
    def log_message(self,*a):pass

def visible(page,id):
    page.wait_for_selector(f"#{id}:not([hidden])",timeout=90000)
def paste(page,text):
    page.locator('#openInput').click()
    page.locator('#jsonInput').fill(text)
    page.locator('#analysePaste').click()
def main():
    server=ThreadingHTTPServer(('127.0.0.1',0),Quiet)
    Thread(target=server.serve_forever,daemon=True).start()
    url=f'http://127.0.0.1:{server.server_port}/'
    try:
        with sync_playwright() as p:
            opts=dict(headless=True,args=['--no-sandbox','--disable-dev-shm-usage','--disable-gpu','--no-zygote'])
            if os.environ.get('BROWSER_PATH'):opts['executable_path']=os.environ['BROWSER_PATH']
            browser=p.chromium.launch(**opts)
            context=browser.new_context(viewport={'width':1440,'height':1000},service_workers='allow')
            page=context.new_page();errors=[];external=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.on('request',lambda r:external.append(r.url) if r.url.startswith('https:') else None)
            page.goto(url,wait_until='domcontentloaded');visible(page,'dashboard')
            assert 'Tarangini Packaging Private Limited'==page.locator('#companyName').inner_text()
            assert '₹11.25 Cr' in page.locator('#statGrid').inner_text()
            assert '12,521.77%' in page.locator('#statGrid').inner_text()
            assert '17 findings' in page.locator('#issueCount').inner_text()
            assert page.locator('#yearCard').get_by_role('button',name='Inspect S1239 at filings[17]').count()==1
            print('PASS default dataset, latest values, YoY source links',flush=True)
            page.locator('#yearSelect').select_option('4')
            assert 'FY 2020-21' in page.locator('#yearCard').inner_text()
            assert 'Not reported' in page.locator('#yearCard').inner_text()
            page.locator('[data-unit=crores]').click();page.locator('[data-mode=growth]').click()
            assert 'Year-on-year change' in page.locator('#axisLabel').inner_text()
            page.locator('#financialDetails summary').click()
            assert page.locator('#financialTable table').is_visible()
            page.locator('#timelineFilter').select_option('Director joined')
            assert page.locator('#timelineList .event').count()==1
            assert 'Farah Khan' in page.locator('#timelineList').inner_text()
            page.locator('#timelineList .source-chip').click()
            assert 'S1131' in page.locator('#sourceBody').inner_text()
            page.locator('#sourceDialog button[value=close]').click()
            page.locator('[data-issue=critical]').click()
            assert 'Possible loan chronology contradiction' in page.locator('#issueList').inner_text()
            print('PASS chart controls, missing year, timeline filter, source dialog, issue filter',flush=True)
            page.locator('#resetSample').click();visible(page,'dashboard')
            page.set_viewport_size({'width':375,'height':812});page.wait_for_timeout(250)
            assert page.evaluate('document.documentElement.scrollWidth===innerWidth')
            print('PASS 375px mobile no horizontal overflow',flush=True)
            if os.environ.get('SCREENSHOT_DIR'):
                out=Path(os.environ['SCREENSHOT_DIR']);out.mkdir(exist_ok=True,parents=True)
                page.screenshot(path=str(out/'mobile-preview-final.png'),full_page=True)
                page.set_viewport_size({'width':1440,'height':1000});page.wait_for_timeout(200)
                page.screenshot(path=str(out/'desktop-preview-final.png'),full_page=True)
                page.set_viewport_size({'width':375,'height':812})
            paste(page,'{ invalid');visible(page,'error')
            assert 'line' in page.locator('#errorMessage').inner_text()
            paste(page,'{"company":"No filings"}');visible(page,'error')
            assert 'filings' in page.locator('#errorMessage').inner_text()
            paste(page,'');visible(page,'empty')
            paste(page,json.dumps({'company':'Empty company','filings':[]}));visible(page,'empty')
            page.locator('#emptySample').click();visible(page,'dashboard')
            page.locator('#openInput').click()
            page.locator('#fileInput').set_input_files(str(ROOT/'assets'/'filings.json'))
            visible(page,'dashboard');assert 'filings.json' in page.locator('#dataSource').inner_text()
            print('PASS malformed JSON, missing sections, empty inputs, sample reset and real file upload',flush=True)
            many={'company':'LongCompanyName'*80,'filings':[{'id':'ref'+str(i),'form':'Other filing '+('extra'*110 if i==0 else ''),'filed':'2024-01-01','financial_year':None,'description':'x'*300} for i in range(2500)]}
            t=time.monotonic();paste(page,json.dumps(many));visible(page,'dashboard')
            assert '2,500 raw filings' in page.locator('#recordCount').inner_text()
            assert page.locator('#timelineList .event').count()==10
            assert page.evaluate('document.documentElement.scrollWidth===innerWidth')
            page.locator('#timelinePagination button:last-child').click()
            assert 'Page 2' in page.locator('#timelinePagination').inner_text()
            print(f'PASS 2,500-record input and long strings ({time.monotonic()-t:.2f}s end to end)',flush=True)
            page.locator('#resetSample').click();visible(page,'dashboard')
            # Cache must be fully installed before simulating an offline revisit.
            page.wait_for_function('navigator.serviceWorker.controller !== null',timeout=90000)
            context.set_offline(True)
            page.reload(wait_until='domcontentloaded');visible(page,'dashboard')
            assert '₹11.25 Cr' in page.locator('#statGrid').inner_text()
            print('PASS offline reload with cached Python/WASM assets',flush=True)
            assert not external,external
            assert not errors,errors
            print('PASS no external HTTPS requests or browser errors',flush=True)
            browser.close()
    finally:server.shutdown()

if __name__=='__main__':main()
