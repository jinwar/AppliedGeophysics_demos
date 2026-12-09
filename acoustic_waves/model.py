"""2-D constant-density acoustic equation with Kelvin–Voigt damping.

p_tt = c(x,z)^2 Laplacian(p) + eta Laplacian(p_t) - 2 sigma p_t + s.
eta is spatially uniform; sigma is zero inside the view and positive only in
an exterior sponge. This is frequency-dependent viscous loss, not constant Q.
"""
from dataclasses import dataclass, asdict

SOURCE_PEAK_TIME = .12
import numpy as np

@dataclass(frozen=True)
class Parameters:
    wavelength_long: float = 180.
    wavelength_short: float = 60.
    depth: float = 280.
    radius: float = 45.
    viscosity: float = 1800.
    contrast: float = .20
    dx: float = 5.
    duration: float = .65

def validate(p):
    if not (60 <= p.wavelength_short <= p.wavelength_long <= 240):
        raise ValueError('Wavelengths must satisfy 60 ≤ short ≤ long ≤ 240 m.')
    if not (100 <= p.depth <= 450 and 20 <= p.radius <= 90):
        raise ValueError('Depth 100–450 m and radius 20–90 m are supported.')
    if p.depth-p.radius < 40:
        raise ValueError('Keep the circle at least 40 m below the surface.')
    if not (0 <= p.viscosity <= 3000 and 2000 <= 3000*(1+p.contrast) <= 4500):
        raise ValueError('Viscosity 0–3000 m²/s; anomaly velocity 2000–4500 m/s.')
    if not (2.5 <= p.dx <= 5 and .2 <= p.duration <= 1):
        raise ValueError('Grid spacing 2.5–5 m; duration 0.2–1 s.')

def laplacian(a, dx):
    out=np.zeros_like(a)
    out[1:-1,1:-1]=(a[2:,1:-1]+a[:-2,1:-1]+a[1:-1,2:]+a[1:-1,:-2]-4*a[1:-1,1:-1])/(dx*dx)
    return out

def simulate(p=Parameters(), wavelength=None, anomaly=True):
    validate(p)
    wavelength=p.wavelength_long if wavelength is None else wavelength
    if not 60 <= wavelength <= 240: raise ValueError('Unsupported wavelength.')
    c0=3000.; f=c0/wavelength; dx=p.dx
    pad=int(round(100/dx)); nx=int(round(1000/dx))+1; nz=int(round(650/dx))+1
    x=(np.arange(nx+2*pad)-pad)*dx; z=(np.arange(nz+2*pad)-pad)*dx
    xx,zz=np.meshgrid(x,z)
    c=np.full(xx.shape,c0,np.float32)
    if anomaly: c[(xx-500)**2+(zz-p.depth)**2<=p.radius**2]*=1+p.contrast
    # Conservative bound for the explicit wave + viscous diffusion terms.
    dt=.35*min(dx/(c0*max(1,1+p.contrast)*np.sqrt(2)), dx*dx/(4*max(p.viscosity,1e-9)))
    nt=int(np.ceil(p.duration/dt))+1; dt=p.duration/(nt-1); t=np.arange(nt)*dt
    q=(np.pi*f*(t-SOURCE_PEAK_TIME))**2; source=(1-2*q)*np.exp(-q)
    source/=np.sqrt(np.sum(source**2)*dt) # equal squared source-time integral
    # Smooth damping beyond ALL four edges: no free surface and no S waves.
    dist=np.maximum.reduce([-xx,xx-1000,-zz,zz-650,np.zeros_like(xx)])
    sigma=(100*(dist/100)**2).astype(np.float32)
    rx=np.linspace(100,900,41); rxi=np.rint(rx/dx).astype(int)+pad; rz=int(round(30/dx))+pad
    sx=int(round(500/dx))+pad; sz=rz
    prev=np.zeros_like(c); cur=prev.copy(); prevlap=prev.copy()
    gather=np.zeros((nt,len(rx)),np.float32); frames=[]; times=[]
    stride=max(1,int(round(.005/dt)))
    for it in range(nt):
        gather[it]=cur[rz,rxi]
        if it%stride==0:
            frames.append(cur[pad:pad+nz,pad:pad+nx].copy());times.append(t[it])
        lap=laplacian(cur,dx)
        nxt=(2*cur-(1-sigma*dt)*prev+dt*dt*c*c*lap+p.viscosity*dt*(lap-prevlap))/(1+sigma*dt)
        nxt[sz,sx]+=dt*dt*source[it]*1e8/(dx*dx)
        nxt[[0,-1],:]=0; nxt[:,[0,-1]]=0
        prev,cur=cur,nxt; prevlap=lap
    return dict(frames=np.array(frames),frame_times=np.array(times),gather=gather,
                time=t,receivers=rx,reflection_time=reflection_times(p,rx),source_peak_time=SOURCE_PEAK_TIME,frequency=f,dt=dt,source=source,parameters=asdict(p))

def compare(p=Parameters()):
    """Total and background computed on identical grids/timesteps for subtraction."""
    results=[]
    for wavelength in [p.wavelength_long,p.wavelength_short]:
        total=simulate(p,wavelength,True)
        # Keep stability timestep identical even with no velocity anomaly.
        background=simulate(p,wavelength,False)
        # simulate uses same max speed bound regardless of anomaly (see below).
        total['scattered_frames']=total['frames']-background['frames']
        total['scattered_gather']=total['gather']-background['gather']
        results.append(total)
    return results


def reflection_times(p, receivers):
    """Earliest specular reflection at the circle; straight rays in background.

    Minimize source-boundary-receiver path length on the upper semicircle.
    Includes the common Ricker peak delay. This kinematic guide is not a
    prediction of the peak of a finite-bandwidth, attenuated scattered pulse.
    """
    theta = np.linspace(-np.pi/2, np.pi/2, 8193)
    bx = 500 + p.radius*np.sin(theta)
    bz = p.depth - p.radius*np.cos(theta)
    source_leg = np.hypot(bx-500, bz-30)
    receiver_leg = np.hypot(bx[:,None]-np.asarray(receivers), bz[:,None]-30)
    return SOURCE_PEAK_TIME + np.min(source_leg[:,None]+receiver_leg, axis=0)/3000


PRESETS = {
    'Shallow, small anomaly': Parameters(wavelength_long=240, depth=200, radius=20, viscosity=500),
    'Deep, large anomaly': Parameters(wavelength_long=240, depth=450, radius=90, viscosity=3000),
}

def full_fields(p):
    """Two complete wavefields, with no reference subtraction."""
    return [simulate(p, w) for w in (p.wavelength_long, p.wavelength_short)]

def noisy_receivers(results, percent, seed=319):
    """Fixed Gaussian receiver noise; common RMS relative to clean traces at 200 m offset.

    Noise is independent between experiments; identical seeds make the slider
    reproducible. The common reference and clean fields never depend on noise.
    """
    if not 0 <= percent <= 20:
        raise ValueError('Noise must be between 0 and 20 percent.')
    reference = max(float(np.abs(r['gather'][:, np.isclose(np.abs(r['receivers']-500), 200)]).max()) for r in results)
    rms = reference * percent / 100
    rng = np.random.default_rng(seed)
    return [r['gather'] + rms*rng.standard_normal(r['gather'].shape) for r in results], rms
