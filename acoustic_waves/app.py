"""Shared Panel app for a Python server or a Pyodide worker."""
import io
import numpy as np
import panel as pn
from bokeh.models import ColumnDataSource,LinearColorMapper,Span
from bokeh.palettes import RdBu11
from shared.style import template,plot
from acoustic_waves.model import Parameters,full_fields,noisy_receivers,PRESETS

pn.extension()

def create_app():
    preset=pn.widgets.Select(name='Demonstration case',options=list(PRESETS),value='Shallow, small anomaly')
    noise=pn.widgets.FloatSlider(name='Receiver noise RMS (% reference)',start=0,end=20,step=.1,value=0)
    long=pn.widgets.IntSlider(name='Long wavelength (m)',start=60,end=240,step=10,value=240)
    short=pn.widgets.IntSlider(name='Short wavelength (m)',start=60,end=240,step=10,value=60)
    depth=pn.widgets.IntSlider(name='Anomaly center depth (m)',start=100,end=450,step=10,value=100)
    velocity=pn.widgets.IntSlider(name="Anomaly velocity (m/s)",start=2000,end=4500,step=100,value=3600)
    radius=pn.widgets.IntSlider(name='Anomaly radius (m)',start=20,end=90,step=5,value=20)
    eta=pn.widgets.IntSlider(name='Viscous attenuation η (m²/s)',start=0,end=3000,step=100,value=0)
    show_times=pn.widgets.Checkbox(name='Show reflection travel-time curves',value=True)
    gain=pn.widgets.DiscreteSlider(name='Display gain (both columns)',options=[1,2,5,10,20,50,100,200,500,1000,2000,5000,10000,20000,50000,100000],value=20)
    run=pn.widgets.Button(name='Run simulation',button_type='primary')
    reset=pn.widgets.Button(name='Reset parameters')
    player=pn.widgets.Player(name='Wavefield animation',start=0,end=1,value=0,interval=70,loop_policy='loop',disabled=True)
    status=pn.pane.Markdown('Choose parameters and click **Run simulation**. Two finite-difference runs compare the complete wavefields at two wavelengths. Allow time for computation.')
    clock=pn.pane.Markdown('Simulation time: —')
    ds=[];gs=[];maps=[];gmap=[];waves=[];gathers=[];spans=[];circles=[];reflections=[];reflection_lines=[]
    for label in ['Long wavelength','Short wavelength']:
        mapper=LinearColorMapper(palette=list(reversed(RdBu11)),low=-1,high=1)
        gm=LinearColorMapper(palette=list(reversed(RdBu11)),low=-1,high=1)
        src=ColumnDataSource(dict(image=[np.zeros((131,201))]));gsrc=ColumnDataSource(dict(image=[np.zeros((100,41))]))
        w=plot(label+' · 2-D wavefield','Distance (m)','Depth (m)',height=340)
        w.x_range.start=0;w.x_range.end=1000;w.y_range.start=650;w.y_range.end=0
        w.image(source=src,image='image',x=0,y=0,dw=1000,dh=650,color_mapper=mapper)
        circ=ColumnDataSource(dict(x=[500],z=[280],diameter=[90]))
        w.ellipse(x='x',y='z',width='diameter',height='diameter',source=circ,fill_alpha=0,line_color='#111111',line_dash='dashed',line_width=2)
        w.scatter(x=[500],y=[30],marker='star',size=15,color='#ffbf00')
        w.scatter(x=list(np.linspace(100,900,41)),y=[30]*41,marker='inverted_triangle',size=5,color='#111111')
        g=plot(label+' · receiver record','Receiver position (m)','Time (s)',height=280)
        g.y_range.start=.65;g.y_range.end=0
        g.image(source=gsrc,image='image',x=90,y=0,dw=820,dh=.65,color_mapper=gm)
        reflection=ColumnDataSource(dict(x=[],time=[]),name='reflection_'+str(len(reflections)))
        reflection_line=g.line('x','time',source=reflection,line_color='#138b45',line_dash='dashed',line_width=2,legend_label='Predicted boundary reflection')
        g.legend.location='bottom_left';g.legend.click_policy='none'
        reflections.append(reflection);reflection_lines.append(reflection_line)
        line=Span(location=0,dimension='width',line_color='#ffbf00',line_width=2);g.add_layout(line)
        ds.append(src);gs.append(gsrc);maps.append(mapper);gmap.append(gm);waves.append(w);gathers.append(g);spans.append(line);circles.append(circ)
    def toggle_times(event):
        for line,g in zip(reflection_lines,gathers):
            line.visible=event.new
            g.legend.visible=event.new
    show_times.param.watch(toggle_times,'value')
    state={'results':None,'parameters':None,'busy':False}
    def draw(event=None):
        rr=state['results']
        if rr is None:return
        observed,rms=noisy_receivers(rr,noise.value)
        # One fixed global scale across both frequencies AND all frames; never per-frame normalization.
        scale=max(float(np.max(np.abs(r['frames']))) for r in rr)/gain.value or 1.
        gscale=max(float(np.max(np.abs(r['gather']))) for r in rr)/gain.value or 1.
        for i,r in enumerate(rr):
            j=min(player.value,len(r['frames'])-1);ds[i].data={'image':[r['frames'][j]]}
            gs[i].data={'image':[observed[i]]}
            maps[i].low=-scale;maps[i].high=scale;gmap[i].low=-gscale;gmap[i].high=gscale
            spans[i].location=float(r['frame_times'][j])
        clock.object=f"Simulation time: **{rr[0]['frame_times'][min(player.value,len(rr[0]['frames'])-1)]:.3f} s** · Full wavefield; receiver noise RMS {rms:.3g}. Color scales are shared between columns and fixed through time; wavefield and receiver panels use separate scales."
    def changed(event=None):
        if state['results'] is not None:status.object='**Parameters changed. Click Run simulation to update.** Displayed results retain their previous parameters.'
    for widget in [long,short,depth,radius,eta,velocity]:widget.param.watch(changed,'value')
    def calculate(event=None):
        if state['busy']:return
        state['busy']=True;run.disabled=True;player.value=0;player.disabled=True
        try:
            p=Parameters(wavelength_long=long.value,wavelength_short=short.value,depth=depth.value,radius=radius.value,viscosity=eta.value,contrast=velocity.value/3000-1)
            rr=full_fields(p);state['results']=rr;state['parameters']=p
            for i,r in enumerate(rr):
                waves[i].title.text=f"λ = {3000/r['frequency']:.0f} m · f = {r['frequency']:.1f} Hz"
                reflections[i].data=dict(x=r['receivers'],time=r['reflection_time'])
                circles[i].data=dict(x=[500],z=[p.depth],diameter=[2*p.radius])
            player.end=len(rr[0]['frames'])-1;player.disabled=False;draw()
            status.object=f"**Simulation ready.** Background 3000 m/s; anomaly {3000*(1+p.contrast):.0f} m/s; depth {p.depth:g} m; radius {p.radius:g} m; η={p.viscosity:g} m²/s. Sources peak at 0.120 s with equal squared time integrals. Use Play or scrub time. Noise and display gain update immediately."
        except Exception as exc:status.object=f'**Simulation could not run:** {exc}'
        finally:state['busy']=False;run.disabled=False
    run.on_click(calculate)
    def restore(event=None):
        p=PRESETS[preset.value]
        long.value=int(p.wavelength_long);short.value=int(p.wavelength_short);depth.value=int(p.depth)
        radius.value=int(p.radius);eta.value=int(p.viscosity);velocity.value=3600
        noise.value=0 if p.viscosity==0 else 1
        gain.value=20 if p.viscosity==0 else 100
    reset.on_click(restore)
    preset.param.watch(restore,'value')
    player.param.watch(draw,'value');noise.param.watch(draw,'value');gain.param.watch(draw,'value')
    def download():
        if state['results'] is None:return io.BytesIO(b'Run a simulation first.\n')
        r=state['results'];out=io.StringIO();observed,_=noisy_receivers(r,noise.value);arr=np.column_stack([r[0]['time'],*observed])
        labels=['time_s']+[f'{kind}_{int(x)}m' for kind in ['long_full_with_noise','short_full_with_noise'] for x in r[0]['receivers']]
        np.savetxt(out,arr,delimiter=',',header=','.join(labels),comments='');return io.BytesIO(out.getvalue().encode())
    notes=pn.Accordion(('How to interpret this experiment',pn.pane.Markdown('''### Predict → run → explain
1. **Shallow, small anomaly:** run with no attenuation or noise. Compare the reflected event near the center receivers with the direct arrival. The 50 Hz pulse separates the events more clearly; the 12.5 Hz pulse overlaps them.
2. **Deep, large anomaly:** run with viscous attenuation. The longer path weakens the high-frequency reflection much more than the low-frequency reflection.
3. Increase receiver noise from 0 to 1% (or higher). The same absolute noise RMS is added to both records: which reflection remains visible? Noise is a percentage of the largest clean amplitude at 200 m source offset across both experiments. It is independent Gaussian measurement noise with a fixed seed; the wavefield panels remain noise-free.
4. Change geometry or attenuation, then click Run. Noise and gain update without rerunning. Scales are shared between wavelengths; gain clips strong direct arrivals to reveal weaker events.

**Resolution is not detection.** A small circle can scatter energy without its shape being resolved. These are forward wavefields, not an inversion or a reconstructed image. Shorter wavelengths provide finer spatial variation, but damping and geometry affect visibility.

The star is the source; triangles are 41 pressure receivers at 30 m depth. A circular velocity inclusion sits in a homogeneous background. The top edge is absorbing, not a traction-free Earth surface. No surface waves, S waves, or density contrasts are modeled. Receiver noise is added after propagation.
''')),
      ('Model and essential Python',pn.pane.Markdown('''The model solves **p_tt = c² ∇²p + η ∇²p_t + s**, with an additional damping sponge outside the displayed domain. η is a deliberately simple viscous-loss model, not calibrated constant-Q rock attenuation. For weak damping, amplitude decays approximately as exp(−αr), where **α ≈ η(2πf)²/(2c³)**. Higher frequencies therefore lose more amplitude in this chosen model.

The 2-D finite-difference grid has 5 m cells, at least 12 points per shortest background wavelength. Adaptive stable time steps resolve wave propagation and viscous diffusion. There is a 100 m absorbing border on every side; small residual reflections are possible. Source pulses have equal time-integrated squared amplitude, not guaranteed equal radiated energy in a damped heterogeneous medium. Both Ricker wavelets peak at 0.120 s, independent of frequency. Use **Show reflection travel-time curves** to hide or show the guides without rerunning. The green dashed curve minimizes the source–circle–receiver path in the 3000 m/s background and includes this source delay. It is a geometric reflection-time guide; finite wavelength, damping and numerical dispersion can shift waveform peaks. Anomaly velocity changes reflection strength and polarity, but not this exterior ray path. At 3000 m/s there is no anomaly reflection. Display gain extends to 100,000× to reveal weak reflected signals; high gain also amplifies numerical residuals and clips strong arrivals.

```python
from acoustic_waves.model import PRESETS, full_fields
results = full_fields(PRESETS["Shallow, small anomaly"])
r = results[0]
plt.imshow(r['frames'][40], extent=[0,1000,650,0])
plt.xlabel('Distance (m)'); plt.ylabel('Depth (m)')
```
''')),active=[])
    return template('Wavelength, attenuation & resolution',[
        pn.pane.Markdown('# How do wavelength and attenuation change what we can see?\nA 2-D acoustic experiment with a buried circular velocity anomaly.'),status,
        pn.Row(gain,noise),show_times,pn.Row(*waves),pn.Row(player,clock),pn.Row(*gathers),
        pn.widgets.FileDownload(callback=download,filename='acoustic_receivers.csv',label='Download receiver waveforms (CSV)'),notes],
        [pn.pane.Markdown('## Earth and source'),preset,long,short,depth,radius,velocity,eta,run,reset,
         pn.pane.Markdown('**Fixed:** 1000 × 650 m view; background 3000 m/s; aligned Ricker peak at 0.120 s.\n\nChange controls, then run. Calculations run on your device in the browser edition.')])
