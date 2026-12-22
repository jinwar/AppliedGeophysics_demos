"""Interactive low-induction-number laboratory for the six EM34-3 channels."""
import csv
import io
import json
from dataclasses import asdict

import numpy as np
import panel as pn
from bokeh.models import (BoxAnnotation, ColumnDataSource, FixedTicker,
                          HoverTool, LabelSet, Range1d, Span)
from shared.em_model import Earth, observe, profile
from shared.style import NAVY, ORANGE, TEAL, plot, template
from . import lin
from .learning import NOTES
from .model import ORIENTATIONS, cumulative, depth_weight

COLORS = (NAVY, TEAL)
LABELS = [f'{s} m {o[:3]}' for s, o in lin.CHANNELS]


def depth_panel(title, xlabel):
    fig = plot(title, xlabel, 'Depth (m)', 308)
    fig.y_range = Range1d(70, 0)
    fig.toolbar_location = None
    fig.title.text_color = NAVY
    fig.min_border_left = 54
    return fig


def below(fig):
    legend = fig.legend[0]
    fig.center.remove(legend)
    legend.orientation = 'horizontal'
    legend.label_text_font_size = '9pt'
    legend.glyph_width = 20
    legend.padding = 2
    legend.margin = 1
    fig.add_layout(legend, 'below')


def create_app():
    pn.extension()
    mode = pn.widgets.Select(name='Mode', options=['Explore', 'Challenge'])
    reveal = pn.widgets.Toggle(name='Reveal earth model', button_type='success')
    case = pn.widgets.Select(name='Experiment', options=list(lin.CASES))
    load = pn.widgets.Button(name='Load experiment', button_type='primary')
    reset = pn.widgets.Button(name='Reset laboratory')
    spacing = pn.widgets.Select(name='Spacing and frequency',
        options={f'{s} m · {f:,} Hz': s for s, f in lin.PAIRS.items()}, value=20)
    orientation = pn.widgets.Select(name='Coil orientation', options=ORIENTATIONS)
    noise = pn.widgets.FloatSlider(name='Noise (%)', start=0, end=10, value=0, step=.5)
    seed = pn.widgets.IntInput(name='Noise seed', value=12, start=0, end=1000000)
    reroll = pn.widgets.Button(name='New noise realization')
    compare = pn.widgets.Toggle(name='Compare a trial model', button_type='primary')
    fixed = pn.widgets.Checkbox(name='Keep trial thickness fixed', value=True)
    fit_button = pn.widgets.Button(name='Fit trial model to measurements', button_type='primary')
    fit_message = pn.pane.Markdown()
    status = pn.pane.Markdown(margin=(0, 10))
    equation = pn.pane.Markdown(margin=(0, 10, 5, 10))
    result_text = pn.pane.Markdown()
    state = dict(busy=False, target=None)

    def controls(prefix):
        return [pn.widgets.FloatSlider(name=prefix + name, start=1, end=limit, value=1,
                                       step=.1, format='0.0')
                for name, limit in [('top conductivity (mS/m)', lin.MAX_MS),
                                    ('basement conductivity (mS/m)', lin.MAX_MS),
                                    ('top thickness (m)', lin.MAX_DEPTH)]]

    truth, trial = controls('Earth: '), controls('Trial: ')
    truth_box = pn.Column(*truth, margin=0)
    locked_note = pn.pane.Markdown('The target is locked. Match all six readings, then reveal the model.')
    trial_box = pn.Card(pn.Row(pn.Column(*trial, sizing_mode='stretch_width'),
                               pn.Column(fixed, fit_button, fit_message, result_text,
                                         sizing_mode='stretch_width'), sizing_mode='stretch_width'),
                        title='Inversion · Trial model', collapsible=False,
                        sizing_mode='stretch_width')
    true_src = ColumnDataSource(dict(conductivity=[], depth=[]), name='fdem_earth_truth')
    trial_src = ColumnDataSource(dict(conductivity=[], depth=[]), name='fdem_earth_trial')
    earth_plot = depth_panel('01 · Subsurface model', 'Conductivity (mS/m)')
    earth_plot.x_range = Range1d(0, 11)
    earth_plot.line('conductivity', 'depth', source=true_src, color=NAVY, line_width=4,
                    legend_label='Earth')
    earth_plot.line('conductivity', 'depth', source=trial_src, color=ORANGE, line_width=3,
                    line_dash='dashed', legend_label='Trial')
    below(earth_plot)

    bars = plot('02 · Apparent conductivity', 'Coil spacing and orientation', 'mS/m', 308)
    bars.toolbar_location = None
    bars.title.text_color = NAVY
    bars.y_range = Range1d(0, 11)
    bars.x_range = Range1d(-.6, 5.6)
    bars.xaxis.ticker = FixedTicker(ticks=list(range(6)))
    bars.xaxis.major_label_overrides = {i: f'{s} m\n{o[:3]}' for i, (s, o) in enumerate(lin.CHANNELS)}
    bars.xaxis.major_label_text_font_size = '9pt'
    bars.xgrid.visible = False
    bar_src = ColumnDataSource(dict(x=[], observed=[], color=[], label=[], name=[], freq=[]),
                               name='fdem_apparent')
    highlight = BoxAnnotation(fill_color='#f9c74f', fill_alpha=.24, level='underlay',
                              line_alpha=0)
    bars.add_layout(highlight)
    glyph = bars.vbar('x', top='observed', width=.68, source=bar_src, fill_color='color',
                      line_color=None, legend_label='Reading')
    bars.add_layout(LabelSet(x='x', y='observed', text='label', source=bar_src,
                             text_align='center', text_font_size='9pt', y_offset=4, text_color=NAVY))
    bars.add_tools(HoverTool(renderers=[glyph], tooltips=[('Channel', '@name'),
                           ('Frequency', '@freq Hz'), ('Reading', '@observed{0.000} mS/m')]))
    predictions = ColumnDataSource(dict(left=[], right=[], value=[]), name='fdem_predictions')
    bars.segment('left', 'value', 'right', 'value', source=predictions, line_width=4,
                 color=ORANGE, legend_label='Trial')
    below(bars)

    density = depth_panel('03 · Depth sensitivity', 'Weight per meter (1/m)')
    fraction = depth_panel('04 · Cumulative sensitivity', 'Weight below depth (%)')
    density.x_range = Range1d(0, .105)
    fraction.x_range = Range1d(0, 102)
    curves = ColumnDataSource(dict(depth=[], HCP=[], VCP=[], HCP_pct=[], VCP_pct=[]),
                              name='fdem_sensitivity')
    lines, markers = [], []
    for fig, suffix in [(density, ''), (fraction, '_pct')]:
        for o, color in zip(ORIENTATIONS, COLORS):
            lines.append(fig.line(o[:3] + suffix, 'depth', source=curves, color=color,
                                  legend_label=o[:3], line_width=2))
        marker = Span(dimension='width', line_color=ORANGE, line_dash='dashed', line_width=2)
        fig.add_layout(marker)
        markers.append(marker)
        fig.add_tools(HoverTool(mode='hline', renderers=[lines[-2]], tooltips=[
            ('Depth', '@depth{0.0} m'), ('HCP below', '@HCP_pct{0.0}%'), ('VCP below', '@VCP_pct{0.0}%')]))
        below(fig)

    def read(w):
        return Earth(w[0].value / 1000, w[1].value / 1000, w[2].value)

    def assign(w, earth):
        for slider, value in zip(w, (earth.sigma1 * 1000, earth.sigma2 * 1000, earth.thickness)):
            slider.value = float(value)

    def update(event=None):
        if state['busy']:
            return
        locked = mode.value == 'Challenge'
        if not locked:
            state['target'] = None
        elif state['target'] is None:
            state['target'] = read(truth)
        show = not locked or reveal.value
        fitting = locked or compare.value
        for widget in truth + [case, load]:
            widget.disabled = locked
        case.visible = load.visible = truth_box.visible = show
        reveal.visible = locked
        locked_note.visible = locked
        compare.visible = not locked
        trial_box.visible = fitting
        target = state['target'] if locked else read(truth)
        guess = read(trial)
        clean = lin.readings(target)
        obs, err = observe(clean, noise.value, seed.value)
        pred = lin.readings(guess)
        state.update(earth=target, trial=guess, clean=clean, observed=obs,
                     uncertainty=err, predicted=pred, visible=show, fitting=fitting)
        empty = dict(conductivity=[], depth=[])
        true_src.data = profile(target, 70) if show else empty
        trial_src.data = profile(guess, 70) if fitting else empty
        x = np.arange(6, dtype=float)
        bar_src.data = dict(x=x, observed=obs, color=list(COLORS)*3, name=LABELS,
                            label=[f'{v:.2f}' for v in obs], freq=[lin.PAIRS[s] for s, _ in lin.CHANNELS])
        predictions.data = (dict(left=x-.40, right=x+.40, value=pred) if fitting
                            else dict(left=[], right=[], value=[]))
        bars.y_range.end = max(11., 1.25 * max(obs))
        bars.legend.visible = earth_plot.legend.visible = fitting
        s, o = spacing.value, orientation.value
        k = lin.CHANNELS.index((s, o))
        highlight.left, highlight.right = k-.47, k+.47
        status.object = (f'**{LABELS[k]} · {lin.PAIRS[s]:,} Hz**  —  '
                         f'Highlighted reading **{obs[k]:.2f} mS/m**')
        z = np.linspace(0., 70., 351)
        d = dict(depth=z)
        for orient in ORIENTATIONS:
            d[orient[:3]] = depth_weight(z, s, orient)
            d[orient[:3] + '_pct'] = 100 * cumulative(z, s, orient)
        curves.data = d
        density.x_range.end = 2.1 / s
        for i, line in enumerate(lines):
            line.glyph.line_width = 4 if i % 2 == k % 2 else 1.8
        example = target if show else guess
        for marker in markers:
            marker.location = example.thickness
        top, base = lin.weights(example.thickness)[k]
        which = 'Earth' if show else 'Trial'
        equation.object = (
            f'**{which} interface at {example.thickness:.1f} m** · The dashed line marks the boundary. '
            f'The selected {o[:3]} configuration places **{100*top:.1f}%** of its weight above '
            f'and **{100*base:.1f}%** below it.\n\n'
            f'**{which} prediction** ≈ {top:.3f} × {1000*example.sigma1:.2f} + '
            f'{base:.3f} × {1000*example.sigma2:.2f} = **{lin.readings(example)[k]:.2f} mS/m**'
            + (' before noise.' if noise.value else '.'))
        rms = np.sqrt(np.mean((pred - obs)**2))
        result_text.object = (
            f'**RMS difference across six readings · {rms:.3f} mS/m**\n\n'
            f'Trial layers (mS/m) · {1000*guess.sigma1:.2f} above, {1000*guess.sigma2:.2f} below. '
            f'Interface at {guess.thickness:.1f} m.')
        if event is None or not any(event.obj is w for w in (orientation, spacing, reveal)):
            fit_message.object = ('Set a trial thickness and fit both conductivities. Uncheck the box '
                                  'to estimate thickness too. Orange marks show the trial predictions.')

    def fit(event):
        depth = trial[2].value if fixed.value else None
        fitted = lin.fit(state['observed'], state['uncertainty'], depth)
        if depth is None and np.ptp(state['observed']) < 1e-10:
            # Uniform data contain no depth information. Keep the student's boundary.
            fitted = lin.fit(state['observed'], state['uncertainty'], trial[2].value)
        state['busy'] = True
        try:
            assign(trial, fitted)
        finally:
            state['busy'] = False
        update()
        note = ('Equal conductivities leave the interface depth unconstrained.'
                if abs(fitted.sigma1 - fitted.sigma2) < 1e-6 else
                'Try another fixed thickness and compare the RMS difference.')
        fit_message.object = '**Fit complete.** ' + note

    def load_case(event=None):
        if mode.value == 'Challenge':
            return
        state['busy'] = True
        try:
            assign(truth, lin.CASES[case.value])
            assign(trial, lin.START)
        finally:
            state['busy'] = False
        update()

    def reset_all(event):
        state['busy'] = True
        mode.value = 'Explore'
        reveal.value = compare.value = False
        case.value = next(iter(lin.CASES))
        spacing.value, orientation.value = 20, ORIENTATIONS[0]
        seed.value, noise.value, fixed.value = 12, 0, True
        state['busy'] = False
        load_case()

    def change_mode(event):
        if not state['busy']:
            reveal.value = False
            update()

    def csv_download():
        stream = io.StringIO()
        writer = csv.writer(stream)
        fields = ['observed', 'uncertainty']
        if state['fitting']:
            fields.append('predicted')
        if state['visible']:
            fields.append('clean')
        writer.writerow(['spacing_m', 'orientation', 'frequency_hz'] +
                        [key + '_mS_per_m' for key in fields])
        for i, (s, o) in enumerate(lin.CHANNELS):
            writer.writerow([s, o[:3], lin.PAIRS[s]] + [state[key][i] for key in fields])
        stream.seek(0)
        return stream

    def params_download():
        settings = dict(solver='EM34-3 analytical LIN', mode=mode.value,
                        units=dict(conductivity='S/m', thickness='m'),
                        spacing_m_to_frequency_hz=lin.PAIRS, orientations=ORIENTATIONS,
                        selected_spacing_m=spacing.value, selected_orientation=orientation.value,
                        noise_percent=noise.value, seed=seed.value)
        if state['visible']:
            settings['earth'] = asdict(state['earth'])
        if state['fitting']:
            settings.update(trial=asdict(state['trial']), fixed_thickness=fixed.value)
        return io.StringIO(json.dumps(settings, indent=2))

    download = pn.widgets.FileDownload(label='Download measurements (CSV)',
                                       filename='fdem_measurements.csv', callback=csv_download)
    params = pn.widgets.FileDownload(label='Download parameters (JSON)',
                                     filename='fdem_parameters.json', callback=params_download)
    for widget in truth + trial + [compare, reveal, noise, seed, orientation, spacing, fixed]:
        widget.param.watch(update, 'value')
    mode.param.watch(change_mode, 'value')
    load.on_click(load_case)
    reset.on_click(reset_all)
    reroll.on_click(lambda event: setattr(seed, 'value', (seed.value + 1) % 1000001))
    fit_button.on_click(fit)
    load_case()
    sidebar = [pn.pane.Markdown('### EM34-3 survey'), mode, reveal, locked_note, case, load,
               pn.pane.Markdown('### Highlight a reading'), spacing, orientation, truth_box,
               pn.Accordion(('Measurement noise', pn.Column(noise, seed, reroll)), active=[]), reset]
    main = [
        pn.pane.Markdown('## Six readings over one Earth\n'
                         'How does rotating the coils change the reading? Compare both orientations '
                         'at each spacing using the **low-induction-number (LIN) approximation**.'),
        status, pn.Row(earth_plot, bars, sizing_mode='stretch_width'),
        compare, trial_box, pn.Row(density, fraction, sizing_mode='stretch_width'), equation,
        pn.Accordion(('Experiments and equations', pn.pane.Markdown(NOTES)), active=[]),
        pn.Row(download, params)]
    return template('FDEM depth sensitivity', main, sidebar)
