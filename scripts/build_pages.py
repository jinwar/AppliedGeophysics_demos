"""Build a static Panel/Pyodide site from the same Python sources as the server."""
from importlib.metadata import version
from pathlib import Path
import os
import sys
import subprocess
import tempfile
import urllib.request
import zipfile
import hashlib

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
import panel.io.convert as converter
from panel.io.convert import convert_app

OUT = ROOT / 'docs'
OUT.mkdir(exist_ok=True)
# Package the exact Python wheels with the site. The converter's default
# Bokeh CDN wheel may not exist for the installed Bokeh release.
wheel_dir = Path(tempfile.mkdtemp(prefix='panel-browser-wheels-'))
subprocess.run([sys.executable, '-m', 'pip', 'download', '--no-deps',
                '--only-binary=:all:', '--dest', str(wheel_dir),
                f'bokeh=={converter.BOKEH_VERSION}'], check=True)
bokeh_wheel = wheel_dir / f'bokeh-{converter.BOKEH_VERSION}-py3-none-any.whl'
panel_wheel = wheel_dir / f'panel-{converter.PY_VERSION}-py3-none-any.whl'
with urllib.request.urlopen(converter.PANEL_CDN_WHL, timeout=60) as response:
    panel_wheel.write_bytes(response.read())
for wheel in (bokeh_wheel, panel_wheel):
    with zipfile.ZipFile(wheel) as archive:
        if archive.testzip() is not None:
            raise RuntimeError(f'Corrupt wheel: {wheel.name}')
# Panel's converter automatically packs file: requirements into its ZIP.
converter.BOKEH_CDN_WHL = bokeh_wheel.as_uri()
converter.PANEL_CDN_WHL = panel_wheel.as_uri()
def build_app(stem, folder):
    convert_app(
        f'{stem}.py', dest_path=str(OUT), runtime='pyodide-worker',
        requirements=['numpy', 'scipy'] if folder in ('filtering', 'tdem_sounding', 'fdem_sensitivity') else ['numpy'],
        resources=[str(p.relative_to(ROOT)) for folder in (folder, 'shared')
                   for p in (ROOT / folder).rglob('*')
                   if p.is_file() and (p.suffix in ('.py', '.md') or p.name in ('LICENSE', 'NOTICE'))],
        prerender=True,
    )
    required = [f'{stem}.html', f'{stem}.js', f'{stem}.resources.zip']
    for name in required:
        if not (OUT / name).is_file():
            raise RuntimeError(f'Missing conversion output: {name}')
    # Stop on the original installation error instead of masking it as a later
    # ModuleNotFoundError. Assert the template matches our pinned Panel version.
    worker = OUT / f'{stem}.js'
    js = worker.read_text()
    old = "      type: 'status',\n      msg: `Error while installing packages`\n    });\n  }"
    new = "      type: 'error',\n      msg: `Python package installation failed: ${e}`\n    });\n    return;\n  }"
    if old not in js:
        raise RuntimeError('Panel worker template changed; review error handling')
    js = js.replace(old, new)
    # Install the pinned linkifier first. In a single micropip transaction,
    # Panel's unpinned dependency can otherwise select an incompatible release.
    setup = '      import micropip\n'
    if js.count(setup) != 1:
        raise RuntimeError('Panel worker template changed; review package installation')
    linkifier = f"linkify-it-py=={version('linkify-it-py')}"
    js = js.replace(setup, setup + f"      await micropip.install('{linkifier}')\n")
    if 'emfs:packed_wheels/bokeh-' not in js or 'emfs:packed_wheels/panel-' not in js:
        raise RuntimeError('Browser wheels were not bundled')
    # Content-address runtime assets so browsers cannot mix a new page with a
    # cached old worker or package archive after a deployment.
    archive = OUT / f'{stem}.resources.zip'
    archive_name = f'{stem}.{hashlib.sha256(archive.read_bytes()).hexdigest()[:12]}.resources.zip'
    archive.rename(OUT / archive_name)
    js = js.replace(f'{stem}.resources.zip', archive_name)
    worker_name = f'{stem}.{hashlib.sha256(js.encode()).hexdigest()[:12]}.js'
    (OUT / worker_name).write_text(js)
    worker.unlink()
    html = OUT / f'{stem}.html'
    html.write_text(html.read_text().replace(f'{stem}.js', worker_name))


for stem, folder in [('sampling_browser', 'sampling_aliasing'), ('fourier_browser', 'fourier_audio'), ('filtering_browser', 'filtering'), ('tdem_browser', 'tdem_sounding'), ('fdem_browser', 'fdem_sensitivity'), ('acoustic_browser', 'acoustic_waves')]:
    build_app(stem, folder)
(OUT / '.nojekyll').touch()
(OUT / 'eddy_currents.html').write_bytes((ROOT / 'eddy_currents.html').read_bytes())
(OUT / 'resolution.html').write_bytes((ROOT / 'resolution.html').read_bytes())
(OUT / 'gpr.html').write_bytes((ROOT / 'gpr.html').read_bytes())
(OUT / 'mt_browser.html').write_bytes((ROOT / 'mt_browser.html').read_bytes())
mt_figures = OUT / 'mt_sounding' / 'figures'
mt_figures.mkdir(parents=True, exist_ok=True)
for index in range(1, 7):
    name = f'{index:02d}.svg'
    (mt_figures / name).write_bytes((ROOT / 'mt_sounding' / 'figures' / name).read_bytes())
for name in ('seismic_wave.html', 'seismic_boundary.html', 'first_break_picking.html', 'elastic.js'):
    (OUT / name).write_bytes((ROOT / name).read_bytes())
seismic_figures = OUT / 'seismic' / 'figures'
seismic_figures.mkdir(parents=True, exist_ok=True)
for figure in (ROOT / 'seismic' / 'figures').glob('*.png'):
    (seismic_figures / figure.name).write_bytes(figure.read_bytes())
(OUT / 'index.html').write_text('''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Applied Geophysics II · Interactive laboratories</title>
<style>body{margin:0;font:18px/1.65 system-ui,sans-serif;color:#12344a;background:#f5f8fa}header{background:#12344a;color:white;padding:22px 6vw}main{max-width:900px;margin:60px auto;padding:0 24px}h1{font-size:clamp(30px,5vw,48px);line-height:1.15}article{background:white;border:1px solid #dae4e9;border-radius:16px;padding:32px;margin-top:32px}a{display:inline-block;background:#008c95;color:white;padding:12px 20px;border-radius:8px;text-decoration:none}small{color:#526875}footer{margin-top:40px}</style></head>
<body><header>Colorado School of Mines · Spring 2027</header><main>
<small>APPLIED GEOPHYSICS II</small><h1>Interactive field laboratory</h1>
<p>Change a physical model, inspect synthetic measurements, and test what the observations can resolve.</p>
<article><small>LABORATORY 01</small><h2>Sampling &amp; aliasing</h2>
<p>Explore sampling frequency, record length, and the different waves that can produce identical measurements.</p>
<a href="sampling_browser.html">Open the laboratory →</a>
<p><small>The first visit downloads the Python runtime. Allow a little time for the controls to become ready. Calculations run on your device.</small></p></article>
<article><small>LABORATORY 02</small><h2>Fourier transform · sound laboratory</h2><p>Record a short sound, hear it back, and explore its waveform, frequency spectrum, and spectrogram.</p><a href="fourier_browser.html">Open the sound laboratory →</a><p><small>Microphone recording stays on your device. Example sounds and WAV uploads are also available.</small></p></article>
<article><small>LABORATORY 03</small><h2>Filtering &amp; signal recovery</h2><p>Build a noisy measurement, design a filter, and discover what recovery preserves and what it damages.</p><a href="filtering_browser.html">Open the filtering laboratory →</a></article>
<article><small>TIME-DOMAIN ELECTROMAGNETICS</small><h2>Eddy currents after shutoff</h2><p>Follow current in map and section views as you vary conductivity and layer depth.</p><a href="eddy_currents.html">Open the diffusion lab →</a></article>\n<article><small>LABORATORY 04 · WEEKS 3–4</small><h2>TDEM sounding</h2><p>Explore EM diffusion, loop size, time gates, and non-unique layered-earth fits.</p><a href="tdem_browser.html">Open the TDEM laboratory →</a></article>
<article><small>LABORATORY 05 · WEEK 5</small><h2>FDEM depth sensitivity</h2><p>Compare six EM34-3 readings, explore layer weights and fit a two-layer model.</p><a href="fdem_browser.html">Open the FDEM laboratory →</a></article>
<article><small>WEEK 5 · MAGNETOTELLURICS</small><h2>MT sounding</h2><p>Compare apparent resistivity and phase, move an interface and interpret a mystery model.</p><a href="mt_browser.html">Open the MT laboratory →</a></article>
<article><small>LABORATORY 06 · WEEK 1</small><h2>Wavelength, attenuation &amp; resolution</h2><p>Animate 2-D acoustic waves and compare receiver arrays for a buried circular anomaly.</p><a href="acoustic_browser.html">Open the acoustic laboratory →</a></article>
<article><small>LABORATORY 07 · WEEK 6</small><h2>Ground-penetrating radar</h2><p>Build a layered earth, move buried pipes, and compare a single trace with the synthetic radargram.</p><a href="gpr.html">Open the radar laboratory →</a></article>
<article><small>LABORATORY 08 · WEEK 6</small><h2>Wavelength and vertical resolution</h2><p>Compare GPR and seismic reflections from the top and base of a thin bed at two frequencies.</p><a href="resolution.html">Open the resolution lab →</a></article>
<article><small>SEISMIC FUNDAMENTALS</small><h2>Seismic wavefield and shot gather</h2><p>Track particle motion, compare sensors, and pick arrivals on a synthetic hammer record.</p><a href="seismic_wave.html">Explore the shot gather →</a></article>
<article><small>SEISMIC FUNDAMENTALS</small><h2>Waves at an interface</h2><p>Trace the fastest path, change incidence angle, and compare head waves and reflection polarity.</p><a href="seismic_boundary.html">Explore the interface →</a></article>
<article><small>SEISMIC REFRACTION</small><h2>Automated first-break picking</h2><p>Compare four pickers on one noisy trace and measure their timing errors across 100 trials.</p><a href="first_break_picking.html">Compare first-break picks →</a></article>
<footer><small>Explore → Predict → Explain</small></footer></main></body></html>''')
print(f'Static site built in {OUT}')
