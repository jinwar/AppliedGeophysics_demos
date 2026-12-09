"""Shared Panel app for a Python server or a Pyodide worker."""
import io
import numpy as np
import panel as pn
from bokeh.models import ColumnDataSource,LinearColorMapper,Span
from bokeh.palettes import RdBu11
from shared.style import template,plot
from acoustic_waves.model import Parameters,compare

pn.extension()

def create_app():
    long=pn.widgets.IntSlider(name='Long wavelength (m)',start=60,end=240,step=10,value=180)
    short=pn.widgets.IntSlider(name='Short wavelength (m)',start=60,end=240,step=10,value=60)
    depth=pn.widgets.IntSlider(name='Anomaly center depth (m)',start=100,end=450,step=10,value=280)
    velocity=pn.widgets.IntSlider(name="Anomaly velocity (m/s)",start=2000,end=4500,step=100,value=3600)
    radius=pn.widgets.IntSlider(name='Anomaly radius (m)',start=20,end=90,step=5,value=45)
    eta=pn.widgets.IntSlider(name='Viscous attenuation η (m²/s)',start=0,end=3000,step=100,value=1800)
    mode=pn.widgets.RadioButtonGroup(name='Displayed field',options=['Total field','Scattered field'],value='Scattered field')
    gain=pn.widgets.DiscreteSlider(name='Display gain (both columns)',options=[1,2,5,10,20,50,100,200,500,1000,2000,5000,10000,20000,50000,100000],value=1)
    run=pn.widgets.Button(name='Run simulation',button_type='primary')
    reset=pn.widgets.Button(name='Reset parameters')
    player=pn.widgets.Player(name='Wavefield animation',start=0,end=1,value=0,interval=70,loop_policy='loop',disabled=True)
    status=pn.pane.Markdown('Choose parameters and click **Run simulation**. Four finite-difference runs compare two wavelengths with and without the anomaly. Allow time for computation.')
    clock=pn.pane.Markdown('Simulation time: —')
    ds=[];gs=[];maps=[];gmap=[];waves=[];gathers=[];spans=[];circles=[];reflections=[]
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
        g.line('x','time',source=reflection,line_color='#138b45',line_dash='dashed',line_width=2,legend_label='Predicted boundary reflection')
        g.legend.location='bottom_left';g.legend.click_policy='hide'
        reflections.append(reflection)
        line=Span(location=0,dimension='width',line_color='#ffbf00',line_width=2);g.add_layout(line)
        ds.append(src);gs.append(gsrc);maps.append(mapper);gmap.append(gm);waves.append(w);gathers.append(g);spans.append(line);circles.append(circ)
    state={'results':None,'parameters':None,'busy':False}
    def draw(event=None):
        rr=state['results']
        if rr is None:return
        key='scattered_' if mode.value=='Scattered field' else ''
        # One fixed global scale across both frequencies AND all frames; never per-frame normalization.
        scale=max(float(np.max(np.abs(r[key+'frames']))) for r in rr)/gain.value or 1.
        gscale=max(float(np.max(np.abs(r[key+'gather']))) for r in rr)/gain.value or 1.
        for i,r in enumerate(rr):
            j=min(player.value,len(r['frames'])-1);ds[i].data={'image':[r[key+'frames'][j]]}
            gs[i].data={'image':[r[key+'gather']]}
            maps[i].low=-scale;maps[i].high=scale;gmap[i].low=-gscale;gmap[i].high=gscale
            spans[i].location=float(r['frame_times'][j])
        clock.object=f"Simulation time: **{rr[0]['frame_times'][min(player.value,len(rr[0]['frames'])-1)]:.3f} s** · {mode.value}. Color scales are shared between columns and fixed through time; wavefield and receiver panels use separate scales."
    def changed(event=None):
        if state['results'] is not None:status.object='**Parameters changed. Click Run simulation to update.** Displayed results retain their previous parameters.'
    for widget in [long,short,depth,radius,eta,velocity]:widget.param.watch(changed,'value')
    def calculate(event=None):
        if state['busy']:return
        state['busy']=True;run.disabled=True;player.value=0;player.disabled=True
        try:
            p=Parameters(wavelength_long=long.value,wavelength_short=short.value,depth=depth.value,radius=radius.value,viscosity=eta.value,contrast=velocity.value/3000-1)
            rr=compare(p);state['results']=rr;state['parameters']=p
            for i,r in enumerate(rr):
                waves[i].title.text=f"λ = {3000/r['frequency']:.0f} m · f = {r['frequency']:.1f} Hz"
                reflections[i].data=dict(x=r['receivers'],time=r['reflection_time'])
                circles[i].data=dict(x=[500],z=[p.depth],diameter=[2*p.radius])
            player.end=len(rr[0]['frames'])-1;player.disabled=False;gain.value=1;draw()
            peaks=[float(np.max(np.abs(q['scattered_gather']))) for q in rr]
            status.object=f"**Simulation ready.** Background 3000 m/s; circular anomaly {3000*(1+p.contrast):.0f} m/s. Ricker peaks aligned at 0.120 s. Center {p.depth:g} m, radius {p.radius:g} m, η={p.viscosity:g} m²/s. Peak scattered receiver amplitudes (arbitrary units): long {peaks[0]:.4f}, short {peaks[1]:.4f}. Use Play or scrub time. Run again at η=0 to isolate attenuation; color scales reset between runs, so compare these numerical amplitudes across runs."
        except Exception as exc:status.object=f'**Simulation could not run:** {exc}'
        finally:state['busy']=False;run.disabled=False
    run.on_click(calculate)
    def restore(event):
        long.value=180;short.value=60;depth.value=280;radius.value=45;eta.value=1800;velocity.value=3600
    reset.on_click(restore)
    player.param.watch(draw,'value');mode.param.watch(draw,'value');gain.param.watch(draw,'value')
    def download():
        if state['results'] is None:return io.BytesIO(b'Run a simulation first.\n')
        r=state['results'];out=io.StringIO();arr=np.column_stack([r[0]['time'],r[0]['gather'],r[1]['gather'],r[0]['scattered_gather'],r[1]['scattered_gather']])
        labels=['time_s']+[f'{kind}_{int(x)}m' for kind in ['long_total','short_total','long_scattered','short_scattered'] for x in r[0]['receivers']]
        np.savetxt(out,arr,delimiter=',',header=','.join(labels),comments='');return io.BytesIO(out.getvalue().encode())
    notes=pn.Accordion(('How to interpret this experiment',pn.pane.Markdown('''### Predict → run → explain
1. Keep radius and depth fixed; compare 180 m and 60 m wavelengths.
2. Set η = 0, then 1800. Compare the same event and display gain.
3. Change anomaly radius and depth separately. Does a weaker response mean no anomaly?
4. Switch between Total and Scattered. The latter subtracts a known homogeneous reference, available only because this is synthetic.

**Resolution is not detection.** A small circle can scatter energy without its shape being resolved. These are forward wavefields, not an inversion or a reconstructed image. Shorter wavelengths provide finer spatial variation, but damping and geometry affect visibility.

The star is the source; triangles are 41 pressure receivers at 30 m depth. A circular velocity inclusion sits in a homogeneous background. The top edge is absorbing, not a traction-free Earth surface. No surface waves, S waves, density contrasts, or instrument noise are modeled.
''')),
      ('Model and essential Python',pn.pane.Markdown('''The model solves **p_tt = c² ∇²p + η ∇²p_t + s**, with an additional damping sponge outside the displayed domain. η is a deliberately simple viscous-loss model, not calibrated constant-Q rock attenuation. For weak damping, amplitude decays approximately as exp(−αr), where **α ≈ η(2πf)²/(2c³)**. Higher frequencies therefore lose more amplitude in this chosen model.

The 2-D finite-difference grid has 5 m cells, at least 12 points per shortest background wavelength. Adaptive stable time steps resolve wave propagation and viscous diffusion. There is a 100 m absorbing border on every side; small residual reflections are possible. Source pulses have equal time-integrated squared amplitude, not guaranteed equal radiated energy in a damped heterogeneous medium. Both Ricker wavelets peak at 0.120 s, independent of frequency. The green dashed curve minimizes the source–circle–receiver path in the 3000 m/s background and includes this source delay. It is a geometric reflection-time guide; finite wavelength, damping and numerical dispersion can shift waveform peaks. Anomaly velocity changes reflection strength and polarity, but not this exterior ray path. At 3000 m/s there is no anomaly reflection. Display gain extends to 100,000× to reveal weak reflected signals; high gain also amplifies numerical residuals and clips strong arrivals.

```python
from acoustic_waves.model import Parameters, compare
results = compare(Parameters(depth=280, radius=45))
r = results[0]
plt.imshow(r['scattered_frames'][40], extent=[0,1000,650,0])
plt.xlabel('Distance (m)'); plt.ylabel('Depth (m)')
```
''')),active=[])
    return template('Wavelength, attenuation & resolution',[
        pn.pane.Markdown('# How do wavelength and attenuation change what we can see?\nA 2-D acoustic experiment with a buried circular velocity anomaly.'),status,
        pn.Row(mode,gain),pn.Row(*waves),pn.Row(player,clock),pn.Row(*gathers),
        pn.widgets.FileDownload(callback=download,filename='acoustic_receivers.csv',label='Download receiver waveforms (CSV)'),notes],
        [pn.pane.Markdown('## Earth and source'),long,short,depth,radius,velocity,eta,run,reset,
         pn.pane.Markdown('**Fixed:** 1000 × 650 m view; background 3000 m/s; aligned Ricker peak at 0.120 s.\n\nChange controls, then run. Calculations run on your device in the browser edition.')])
