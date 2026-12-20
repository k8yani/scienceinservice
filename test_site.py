import csv
import re
import unittest
from pathlib import Path
from zipfile import ZipFile
from unittest.mock import patch
import build
from tempfile import TemporaryDirectory
from website import maintenance
from research.community import community_analysis as analysis
from research.glp1.metrics import metrics

class Integrity(unittest.TestCase):
    def test_narrative(self):
        analysis.validate()
        data=analysis.narrative()
        self.assertAlmostEqual(data['pool'][6],0.5119645,6)
        self.assertEqual(data['total'],1869)
        for slug in ('ramadan','ramadan-manuscript','ramadan-poster'):
            text=maintenance.unwrap((build.DOCS/(slug+'.html')).read_text(encoding='utf8'))
            places=2 if slug.endswith('poster') else 3
            self.assertIn(format(data['pool'][6],f'.{places}f'),text)
        with patch.dict(analysis.sensitivity,{25:60}):
            self.assertEqual(analysis.narrative()['missed'][25],40)
        rows=[dict(r) for r in build.rows]
        gi=next(r for r in rows if r['id']=='gi')
        gi['per1000']-=1
        self.assertNotEqual(metrics(rows)['share'],build.values['share'])
        with patch.object(build,'rows',rows):
            self.assertNotEqual(build.pdf_signature(), (build.GLP/'pdf-source.txt').read_text().strip())

    def test_pages(self):
        with open(build.ROOT/'website/languages.csv',encoding='utf8') as f:
            words={r['key']:r for r in csv.DictReader(f,delimiter='|')}
        for p in build.DOCS.glob('*.html'):
            if p.name.startswith('google') or p.name == '404.html': continue
            source=p.read_text(encoding='utf8')
            if maintenance.ENABLED:
                self.assertIn(maintenance.MARKER, source, p)
            text=maintenance.unwrap(source)
            self.assertEqual(text.count('<dialog id="welcome"'),1,p)
            self.assertNotIn('LANGUAGE_DATA',text)
            self.assertNotRegex(text,r'\{(pool|first|second|missed|sens|Men|Women|stop|gi)\[')
            for k in re.findall('data-word="([^"]+)"',text):
                self.assertTrue(all(words[k][l] for l in ('ar','bn','ur','en')))
            for link in re.findall('href="([^"]+)"',text):
                name=re.split('[?#]',link)[0]
                if name and ':' not in name:
                    self.assertTrue((build.DOCS/name).is_file(),(p,link))
        for archive in ('source.zip','site.zip'):
            with ZipFile(build.DOCS/archive) as z:
                self.assertFalse(any('portal' in n or '.sqlite' in n for n in z.namelist()))
                self.assertIsNone(z.testzip())

    def test_community_preview_layout(self):
        def page(name):
            source=(build.DOCS/(name+'.html')).read_text(encoding='utf8')
            return source, maintenance.unwrap(source)
        for path in build.DOCS.glob('*.html'):
            if path.stem.startswith('google') or path.stem == '404':
                continue
            source,html=page(path.stem)
            dialog=re.search(r'<dialog id="welcome".*?</dialog>',html,re.S).group()
            footer=re.search(r'<div class="bottom" role="contentinfo">.*?</div></div>',html,re.S).group()
            self.assertIn('id="welcome-large"',dialog)
            self.assertIn('data-large-toggle aria-pressed="false"',dialog)
            self.assertIn('aria-expanded="false" aria-controls="process"',dialog)
            self.assertIn('Leave out personal details. For urgent help, contact emergency services.',dialog)
            self.assertNotIn('Nothing is sent or saved',dialog)
            self.assertIn('© 2026 Science in Service',footer)
            self.assertIn('admin@scienceinservice.com',footer)
            self.assertNotIn('LinkedIn',footer)
            self.assertNotIn('Mohammad Kiyani',footer)
            if maintenance.ENABLED:
                self.assertIn('rel="icon" type="image/png" sizes="192x192"',source.split('</head>')[0])
        _,home=page('index')
        main=re.search(r'<main>.*?</main>',home,re.S).group()
        self.assertNotIn('class="review-note"',main)
        self.assertNotIn('What does the tablet replace?',main)
        self.assertIn('Learn how levothyroxine replaces thyroid hormone',main)
        self.assertIn('class="banner"',main)
        _,community=page('community')
        mast=re.search(r'<div class="mast wrap">.*?</div>',community,re.S).group()
        self.assertIn('role="search"',mast)
        self.assertNotIn('class="banner"',re.search(r'<main>.*?</main>',community,re.S).group())
        _,about=page('about')
        about_main=re.search(r'<main>.*?</main>',about,re.S).group()
        self.assertNotIn('What each project owes its readers',about_main)
        self.assertNotIn('primary source and Python code',about_main)
        self.assertNotIn('—',about_main)
        self.assertIn('community health fair',about_main)
        self.assertIn('LinkedIn',about_main)
        pillars=about_main.split('Three research pillars',1)[1].split('<h2 id="contact"',1)[0]
        self.assertNotIn('href=',pillars)

    def test_maintenance_round_trip(self):
        sample = '<!doctype html><html><head><title>Example</title></head><body><h1>Original</h1><script>console.log("example")</script></body></html>'
        with TemporaryDirectory() as directory:
            root = Path(directory)
            page = root/'index.html'
            page.write_text(sample, encoding='utf8')
            verification = root/'googleexample.html'
            verification.write_text('google-site-verification: googleexample.html', encoding='utf8')
            with patch.object(maintenance, 'ENABLED', True):
                maintenance.render(root)
            gated = page.read_text(encoding='utf8')
            self.assertIn('Site in progress', gated)
            self.assertIn(maintenance.MARKER, gated)
            self.assertNotIn('<h1>Original</h1>', gated)
            self.assertEqual(maintenance.unwrap(gated), sample)
            self.assertIn(maintenance.MARKER, (root/'404.html').read_text(encoding='utf8'))
            self.assertEqual(verification.read_text(encoding='utf8'), 'google-site-verification: googleexample.html')
            maintenance.restore(root)
            self.assertEqual(page.read_text(encoding='utf8'), sample)
            self.assertFalse((root/'404.html').exists())
            with patch.object(maintenance, 'ENABLED', False):
                maintenance.render(root)
            self.assertEqual(page.read_text(encoding='utf8'), sample)
