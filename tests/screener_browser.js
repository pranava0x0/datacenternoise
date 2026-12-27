// Run from the project root with Node and an installed Chrome. No browser downloads.
'use strict';
const assert = require('node:assert/strict');
const {spawn} = require('node:child_process');
const fs = require('node:fs');
const http = require('node:http');

const files = new Set(['screener.html','iso9613.js','iso9613-worker.js','auralize.js','results-layout.js']);
const server = http.createServer((req, res) => {
  const name = req.url.slice(1).split('?')[0];
  if (!files.has(name)) return res.writeHead(404).end();
  res.setHeader('Content-Type', name.endsWith('.js') ? 'text/javascript' : 'text/html; charset=utf-8');
  res.end(fs.readFileSync('viz/' + name));
});

// Chrome DevTools pipe, isolated from any interactive tabs or clipboard.
const chrome = spawn(process.env.CHROME_BIN || (process.platform === 'darwin'
  ? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' : 'google-chrome'),
  ['--headless', '--no-first-run', '--disable-background-networking', '--disable-sync',
   '--disable-extensions', '--remote-debugging-pipe', 'about:blank'],
  {stdio:['ignore','ignore','ignore','pipe','pipe']});
const pending = new Map(), errors = [];
let sessionId, buffer = '', seq = 0;
function send(method, params = {}) {
  return new Promise((resolve, reject) => {
    const id = ++seq;
    pending.set(id, msg => msg.error ? reject(Error(msg.error.message)) : resolve(msg.result));
    chrome.stdio[3].write(JSON.stringify({id, method, params, sessionId}) + '\0');
  });
}
chrome.stdio[4].setEncoding('utf8').on('data', chunk => {
  buffer += chunk;
  for (let i; (i = buffer.indexOf('\0')) >= 0;) {
    const msg = JSON.parse(buffer.slice(0, i));
    buffer = buffer.slice(i+1);
    if (msg.method === 'Runtime.exceptionThrown') errors.push(msg.params.exceptionDetails.text);
    if (pending.has(msg.id)) {
      pending.get(msg.id)(msg);
      pending.delete(msg.id);
    }
  }
});
async function evaluate(expression) {
  const response = await send('Runtime.evaluate', {expression, returnByValue:true});
  if (response.exceptionDetails) throw Error(response.exceptionDetails.exception.description);
  return response.result.value;
}
async function ready(previous = 0) {
  for (let i = 0; i < 250; i++) {
    await new Promise(resolve => setTimeout(resolve, 40));
    if (await evaluate("document.readyState === 'complete' && window.__ready && __screener.getAppliedSeq() > " + previous)) return;
  }
  throw Error('Screener did not finish updating');
}
async function navigate(url) {
  await send('Page.navigate', {url});
  await ready();
}
async function update(expression) {
  const previous = await evaluate('__screener.getRunSeq()');
  await evaluate(expression);
  await ready(previous);
}
const units = unit => update("document.querySelector('#unitseg [data-u=" + unit + "]').click()");
async function editNumber(id, text) {
  const previous = await evaluate('__screener.getRunSeq()');
  await evaluate("document.querySelectorAll('details').forEach(d=>d.open=true);" +
    "document.getElementById('" + id + "').focus(); document.activeElement.select()");
  if (text) {
    await send('Input.insertText', {text});
  } else {
    for (const type of ['rawKeyDown','keyUp'])
      await send('Input.dispatchKeyEvent', {type, key:'Backspace', code:'Backspace', windowsVirtualKeyCode:8});
  }
  await ready(previous);
}
async function share() {
  return new URL(await evaluate("document.getElementById('btnshare').click(); window.copied"));
}
async function enterWall() {
  const previous = await evaluate('__screener.getRunSeq()');
  await evaluate("document.querySelector('#mittbl [data-mit=wall] button').focus()");
  for (const type of ['keyDown','keyUp'])
    await send('Input.dispatchKeyEvent', {type, key:'Enter', code:'Enter', windowsVirtualKeyCode:13, text:type === 'keyDown' ? '\r' : ''});
  await ready(previous);
}
const boundary = '?u=m&mw=50&day=75&night=70&dbc=&rx=302,-32';
const summary = "(()=>{const {cfg,ord,evalRes}=__screener.getState(),r=evalRes.receivers[0];" +
  "return [cfg.footprint_m2,ord.setback_m,r.equip_dist_m,r.dba,r.dbc,r.fail_setback,evalRes.pass]})()";

async function main() {
  await new Promise(resolve => server.listen(0,'127.0.0.1',resolve));
  const page = 'http://127.0.0.1:' + server.address().port + '/screener.html';
  console.log((await send('Browser.getVersion')).product);
  const {targetId} = await send('Target.createTarget', {url:'about:blank'});
  sessionId = (await send('Target.attachToTarget', {targetId, flatten:true})).sessionId;
  await send('Runtime.enable');
  await send('Page.enable');
  await send('Page.bringToFront');
  await send('Page.addScriptToEvaluateOnNewDocument', {source:
    "Object.defineProperty(navigator,'clipboard',{value:{writeText:async s=>window.copied=s}});" +
    "if(location.search.includes('fallback=1')) window.Worker=undefined;"});
  const focus = "document.activeElement.closest('[data-mit]')?.dataset.mit";
  const area = "[+foot.value,foot.validity.valid,__screener.getState().cfg.footprint_m2," +
    "__screener.getState().site.summary.footprint_m2]";
  for (const [width, fallback] of [[1366,false],[320,true]]) {
    await send('Emulation.setDeviceMetricsOverride', {width,height:860,deviceScaleFactor:1,mobile:width<640});
    const suffix = fallback ? '&fallback=1' : '';
    await navigate(page + boundary + suffix);
    assert.equal(await evaluate('__screener.usingWorker()'), !fallback);
    // Matched to the original page at ee898e4 with this explicit 50 MW metric link.
    const expected = [16650,152,152,58.7,63,false,true];
    assert.deepEqual(await evaluate(summary), expected);
    assert.equal(await evaluate('__screener.getRunSeq()'), 1);
    await units('ft');
    assert.deepEqual(await evaluate(summary), expected);
    await units('m');
    assert.deepEqual(await evaluate(summary), expected);
    const link = await share();
    assert.equal(link.searchParams.get('sb'), '152');
    assert.equal(link.searchParams.get('rx'), '302,-32');
    await navigate(link.href + suffix);
    assert.deepEqual(await evaluate(summary), expected);

    await enterWall();
    assert.equal(await evaluate('__screener.getState().cfg.mitigations.wall'), true);
    assert.equal(await evaluate(focus), 'wall');
    assert.equal(await evaluate('document.documentElement.scrollWidth <= innerWidth'), true);
    if (!fallback) {
      // Leave the table before the worker can respond. Do not pull focus back.
      await update("document.querySelector('#mittbl [data-mit=base] button').click();" +
        "document.querySelector('#wall-side [data-side=E]').focus()");
      assert.equal(await evaluate('document.activeElement.dataset.side'), 'E');
    }

    // Explicitly tighter setbacks still fail. No rounding tolerance in the comparison.
    await navigate(page + boundary + '&sb=152.0001' + suffix);
    assert.deepEqual(await evaluate(summary), [16650,152.0001,152,58.7,63,true,false]);
    const precise = [16650,152.000000001,152,58.7,63,true,false];
    await navigate(page + boundary + '&sb=152.000000001' + suffix);
    assert.equal(await evaluate('ord_sb.value'), '152.000000001');
    assert.deepEqual(await evaluate(summary), precise);
    await units('ft');
    const unedited = await share();
    assert.equal(unedited.searchParams.get('sb'), '152.000000001');
    await navigate(unedited.href + suffix);
    await units('m');
    assert.deepEqual(await evaluate(summary), precise);
    await editNumber('ord_sb', '153');
    await editNumber('ord_sb', '152');
    assert.deepEqual(await evaluate(summary), expected);
    assert.equal((await share()).searchParams.get('sb'), '152');

    // The fallback is the same physical footprint as the original blank imperial input.
    const blank = [180000/10.7639,null,151,58.7,63,false,false];
    await navigate(page + '?mw=50&day=75&night=50&dbc=&sb=&rx=302,-32' + suffix);
    await editNumber('foot', '');
    assert.deepEqual(await evaluate(summary), blank);
    await units('m');
    assert.deepEqual(await evaluate(summary), blank);
    const defaultLink = await share();
    assert.equal(Number(defaultLink.searchParams.get('area')), blank[0]);
    assert.equal(defaultLink.searchParams.get('sb'), '');
    await navigate(defaultLink.href + suffix);
    assert.deepEqual(await evaluate(summary), blank);
    await units('ft');
    assert.equal(await evaluate('foot.value'), '180000');
    assert.deepEqual(await evaluate(summary), blank);

    await navigate(page + '?mw=4' + suffix);
    await update("foot.value='5000';foot.dispatchEvent(new Event('change'))");
    const minimum = 5000 / 10.7639;
    const expectedArea = [5000,true,minimum,500];
    assert.deepEqual(await evaluate(area), expectedArea);
    await units('m');
    assert.deepEqual((await evaluate(area)).slice(1), [true,minimum,500]);
    const shared = await share();
    assert.equal(Number(shared.searchParams.get('area')), minimum);
    await units('ft');
    assert.deepEqual(await evaluate(area), expectedArea);
    await navigate(shared.href + suffix);
    await units('ft');
    assert.deepEqual(await evaluate(area), expectedArea);
    await update("foot.value='5000.125';foot.dispatchEvent(new Event('change'))");
    await units('m');
    await units('ft');
    assert.deepEqual(await evaluate(area), [5000.125,true,5000.125/10.7639,500]);
    console.log(width, fallback ? 'fallback' : 'worker', 'boundary, precision, blank and minimum area, share and focus passed');
  }
  assert.deepEqual(errors, []);
}
const timer = setTimeout(() => { chrome.kill(); throw Error('Chrome timeout'); }, 90000);
chrome.on('exit', () => {
  clearTimeout(timer);
  if (server.listening) {
    server.close();
    throw Error('Chrome closed before the regression finished');
  }
});
main().catch(error => {
  console.error(error, errors);
  process.exitCode = 1;
}).finally(() => {
  server.close();
  sessionId = undefined;
  send('Browser.close');
});
