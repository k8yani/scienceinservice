"""Temporary browser-only preview gate for the static GitHub Pages site.

The password verifier deters casual visitors. Public GitHub history and
direct downloads remain accessible; this is not server-side authentication.
"""
import json
from pathlib import Path

ENABLED = True
MARKER = '<!-- sis-maintenance -->'
START = '<script type="application/json" id="sis-preview-source">'
END = '</script>'
TEMPLATE = Path(__file__).with_name('maintenance.html')
NOT_FOUND = '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Page not found | Science in Service</title></head><body><main><h1>Page not found</h1><p><a href="https://scienceinservice.com/">Return to Science in Service</a></p></main></body></html>'

def unwrap(source):
    """Recover the original HTML exactly for rebuilds and integrity checks."""
    if MARKER not in source:
        return source
    payload = source.split(START, 1)[1].split(END, 1)[0]
    return json.loads(payload)

def wrap(source, name):
    # Keep original scripts inert and safely escape script-closing sequences.
    payload = json.dumps(unwrap(source), ensure_ascii=False).replace('<', '\\u003c')
    robots = 'index, follow' if name == 'index.html' else 'noindex, follow'
    return TEMPLATE.read_text(encoding='utf-8').replace('@@ROBOTS@@', robots).replace('@@PAYLOAD@@', payload)

def restore(root):
    """Remove previously generated wrappers before any page generators run."""
    for file in Path(root).glob('*.html'):
        source = file.read_text(encoding='utf-8')
        if MARKER not in source:
            continue
        if file.name == '404.html' and unwrap(source) == NOT_FOUND:
            file.unlink()
        else:
            file.write_text(unwrap(source), encoding='utf-8')

def render(root):
    """Apply the gate as the final HTML step when maintenance mode is enabled."""
    if not ENABLED:
        return
    root = Path(root)
    if not (root/'404.html').exists():
        (root/'404.html').write_text(NOT_FOUND, encoding='utf-8')
    for file in sorted(root.glob('*.html')):
        source = file.read_text(encoding='utf-8')
        if file.name.startswith('google') and source.startswith('google-site-verification:'):
            continue
        file.write_text(wrap(source, file.name), encoding='utf-8')
    # The home page remains discoverable; preview-only pages are not indexed.
    (root/'sitemap.xml').write_text('<?xml version="1.0" encoding="utf-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        '<url><loc>https://scienceinservice.com/</loc></url></urlset>\n', encoding='utf-8')
