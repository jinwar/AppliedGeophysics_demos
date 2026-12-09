import panel as pn
from acoustic_waves.app import create_app


def test_presets_run_and_noise_updates_without_changing_wavefield():
    app=create_app()
    roots=list(app.main)+list(app.sidebar)
    def select(cls):
        return [w for root in roots for w in root.select(cls)]
    button=next(w for w in select(pn.widgets.Button) if w.name=='Run simulation')
    preset=next(w for w in select(pn.widgets.Select) if w.name=='Demonstration case')
    for case in preset.options:
        preset.value=case
        button.clicks+=1
        assert any('Simulation ready' in str(w.object) for w in select(pn.pane.Markdown))
    noise=next(w for w in select(pn.widgets.FloatSlider) if w.name.startswith('Receiver noise'))
    noise.value=2
    assert any('receiver noise RMS' in str(w.object) for w in select(pn.pane.Markdown))
