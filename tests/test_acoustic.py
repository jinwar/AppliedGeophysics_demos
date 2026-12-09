from dataclasses import replace
import numpy as np
import pytest
from acoustic_waves.model import Parameters,simulate,compare,reflection_times,SOURCE_PEAK_TIME


def test_homogeneous_arrivals_and_symmetry():
    r=simulate(Parameters(viscosity=0,contrast=0,duration=.3),60)
    # Receiver 200 m from source; outgoing pulse peaks near t0 + distance/c.
    j=30; peak=r['time'][np.argmax(abs(r['gather'][:,j]))]
    assert abs(peak-(SOURCE_PEAK_TIME+200/3000)) < .008
    np.testing.assert_allclose(r['gather'][:,10],r['gather'][:,30],rtol=1e-4,atol=1e-5)
    assert np.isfinite(r['frames']).all()


def test_zero_contrast_and_source_normalization():
    rr=compare(Parameters(contrast=0,duration=.3))
    for r in rr:
        assert np.max(abs(r['scattered_frames'])) == 0
        assert np.max(abs(r['scattered_gather'])) == 0
        assert np.sum(r['source']**2)*r['dt'] == pytest.approx(1)


def test_frequency_dependent_attenuation_and_scatter():
    p=Parameters(duration=.35)
    ratios=[]
    for wavelength in [180,60]:
        lossless=simulate(replace(p,viscosity=0),wavelength,False)
        damped=simulate(p,wavelength,False)
        ratios.append(np.max(abs(damped['gather'][:,40]))/np.max(abs(lossless['gather'][:,40])))
    assert 0 < ratios[1] < ratios[0] < 1
    r=compare(p)
    assert all(np.max(abs(a['scattered_gather']))>0 for a in r)


def test_grid_refinement_arrival():
    p=Parameters(contrast=0,viscosity=0,duration=.2)
    a=simulate(p,60);b=simulate(replace(p,dx=2.5),60)
    ta=a['time'][np.argmax(abs(a['gather'][:,30]))];tb=b['time'][np.argmax(abs(b['gather'][:,30]))]
    assert abs(ta-tb)<.003


def test_invalid_geometry():
    with pytest.raises(ValueError):simulate(Parameters(depth=100,radius=90))
    with pytest.raises(ValueError):simulate(Parameters(wavelength_short=200,wavelength_long=100))


def test_aligned_ricker_peaks_and_reflection_geometry():
    p=Parameters(duration=.3)
    for wavelength in (60,240):
        r=simulate(p,wavelength)
        assert abs(r['time'][np.argmax(r['source'])]-SOURCE_PEAK_TIME) <= r['dt']/2
    rx=np.array([100,500,900])
    tt=reflection_times(p,rx)
    assert tt[1] == pytest.approx(SOURCE_PEAK_TIME+2*(p.depth-p.radius-30)/3000)
    assert tt[0] == pytest.approx(tt[2])
    assert tt[0] > tt[1]
    np.testing.assert_allclose(tt,reflection_times(replace(p,contrast=-.2),rx))


def test_slow_and_fast_anomaly_stability():
    for contrast in (-1/3,.5):
        r=simulate(Parameters(contrast=contrast,duration=.3),60)
        assert np.isfinite(r['frames']).all()
        assert np.max(abs(r['frames'])) < 1e5


def test_receiver_noise_common_rms_and_reproducibility():
    from acoustic_waves.model import noisy_receivers
    rx=np.array([300.,500.,700.])
    rr=[dict(receivers=rx,gather=np.full((10000,3),a)) for a in (2.,1.)]
    zero,rms=noisy_receivers(rr,0)
    assert rms==0
    np.testing.assert_array_equal(zero[0],rr[0]['gather'])
    noisy,rms=noisy_receivers(rr,5)
    again,_=noisy_receivers(rr,5)
    assert rms==pytest.approx(.1)
    for i in range(2):
        np.testing.assert_array_equal(noisy[i],again[i])
        assert np.std(noisy[i]-rr[i]['gather'])==pytest.approx(rms,rel=.02)
    assert not np.array_equal(noisy[0]-2,noisy[1]-1)
    np.testing.assert_array_equal(rr[0]['gather'],2)
