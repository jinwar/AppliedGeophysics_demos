"""End-to-end static-site checks using Chromium's synthetic microphone."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
server=ThreadingHTTPServer(('127.0.0.1',8012),partial(SimpleHTTPRequestHandler,directory=str(ROOT/'docs')))
Thread(target=server.serve_forever,daemon=True).start()
try:
    with sync_playwright() as p:
        browser=p.chromium.launch(args=['--use-fake-ui-for-media-stream','--use-fake-device-for-media-stream'])
        seismic = browser.new_page()
        errors = []
        seismic.on("pageerror", lambda error: (errors.append(str(error)), print(error, flush=True)))
        seismic.goto('http://127.0.0.1:8012/seismic_wave.html')
        seismic.wait_for_function("document.querySelector('#stats').innerText.includes('0 picks')", timeout=90000)
        seismic.locator('#names').check()
        assert '57.7 ms' in seismic.locator('#stats').inner_text()
        seismic.locator('#pick').select_option('1')
        seismic.locator('#plot').click(position={'x': 120, 'y': 315})
        with seismic.expect_download() as shot_file:
            seismic.get_by_text('Traces CSV', exact=True).click()
        rows = Path(shot_file.value.path()).read_text().splitlines()
        assert len(rows) == 502 and len(rows[0].split(',')) == 49
        # Source onset is 0 ms. The 36 m channel should first move near the 57.7 ms head wave.
        assert all(float(x) == 0 for x in rows[1].split(','))
        trace36 = [abs(float(row.split(',')[18])) for row in rows[1:]]
        first_visible = next(i for i, v in enumerate(trace36) if v > 0.001 * max(trace36))
        assert 57 <= first_visible <= 61
        assert 145 <= max(range(501), key=trace36.__getitem__) <= 160
        # A time zoom changes the view, never the physical time of a pick or CSV samples.
        seismic.locator('#full').check()
        seismic.locator('#waveGain').press('End')
        assert seismic.locator('#vwaveGain').text_content() == '200×'
        assert seismic.locator('#vgain').text_content() == '15×'
        seismic.locator('#styleG').select_option('1')
        assert seismic.locator('#wiggleGain').is_visible()
        assert not seismic.locator('#gain').is_visible()
        seismic.locator('#wiggleGain').press('Home')
        assert seismic.locator('#vwiggleGain').text_content() == '0.25×'
        seismic.locator('#traceGain').press('End')
        assert seismic.locator('#vtraceGain').text_content() == '200×'
        seismic.locator('#windowT').select_option('2')
        seismic.locator('#zoomIn').click()
        assert seismic.locator('#spanLabel').text_content() == '25–75 ms'
        seismic.locator('#panTime').press('ArrowRight')
        assert seismic.locator('#spanLabel').text_content() == '26–76 ms'
        plot = seismic.locator('#plot')
        plot.scroll_into_view_if_needed()
        rect = plot.bounding_box()
        plot.click(position={'x':rect['width']*304.8/900,'y':rect['height']*454/652})
        with seismic.expect_download() as pick_file:
            seismic.locator('#extra').get_by_text('Picks CSV', exact=True).click()
        assert Path(pick_file.value.path()).read_text().splitlines()[-1].startswith('36,51,first break')
        with seismic.expect_download() as zoom_csv:
            seismic.locator('#extra').get_by_text('Traces CSV', exact=True).click()
        assert Path(zoom_csv.value.path()).read_text().splitlines() == rows
        seismic.locator('#fitTime').click()
        assert seismic.locator('#spanLabel').text_content() == '0–500 ms'
        seismic.locator('#styleG').select_option('0')
        assert seismic.locator('#vgain').text_content() == '15×'
        print('Independent gains and zoomed picks passed',flush=True)
        for name in ['Particle motion','Pulse & spectrum','Receiver','Sampling']:
            seismic.get_by_role('button', name=name, exact=True).click()
            seismic.wait_for_function("n => document.querySelector('h2').innerText === n", arg=name)
        seismic.locator('#dense').check()
        seismic.goto('http://127.0.0.1:8012/seismic_boundary.html')
        seismic.locator('#best').check()
        assert '66.97 ms' in seismic.locator('#stats').inner_text()
        seismic.get_by_text('Snell’s law', exact=True).first.click()
        # The two SV speeds can be varied independently of the incident P wave.
        assert seismic.locator('#vratio1').text_content() == '2.40'
        assert seismic.locator('#vratio2').text_content() == '2.00'
        seismic.locator('#ratio1').press('ArrowRight')
        seismic.locator('#ratio2').press('ArrowLeft')
        assert seismic.locator('#vratio1').text_content() == '2.45'
        assert seismic.locator('#vratio2').text_content() == '1.95'
        seismic.locator('#sv').uncheck()
        assert all(seismic.locator(k).is_disabled() for k in ('#ratio1', '#ratio2'))
        seismic.locator('#reset').click()
        assert seismic.locator('#ratio1').is_enabled()
        assert seismic.locator('#vratio1').text_content() == '2.40'
        assert seismic.locator('#vratio2').text_content() == '2.00'
        seismic.get_by_text('At θc', exact=True).click()
        assert '19.47°' in seismic.locator('#stats').inner_text()
        seismic.get_by_role('button', name='Head wave', exact=True).click()
        seismic.locator('#fan').uncheck()
        assert '33.9 m' in seismic.locator('#stats').inner_text()
        seismic.get_by_role('button', name='Polarity', exact=True).click()
        seismic.get_by_text('Match impedances', exact=True).click()
        assert 'No reflection' in seismic.locator('#stats').inner_text()
        assert not errors, errors
        seismic.close()
        print('Seismic wavefield and interface tests passed', flush=True)
        # The MT laboratory runs entirely in the browser, without a Python worker.
        mt = browser.new_page()
        mt.goto('http://127.0.0.1:8012/mt_browser.html')
        assert mt.locator('#graph path').count() == 2
        mt.locator('#preset').select_option(label='Uniform Earth')
        assert mt.locator('#R').inner_text() == '100 Ω·m'
        assert mt.locator('#P').inner_text() == '45.0°'
        mt.locator('#preset').select_option(label='Conductive basement')
        mt.locator('#pin').click()
        mt.locator('#preset').select_option(label='Resistive basement')
        assert mt.locator('#graph path').count() == 4
        mt.locator('#short').check()
        mt.locator('#inspect').press('End')
        assert mt.locator('#T').inner_text() == '0.1 s'
        mt.locator('#short').uncheck()
        mt.locator('#inspect').press('End')
        assert mt.locator('#R').inner_text() == '893 Ω·m'
        mt.locator('#reset').click()
        mt.locator('#depth').press('ArrowRight')
        assert mt.locator('#depthVal').inner_text() == '10.5 km'
        mt.locator('#reset').click()
        with mt.expect_download() as export:
            mt.locator('#csv').click()
        rows = Path(export.value.path()).read_text().splitlines()
        assert len(rows) == 282
        # 100 s prediction for a 10 km, 100 ohm-m layer over 10 ohm-m.
        T, _, rho, phase, _, _ = map(float, rows[201].split(','))
        assert T == 100 and abs(rho-27.0722) < .001 and abs(phase-62.1059) < .001
        mt.locator('#challenge').click()
        assert mt.locator('#model').is_hidden() and mt.locator('#short').is_checked()
        mt.get_by_role('button', name='More conductive').click()
        assert 'full period range' in mt.locator('#feedback').inner_text()
        mt.locator('#reveal').click()
        assert mt.locator('#model').is_visible() and not mt.locator('#short').is_checked()
        mt.set_viewport_size({'width':390,'height':844})
        mt.get_by_text('Field example and diagrams', exact=True).click()
        assert mt.locator('.gallery img').count() == 6
        for diagram in mt.locator('.gallery img').all():
            diagram.scroll_into_view_if_needed()
            diagram.evaluate('img => img.decode()')
        assert mt.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
        mt.close()
        print('MT presets, reference, period range, depth, CSV, mystery and mobile figures passed', flush=True)
        page=browser.new_page()
        page.on('pageerror',lambda e:print('Browser error:',e,flush=True))
        page.goto('http://127.0.0.1:8012/fourier_browser.html',wait_until='domcontentloaded')
        # A changed analysis confirms Python initialized; the prerender is inert.
        page.locator('#loader').wait_for(state='hidden',timeout=120000)
        page.get_by_role('combobox',name='Example sound',exact=True).select_option(label='Two sequential tones')
        page.wait_for_function('!pyodideWorker.busy && pyodideWorker.queue.length === 0')
        page.get_by_role('button',name='Load example',exact=True).click()
        page.get_by_text('Source: Two sequential tones',exact=False).wait_for(timeout=30000)
        print('Example callback passed',flush=True)
        page.get_by_role('button',name='Record audio',exact=True).click()
        page.get_by_text('Recording…',exact=False).wait_for(timeout=20000)
        page.wait_for_timeout(1500)  # Capture a nonempty synthetic sound.
        page.get_by_role('button',name='Stop',exact=True).click()
        page.get_by_text('Source: Microphone recording',exact=False).wait_for(timeout=30000)
        print('Synthetic microphone recording and analysis passed',flush=True)
        page.get_by_role('combobox',name='STFT window length (ms)',exact=True).select_option(label='128')
        page.get_by_text('128.0 ms ·',exact=False).wait_for(timeout=15000)
        # Verify WAV upload and a subsequent download through the actual UI.
        from fourier_audio.model import example,write_wav
        y,fs=example('Pure tone')
        page.locator('input[type=file]').set_input_files({'name':'tone.wav','mimeType':'audio/wav','buffer':write_wav(y,fs)})
        page.get_by_text('Source: Uploaded WAV',exact=False).wait_for(timeout=30000)
        # Keep the analysis scroll container fixed while changing sidebar controls.
        page.evaluate("""() => {
            window.analysisScroller = document.querySelector('#main');
            window.analysisScroller.scrollTop = 300;
        }""")
        before=page.evaluate('window.analysisScroller.scrollTop')
        assert before>100, 'Analysis must be scrolled for the regression check'
        for label in ['512','1024','2048']:
            page.get_by_role('combobox',name='STFT window length (ms)',exact=True).select_option(label=label)
            page.get_by_text(label+'.0 ms ·',exact=False).wait_for(timeout=15000)
            page.wait_for_timeout(300)
            assert abs(page.evaluate('window.analysisScroller.scrollTop')-before)<2
        for label in ['500 Hz','1 kHz']:
            page.get_by_role('combobox',name='Frequency axis upper limit',exact=True).select_option(label=label)
            page.wait_for_timeout(1000)
            assert abs(page.evaluate('window.analysisScroller.scrollTop')-before)<2
        print('Long windows, frequency limits and scroll preservation passed',flush=True)
        # Zoom the actual Bokeh range and verify that Python sends every sample.
        page.evaluate("""() => {
            const range=Bokeh.documents.filter(d => d.get_model_by_name('waveform_time_range')).at(-1).get_model_by_name('waveform_time_range');
            range.start=1; range.end=1.01;
        }""")
        page.wait_for_function("""() => {
            const data=Bokeh.documents.filter(d => d.get_model_by_name('waveform_samples')).at(-1).get_model_by_name('waveform_samples').data;
            const t=data.time;
            return t.length>150 && t.length<170 && t[0]>=0.999
                && Math.abs((t[1]-t[0])-1/16000)<1e-9;
        }""",timeout=20000)
        print('Zoom restores individual waveform samples',flush=True)
        with page.expect_download() as event:
            page.get_by_role('button',name='Download this sound (WAV)',exact=True).click()
        assert event.value.suggested_filename=='fourier_audio.wav'
        print('WAV upload and download passed',flush=True)
        page.get_by_role('combobox',name='Example sound',exact=True).select_option(label='Do–Re–Mi: piano and violin')
        page.wait_for_function('!pyodideWorker.busy && pyodideWorker.queue.length === 0')
        page.get_by_role('button',name='Load example',exact=True).click()
        page.get_by_text('Source: Do–Re–Mi: piano and violin',exact=False).wait_for(timeout=30000)
        page.get_by_text('6.00 s ·',exact=False).wait_for(timeout=15000)
        print('Piano and violin sequence loaded and analyzed',flush=True)
        page.goto('http://127.0.0.1:8012/filtering_browser.html',wait_until='domcontentloaded')
        page.locator('#loader').wait_for(state='hidden',timeout=120000)
        page.wait_for_function('''() => {
            const doc = Bokeh.documents.find(d => d.get_model_by_name('filtering_spectrum'));
            return doc && doc.get_model_by_name('filtering_spectrum').y_scale.type === 'LogScale'
                && doc.get_model_by_name('filtering_snr').text.includes('Before filter:')
                && !doc.get_model_by_name('filtering_snr').text.includes('After filter:');
        }''')
        page.get_by_text('Filter off ·',exact=False).wait_for(timeout=30000)
        page.get_by_text('Choose a filter and enable Apply filter. Toggle Reveal true signal to compare with the target.',exact=True).wait_for(timeout=30000)
        page.get_by_role('combobox',name='Experiment',exact=True).select_option(label='Narrowband interference')
        # The select's DOM value changes before the Python worker processes it.
        # Wait for that round trip before clicking a button that reads the value.
        page.wait_for_function('!pyodideWorker.busy && pyodideWorker.queue.length === 0')
        page.get_by_role('button',name='Load experiment',exact=True).click()
        page.get_by_text('Notch / band-stop · Butterworth',exact=False).wait_for(timeout=30000)
        page.get_by_text('Filter off ·',exact=False).wait_for(timeout=30000)
        page.get_by_role('button',name='Apply filter',exact=True).click()
        page.wait_for_function("Bokeh.documents.filter(d => d.get_model_by_name('filtering_snr')).at(-1).get_model_by_name('filtering_snr').text.includes('After filter:')")
        page.get_by_role('button',name='Reveal true signal',exact=True).click()
        page.get_by_text('Recovery RMSE:',exact=False).wait_for(timeout=30000)
        page.get_by_text('Noise & interference',exact=True).click()
        page.get_by_role('button',name='New noise realization',exact=True).click()
        page.get_by_role('button',name='Reveal true signal',exact=True).click()
        page.wait_for_function('!pyodideWorker.busy && pyodideWorker.queue.length === 0')
        with page.expect_download() as event:
            page.get_by_role('button',name='Download data (CSV)',exact=True).click()
        assert event.value.suggested_filename=='filtering_data.csv'
        data=Path(event.value.path()).read_text()
        assert 'clean' not in data.splitlines()[0], 'CSV must omit the hidden target'
        page.get_by_role('combobox',name='Filter design',exact=True).select_option(label='Ideal sharp cutoff')
        page.get_by_text('Noncausal zero-phase',exact=False).wait_for(timeout=30000)
        page.get_by_role('button',name='Apply filter',exact=True).click()
        page.get_by_text('Filter off ·',exact=False).wait_for(timeout=30000)
        page.wait_for_function('''() => {
            const doc = Bokeh.documents.filter(d => d.get_model_by_name('filtering_traces')).at(-1);
            const data = doc.get_model_by_name('filtering_traces').data;
            const plot = doc.get_model_by_name('filtering_spectrum');
            return Array.from(data.clean).every(Number.isNaN)
                && Array.from(data.recovered).every(Number.isNaN)
                && plot.y_range.start > 0
                && !doc.get_model_by_name('filtering_snr').text.includes('After filter:');
        }''')
        print('Filtering presets, independent filter/truth toggles, CSV and ideal response passed',flush=True)
        page.goto('http://127.0.0.1:8012/sampling_browser.html',wait_until='domcontentloaded')
        page.locator('#loader').wait_for(state='hidden',timeout=120000)
        assert page.get_by_role('tab').count() == 0
        page.get_by_text('Sampling frequency (Hz): 100',exact=True).wait_for(timeout=30000)
        # The fourth time-sampling slider is the frequency control.
        frequency = page.get_by_role('slider').nth(3)
        frequency.focus()
        frequency.press('Home')
        frequency.press('ArrowRight')
        page.get_by_text('Sampling frequency: 21.0 Hz',exact=False).wait_for(timeout=30000)
        with page.expect_download() as event:
            page.get_by_role('button',name='Download temporal samples (CSV)',exact=True).click()
        import numpy as np
        samples = np.loadtxt(event.value.path(),delimiter=',',skiprows=1)
        assert len(samples) == 21
        assert abs(samples[1,0] - 1/21) < 1e-12
        page.get_by_role('combobox',name='Experiment',exact=True).select_option(label='Well sampled')
        page.get_by_text('Sampling frequency: 200.0 Hz',exact=False).wait_for(timeout=30000)
        print('Sampling frequency control, CSV, presets and simplified layout passed',flush=True)
        for kind, title in [('tdem', 'TDEM sounding'), ('fdem', 'FDEM depth sensitivity')]:
            page.goto(f'http://127.0.0.1:8012/{kind}_browser.html',wait_until='domcontentloaded')
            page.locator('#loader').wait_for(state='hidden',timeout=180000)
            page.get_by_role('combobox',name='Mode',exact=True).select_option(label='Challenge')
            if kind == 'tdem':
                page.get_by_text('Challenge · Weighted RMS misfit:',exact=False).wait_for(timeout=30000)
            else:
                page.get_by_text('The target is locked.',exact=False).wait_for(timeout=30000)
            page.wait_for_function(f"Bokeh.documents.filter(d => d.get_model_by_name('{kind}_earth_truth')).at(-1).get_model_by_name('{kind}_earth_truth').data.depth.length === 0")
            with page.expect_download() as event:
                page.get_by_role('button',name='Download measurements (CSV)',exact=True).click()
            text=Path(event.value.path()).read_text()
            assert 'clean' not in text.splitlines()[0]
            if kind == 'fdem':
                assert len(text.splitlines()) == 7
                assert text.splitlines()[1].startswith('10,HCP,6400,')
                assert text.splitlines()[6].startswith('40,VCP,400,')
                page.wait_for_function("Bokeh.documents.filter(d => d.get_model_by_name('fdem_sensitivity')).at(-1).get_model_by_name('fdem_sensitivity').data.HCP_pct[0] === 100")
            else:
                assert len(text.splitlines()) > 8
            page.get_by_role('button',name='Fit trial model to measurements',exact=True).click()
            if kind == 'fdem':
                page.get_by_text('Fit complete.',exact=False).wait_for(timeout=60000)
            else:
                page.get_by_text('Fit converged.',exact=False).wait_for(timeout=180000)
                page.get_by_role('button',name='Calculate sensitivity',exact=True).click()
                page.wait_for_function(f"Bokeh.documents.filter(d => d.get_model_by_name('{kind}_sensitivity')).at(-1).get_model_by_name('{kind}_sensitivity').data.top.length > 0",timeout=60000)
            page.get_by_role('button',name='Reveal earth model',exact=True).click()
            page.wait_for_function(f"Bokeh.documents.filter(d => d.get_model_by_name('{kind}_earth_truth')).at(-1).get_model_by_name('{kind}_earth_truth').data.depth.length === 4")
            if kind == 'fdem':
                page.get_by_role('combobox',name='Spacing and frequency',exact=True).select_option(label='40 m · 400 Hz')
                page.get_by_role('combobox',name='Coil orientation',exact=True).select_option(label='VCP · horizontal magnetic dipoles')
                page.get_by_text('40 m VCP · 400 Hz',exact=False).wait_for(timeout=30000)
                page.wait_for_function('!pyodideWorker.busy && pyodideWorker.queue.length === 0')
            page.get_by_role('button',name='Reset laboratory',exact=True).click()
            reset_text = 'Explore · Weighted RMS misfit:' if kind == 'tdem' else '20 m HCP · 1,600 Hz'
            page.get_by_text(reset_text,exact=False).wait_for(timeout=30000)
            print(f'{title}: worker, challenge, download, fit, sensitivity and reset passed',flush=True)
        page.goto('http://127.0.0.1:8012/acoustic_browser.html',wait_until='domcontentloaded')
        page.locator('#loader').wait_for(state='hidden',timeout=180000)
        guide=page.get_by_role('button',name='Show travel-time curves',exact=True)
        guide.wait_for(state='visible')
        guide.click()
        page.wait_for_function("Bokeh.documents.filter(d => d.get_model_by_name('travel_time_curve_0')).at(-1).get_model_by_name('travel_time_curve_0').visible === false")
        guide.click()
        page.wait_for_function("Bokeh.documents.filter(d => d.get_model_by_name('travel_time_curve_0')).at(-1).get_model_by_name('travel_time_curve_0').visible === true")
        page.get_by_role('button',name='Run simulation',exact=True).click()
        page.get_by_text('Simulation ready.',exact=False).wait_for(timeout=180000)
        assert page.get_by_text('Scattered field',exact=True).count() == 0
        page.get_by_role('combobox',name='Demonstration case',exact=True).select_option(label='Deep, large anomaly')
        page.get_by_role('button',name='Run simulation',exact=True).click()
        page.get_by_text('depth 450 m',exact=False).wait_for(timeout=180000)
        with page.expect_download() as event:
            page.get_by_role('button',name='Download receiver waveforms (CSV)',exact=True).click()
        assert event.value.suggested_filename == 'acoustic_receivers.csv'
        text=Path(event.value.path()).read_text()
        assert 'short_full_with_noise_900m' in text.splitlines()[0]
        assert len(text.splitlines()) > 500
        print('Acoustic worker simulation and receiver export passed',flush=True)
        browser.close()
finally:
    server.shutdown()
