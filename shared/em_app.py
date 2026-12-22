"""EM entry point and time-domain sounding interface."""
from functools import lru_cache
import io
import json
from dataclasses import asdict
import numpy as np
import panel as pn
from bokeh.models import ColumnDataSource, Range1d, LogScale, LogTicker, LogTickFormatter
from shared.style import plot, template, NAVY, TEAL, ORANGE
from shared.em_model import Earth, PRESETS, observe, profile, fit_earth, sensitivity


@lru_cache(maxsize=20)
def _uniform_curve(side):
    """One square-loop response covers all gate times by diffusion scaling."""
    from tdem_sounding import model
    reference = .02
    # With displacement current neglected, V(t, s) = q V(q t, reference),
    # q = reference/s. Cover 0.01–10 ms and 1–300 mS/m with margin.
    sweep = model.Acquisition(side, 1., .0006, 210., 1201)
    voltage = model.forward(Earth(reference, reference), sweep)
    if not np.all(np.isfinite(voltage) & (voltage > 0)):
        raise ValueError('Uniform-earth calibration failed.')
    return np.log(sweep.axis), np.log(voltage)


@lru_cache(maxsize=12)
def _gate_curves(acq):
    from tdem_sounding import model
    log_t, log_v = _uniform_curve(acq.side)
    sigma = np.geomspace(1., 300., 801)  # mS/m
    q = 20. / sigma
    times = acq.axis[:, None] * q
    curves = np.interp(np.log(times), log_t, log_v) + np.log(acq.current * q)
    # Use the same numerical transform as the actual gate at both limits.
    for j in (0, -1):
        s = sigma[j] / 1000
        curves[:, j] = np.log(model.forward(Earth(s, s), acq))
    return np.log(sigma), curves


def tdem_apparent(voltage, acq):
    """Match signed nV to a unique uniform half-space in the slider range."""
    logs, curves = _gate_curves(acq)
    result = np.full(len(voltage), np.nan)
    for i, (v, curve) in enumerate(zip(voltage, curves)):
        if not np.isfinite(v) or v <= 0:
            continue
        target = np.log(v)
        # Allow small numerical transform errors at the two slider limits.
        if abs(target-curve[0]) < 1e-8:
            target = curve[0]
        elif abs(target-curve[-1]) < 1e-8:
            target = curve[-1]
        d = curve - target
        crossings = np.flatnonzero(d[1:] * d[:-1] < 0)
        exact = np.flatnonzero(d == 0)
        if len(crossings) + len(exact) != 1:
            continue
        if len(exact):
            result[i] = np.exp(logs[exact[0]])
        else:
            j = crossings[0]
            result[i] = np.exp(logs[j] - d[j]*(logs[j+1]-logs[j])/(d[j+1]-d[j]))
    return result


def logarithmic(fig, axis):
    setattr(fig, axis+'_scale', LogScale())
    ax = getattr(fig, axis+'axis')
    ax.ticker = LogTicker()
    ax.formatter = LogTickFormatter()
    getattr(fig, axis+'grid').ticker = ax[0].ticker


def create_em_app(kind):
    if kind == 'fdem':
        from fdem_sensitivity.app import create_app
        return create_app()
    pn.extension()
    from tdem_sounding import model
    from tdem_sounding.learning import NOTES as notes
    title = 'TDEM sounding'
    state = {'busy': False, 'result': None, 'fit': '', 'challenge_earth': None}
    mode = pn.widgets.Select(name='Mode', options=['Explore', 'Challenge'])
    reveal = pn.widgets.Toggle(name='Reveal earth model', value=False, button_type='success')
    preset = pn.widgets.Select(name='Experiment', options=list(PRESETS))
    load = pn.widgets.Button(name='Load experiment', button_type='primary')
    reset = pn.widgets.Button(name='Reset laboratory')
    seed = pn.widgets.IntInput(name='Noise seed', value=12, start=0, end=1000000)
    noise = pn.widgets.FloatSlider(name='Noise (%)', start=0, end=10, step=.5, value=3)
    reroll = pn.widgets.Button(name='New noise realization')

    def earth_controls(prefix, earth):
        return [pn.widgets.FloatSlider(name=prefix+'top conductivity (mS/m)', start=1, end=300, step=1, value=earth.sigma1*1000),
            pn.widgets.FloatSlider(name=prefix+'basement conductivity (mS/m)', start=1, end=300, step=1, value=earth.sigma2*1000),
            pn.widgets.FloatSlider(name=prefix+'top thickness (m)', start=1, end=100, step=1, value=earth.thickness)]
    truth = earth_controls('Earth: ', Earth())
    trial = earth_controls('Trial: ', Earth(.03,.03,30))
    truth_box = pn.Column(*truth)
    trial_box = pn.Column(*trial)
    challenge_note = pn.pane.Markdown(
        '**Subsurface model locked.** Tune the separate trial model to match the measurements. '
        'Reveal shows the target without unlocking it. Return to Explore to change the target.',
        visible=False)
    settings = {}
    def setting(key, widget):
        settings[key] = widget
        return widget
    acquisition_widgets = [
        setting('side', pn.widgets.FloatSlider(name='Square loop side (m)', start=10,end=100,step=5,value=40)),
        setting('current', pn.widgets.FloatSlider(name='Transmitter current (A)',start=1,end=10,step=1,value=1)),
        setting('first_ms', pn.widgets.Select(name='First gate (ms)',options=[.01,.03,.1,.3],value=.03)),
        setting('last_ms', pn.widgets.Select(name='Last gate (ms)',options=[.3,1.,3.,10.],value=3.)),
        setting('gates', pn.widgets.IntSlider(name='Number of time gates',start=8,end=30,step=2,value=20))]
    defaults = {k:w.value for k,w in settings.items()}
    fit_button = pn.widgets.Button(name='Fit trial model to measurements', button_type='primary')
    fit_message = pn.pane.Markdown('Adjust the trial model, then fit. Try different starting models to test uniqueness.')
    status = pn.pane.Markdown()
    alert = pn.pane.Alert('',alert_type='warning',visible=False)
    data = ColumnDataSource(dict(x=[],observed=[],trial=[],truth=[],lower=[],upper=[]),name=kind+'_response')
    second = ColumnDataSource(dict(x=[],observed=[],trial=[],truth=[]),name=kind+'_second')
    earth_true = ColumnDataSource(dict(conductivity=[],depth=[]),name=kind+'_earth_truth')
    earth_trial = ColumnDataSource(dict(conductivity=[],depth=[]),name=kind+'_earth_trial')
    earth_plot = plot('03 · Earth and interpretation', 'Conductivity (mS/m)', 'Depth below surface (m)',330)
    logarithmic(earth_plot,'x')
    earth_plot.y_range = Range1d(120,0)
    earth_plot.line('conductivity','depth',source=earth_true,color=NAVY,line_width=3,legend_label='True earth')
    earth_plot.line('conductivity','depth',source=earth_trial,color=ORANGE,line_width=3,line_dash='dashed',legend_label='Trial earth')
    xlabel = 'Time after current shutoff (ms)'
    response = plot('01 · Transient voltage',xlabel,
                    '|Voltage| (nV, 1 m² receiver)',330)
    logarithmic(response,'x')
    logarithmic(response,'y')
    response.line('x','truth',source=data,color=NAVY,legend_label='Noise-free',line_width=2)
    response.line('x','trial',source=data,color=ORANGE,legend_label='Trial',line_width=2,line_dash='dashed')
    response.scatter('x','observed',source=data,color=TEAL,size=7,legend_label='Measured')
    response.segment('x','lower','x','upper',source=data,color=TEAL,alpha=.5)
    second_plot = plot('04 · Weighted residuals',xlabel,
                       '(Trial − measured) / uncertainty',260)
    logarithmic(second_plot,'x')
    second_plot.line('x','trial',source=second,color=ORANGE,legend_label='Weighted residual')
    sensitivity_source = ColumnDataSource(dict(x=[],top=[],basement=[],thickness=[]),name=kind+'_sensitivity')
    sensitivity_plot = plot(('05')+' · Sensitivity around the trial model',xlabel,'Response derivative / data uncertainty',260)
    logarithmic(sensitivity_plot,'x')
    for key,label,color in [('top','Top conductivity',NAVY),('basement','Basement conductivity',TEAL),('thickness','Top thickness',ORANGE)]:
        sensitivity_plot.line('x',key,source=sensitivity_source,color=color,line_width=2,legend_label=label)
    sensitivity_toggle = pn.widgets.Toggle(name='Calculate sensitivity',value=False)
    apparent_source = ColumnDataSource(dict(x=[],observed=[],trial=[],truth=[]),name='tdem_apparent')
    apparent_plot = plot('02 · Apparent conductivity',xlabel,'Apparent conductivity (mS/m)',330)
    apparent_plot.x_range = response.x_range
    apparent_plot.y_range = Range1d(.8, 360)
    logarithmic(apparent_plot,'x')
    logarithmic(apparent_plot,'y')
    apparent_plot.line('x','truth',source=apparent_source,color=NAVY,legend_label='Noise-free',line_width=2)
    apparent_plot.line('x','trial',source=apparent_source,color=ORANGE,legend_label='Trial',line_width=2,line_dash='dashed')
    apparent_plot.scatter('x','observed',source=apparent_source,color=TEAL,size=7,legend_label='Measured')
    for fig in (response, apparent_plot):
        legend = fig.legend[0]
        fig.center.remove(legend)
        legend.orientation = 'horizontal'
        legend.glyph_width = 16
        legend.padding = 3
        legend.spacing = 8
        legend.margin = 2
        fig.add_layout(legend, 'below')
    for fig in [earth_plot,response,second_plot,sensitivity_plot,apparent_plot]:
        fig.legend.location='top_right'
        fig.legend.click_policy='hide'
        fig.legend.label_text_font_size='9pt'

    def earth_from(controls):
        return Earth(controls[0].value/1000,controls[1].value/1000,controls[2].value)

    def assign_earth(controls, earth):
        for control,value in zip(controls,[earth.sigma1*1000,earth.sigma2*1000,earth.thickness]):
            control.value=float(value)

    def update(event=None):
        if state['busy']:
            return
        visible = mode.value == 'Explore' or reveal.value
        locked = mode.value == 'Challenge'
        if locked and state['challenge_earth'] is None:
            state['challenge_earth'] = earth_from(truth)
        elif not locked:
            state['challenge_earth'] = None
        for control in truth:
            control.disabled = locked
        preset.disabled = load.disabled = locked
        challenge_note.visible = locked
        truth_box.visible = visible
        preset.visible = load.visible = visible
        reveal.visible = mode.value == 'Challenge'
        try:
            earth=state['challenge_earth'] if locked else earth_from(truth)
            alternative=earth_from(trial)
            acq=model.Acquisition(**{k:w.value for k,w in settings.items()})
            x=acq.axis*1000
            clean=model.forward(earth,acq)
            measured,uncertainty=observe(clean,noise.value,seed.value)
            predicted=model.forward(alternative,acq)
            if not np.all(np.isfinite(clean)) or not np.all(np.isfinite(predicted)):
                raise ValueError('Non-finite response; choose another acquisition range.')
            apparent = dict(x=x, observed=tdem_apparent(measured,acq),
                trial=tdem_apparent(predicted,acq),
                truth=tdem_apparent(clean,acq) if visible else np.full(len(x),np.nan))
            if noise.value > 0:
                apparent['observed'][measured <= uncertainty] = np.nan
            residual=(predicted-measured)/uncertainty
            rms=float(np.sqrt(np.mean(residual**2)))
        except ValueError as exc:
            alert.object=str(exc)+' Plots retain the last valid calculation.'
            alert.visible=True
            csv.disabled=params.disabled=fit_button.disabled=True
            state['result']=None
            return
        alert.visible=False
        csv.disabled=params.disabled=fit_button.disabled=False
        state['result']=dict(earth=earth,trial=alternative,acquisition=acq,x=x,clean=clean,
            observed=measured,uncertainty=uncertainty,predicted=predicted,visible=visible)
        earth_true.data=profile(earth,120) if visible else dict(conductivity=[],depth=[])
        earth_trial.data=profile(alternative,120)
        hidden=np.full(len(x),np.nan)
        # Signed values are retained in CSV. Log plot shows magnitudes only.
        data.data=dict(x=x,observed=np.abs(measured),trial=np.abs(predicted),truth=np.abs(clean) if visible else hidden,
            lower=np.where(np.abs(measured)>uncertainty,np.abs(measured)-uncertainty,np.nan),upper=np.abs(measured)+uncertainty)
        second.data=dict(x=x,trial=residual,observed=hidden,truth=hidden)
        apparent_source.data = apparent
        state['result']['apparent'] = apparent
        n = np.isfinite(apparent['observed']).sum()
        extra = f'Apparent conductivity estimated at {n} of {len(x)} measured gates.'
        sensitivity_plot.visible=sensitivity_toggle.value
        if sensitivity_toggle.value:
            deriv=sensitivity(model.forward,alternative,acq)
            scale=uncertainty
            sensitivity_source.data=dict(x=x,top=deriv[:,0]/scale,basement=deriv[:,1]/scale,thickness=deriv[:,2]/scale)
        else:
            sensitivity_source.data=dict(x=[],top=[],basement=[],thickness=[])
        status.object=f'**{mode.value} · Weighted RMS misfit: {rms:.2f} · Noise seed: {seed.value}**\n\n'+extra

    def fit(event):
        if state['result'] is None:
            return
        fit_button.loading=True
        fit_message.object='Fitting three log parameters…'
        try:
            r=state['result']
            fitted,result=fit_earth(model.forward,r['acquisition'],r['observed'],r['uncertainty'],r['trial'])
            state['busy']=True
            assign_earth(trial,fitted)
            state['busy']=False
            update()
            fit_message.object=('**Fit converged.**' if result.success else '**Iteration limit reached; trial updated to the best current fit.**')+f' {result.nfev} forward evaluations reported by optimizer. A good fit does not establish a unique earth. Change the starting trial and fit again.'
        except (ValueError,RuntimeError) as exc:
            fit_message.object=f'Fit failed: {exc}'
        finally:
            state['busy']=False
            fit_button.loading=False

    def load_case(event=None):
        if mode.value == 'Challenge':
            return
        state['busy']=True
        assign_earth(truth,PRESETS[preset.value])
        assign_earth(trial,Earth(.03,.03,30))
        state['busy']=False
        fit_message.object='New experiment loaded. Predict the response before fitting.'
        update()

    def reset_all(event):
        state['busy']=True
        mode.value='Explore'; reveal.value=False; preset.value=list(PRESETS)[0]
        seed.value=12; noise.value=3; sensitivity_toggle.value=False
        for k,w in settings.items():
            w.value=defaults[k]
        state['busy']=False
        load_case()

    def csv_download():
        r=state['result']; columns=[r['x']]; labels=['time_ms']
        for key in ['observed','uncertainty','predicted']+(['clean'] if r['visible'] else []):
            columns.append(r[key]); labels.append(key+'_nV')
        for key in ['observed','trial']+(['truth'] if r['visible'] else []):
            columns.append(r['apparent'][key])
            labels.append(key+'_apparent_mS_per_m')
        stream=io.StringIO()
        np.savetxt(stream,np.column_stack(columns),delimiter=',',header=','.join(labels),comments='')
        stream.seek(0)
        return stream

    def parameters_download():
        r=state['result']
        exported=dict(laboratory=kind,solver='empymod 1.10.6 NumPy core with compatibility patches',
            acquisition=asdict(r['acquisition']),trial=asdict(r['trial']),noise_percent=noise.value,
            seed=seed.value,mode=mode.value,truth_revealed=r['visible'],
            units=dict(conductivity='S/m',thickness='m'),
            uncertainty='max(relative noise * abs(clean), 0.001 * global max(abs(clean))); no random noise at 0%')
        if r['visible']:
            exported['earth']=asdict(r['earth'])
        return io.StringIO(json.dumps(exported,indent=2))

    csv=pn.widgets.FileDownload(label='Download measurements (CSV)',filename=kind+'_measurements.csv',callback=csv_download)
    params=pn.widgets.FileDownload(label='Download parameters (JSON)',filename=kind+'_parameters.json',callback=parameters_download)
    for w in truth+trial+list(settings.values())+[mode,reveal,noise,seed,sensitivity_toggle]:
        w.param.watch(update,'value')
    load.on_click(load_case)
    reset.on_click(reset_all)
    reroll.on_click(lambda event:setattr(seed,'value',(seed.value+1)%1000001))
    fit_button.on_click(fit)
    update()
    prompt='How do early and late gates constrain different parts of the earth? Can a different thickness and conductivity fit the same transient?'
    sidebar=[pn.pane.Markdown('### Explore → Predict → Explain'),mode,reveal,preset,load,
        pn.Accordion(('Subsurface model',pn.Column(challenge_note,truth_box)),('Acquisition',pn.Column(*acquisition_widgets)),
                     ('Measurement noise',pn.Column(noise,seed,reroll)),active=[0,1]),reset]
    interpretation=[pn.Card(
        pn.pane.Markdown('Adjust trial conductivity and thickness to match the measured transient. '
                         'Compare the orange trial prediction with the measurements in figure 01 '
                         'and use the weighted RMS misfit to judge the match.'),
        trial_box,fit_button,fit_message,
        title='Trial model · Student controls',collapsible=False,sizing_mode='stretch_width')]
    comparison = [
        pn.Row(response, apparent_plot, sizing_mode='stretch_width'),
        pn.pane.Markdown('At each time, **apparent conductivity** is the conductivity of a uniform earth '
            'that gives the same voltage for this square loop. Gaps indicate no unique match within '
            '1–300 mS/m. With noise on, measured voltages at or below one standard deviation are also omitted '
            'from the conductivity plot. The voltage plot shows magnitudes.'),
        pn.Row(earth_plot, interpretation[0], sizing_mode='stretch_width')]
    main=[pn.pane.Markdown('## '+title+'\n'+prompt),status,alert,*comparison,
        second_plot, sensitivity_toggle, sensitivity_plot,
        pn.pane.Markdown('Sensitivity is the derivative with respect to a **natural-log parameter**, divided by data uncertainty, at the trial earth. It is not a depth-of-investigation boundary.'),
        pn.Accordion(('Experiments, equations & assumptions',pn.pane.Markdown(notes)),active=[]),pn.Row(csv,params)]
    return template(title,main,sidebar)
