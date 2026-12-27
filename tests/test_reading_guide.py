"""Verify the fictional examples and render the viewer without any site data."""
import json
import math
from pathlib import Path
import re
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
RENDER = r"""
const fs = require('node:fs'), assert = require('node:assert/strict');
const js = fs.readFileSync('viz/results-layout.js','utf8');
const start = js.indexOf('function readingExample()');
const end = js.indexOf("document.addEventListener('click'",start);
assert.ok(start > 0 && end > start);
let copied;
const clipboard = {writeText:async text=>{copied=text}};
const nodes = {};
const node = key=>nodes[key] ||= {};
const dialog = {setAttribute(){},querySelector:node,querySelectorAll:()=>[],showModal(){}};
const document = {createElement:()=>dialog,body:{appendChild(){}}};
const api = Function('document','navigator',js.slice(start,end)+'return {readingExample,openReadingGuide}')(
    document,{clipboard});
(async()=>{
  const questions = {};
  for (const key of ['general','model','screen','report']) {
    api.openReadingGuide(key);
    await node('.rg-copy').onclick();
    questions[key] = copied.split('\n');
  }
  clipboard.writeText = async()=>{throw Error('blocked')};
  await node('.rg-copy').onclick();
  assert.match(node('[role="status"]').textContent,/Select the questions/);
  console.log(JSON.stringify({demo:api.readingExample(),html:dialog.innerHTML,questions}));
})().catch(err=>{ console.error(err); process.exitCode=1 });
"""


class ReadingGuide(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = json.loads(subprocess.check_output(['node', '-e', RENDER], cwd=ROOT))

    def test_equal_rounded_averages(self):
        sample = self.result['demo']
        self.assertEqual(sample['flat'], [46]*10)
        self.assertEqual(sample['burst'], [36]*9+[55.6])
        self.assertAlmostEqual(sample['steady'],46)
        # Independent calculation relative to the first 27 minutes.
        ratio = 10**((55.6-36)/10)
        self.assertAlmostEqual(sample['varying'],36+10*math.log10((27+3*ratio)/30))
        self.assertNotEqual(sample['steady'],sample['varying'])
        self.assertEqual(round(sample['varying'],1),46)
        self.assertAlmostEqual(sample['fraction'],ratio/(9+ratio))
        self.assertEqual(round(100*sample['fraction']),91)
        self.assertAlmostEqual(sample['combined'],43+10*math.log10(2))
        self.assertEqual(round(sample['combined'],1),46)
        html = self.result['html']
        self.assertEqual(html.count('stroke-linecap="round"'),20)
        for term in ['91%', '55.6', 'LAFmax', 'Fictional meter', 'No site data', 'cannot verify a model']:
            self.assertIn(term,html)

    def test_separate_protocols(self):
        html = self.result['html']
        hours, rest = html.split('data-topic="tone"')
        tone, bass = rest.split('data-topic="bass"')
        rows = r'<div>(\d+–\d+)<b>(\d+) dB</b>([^<]+)</div>'
        self.assertEqual(re.findall(rows,hours), [
            ('07–18','45','8 hours'),('18–22','40','1 hour'),('22–07','35','30 min')])
        self.assertIn('50 dB',hours)
        for term in ['90-001','nearest inhabited residence','3 dB','40, 44, 42 dB','5 dB']:
            self.assertIn(term,tone)
        self.assertEqual(re.findall(rows,bass), [
            ('07–18','25','Day'),('18–07','20','Evening &amp; night')])
        self.assertIn('10–160 Hz indoors',bass)
        self.assertIn('10 minutes',bass)
        self.assertEqual(set(re.findall(r'href="https://([^/]+)',html)),
                         {'www.epa.nsw.gov.au','www.mass.gov','eng.mst.dk'})

    def test_questions_follow_context_only(self):
        lists = self.result['questions']
        for context, cue in [('model','loads'),('general','prediction'),
                             ('screen','receiver locations'),('report','reported claim')]:
            lines = lists[context]
            self.assertEqual(len(lines),6)
            self.assertIn(cue,lines[0])
            self.assertEqual(lines[1:],lists['general'][1:])
            self.assertNotIn('46', ' '.join(lines))
