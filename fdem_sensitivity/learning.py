NOTES = """
### Which coil pair sees more of the basement?

1. **Start with a homogeneous Earth.** Choose an experiment and press Load experiment.
   With noise off, move the boundary. Why do all six readings stay the same?
2. **Load the conductive basement.** Compare HCP (horizontal coils, vertical dipoles)
   with VCP (vertical coils, horizontal dipoles). At the same spacing, which gives
   the larger reading? Predict what will happen with a thin conductive cover.
3. **Change spacing.** The highlighted bar identifies the selected reading.
   The two curves below the bars use that spacing. Their thick line shows the selected
   orientation. Read the basement weight where the dashed interface meets the
   cumulative curve. The weight includes all depths below that interface.
4. **Recover two conductivities.** Load the conductive basement, turn on Compare a
   trial model and set its thickness to 12 m. Leave Keep trial thickness fixed checked.
   Fit all six readings. Repeat with a thickness of 20 m. Which fits better?
5. **Challenge.** Hide the Earth and match the readings. Uncheck the fixed-thickness
   option to search depths from 1 to 60 m in 0.1 m steps. Reveal the Earth to check
   your estimate. If both layers have the same conductivity, can you determine the depth?

### From layer weights to a reading

Let s be coil spacing, z depth and u = z/s. R is the fraction of weight below z.
The sensitivity per meter is −dR/dz. Its area over a layer gives that layer’s weight.

- HCP · R = 1 / √(1 + 4u²)
- VCP · R = √(1 + 4u²) − 2u

For top thickness h, each reading is **σₐ = [1 − R(h)] σ₁ + R(h) σ₂**.
The six pairs of weights form a matrix with six rows and two columns. At a fixed h,
least squares finds the two conductivities that best reproduce the readings,
within 1–10 mS/m. Without added noise all six readings have equal weight. With noise,
the fit weights each residual by its inverse uncertainty. The displayed RMS difference
is always in mS/m.

### Why is frequency paired with spacing?

The [EM34-3](https://geonics.com/html/em34-3.html) uses 6,400 Hz at 10 m,
1,600 Hz at 20 m and 400 Hz at 40 m. Doubling spacing and dividing frequency
by four keeps s√f constant, so the induction number stays the same in uniform ground.
The ideal LIN weights depend on z/s and coil orientation. The model assumes coils
at ground level and two flat, nonmagnetic layers. More conductive ground can make
the LIN approximation less accurate in the field.

### Reproduce one reading in Python

```python
from math import sqrt

s, h = 20, 12  # meters
top, basement = 2, 9  # mS/m
R = 1 / sqrt(1 + 4 * (h / s)**2)  # HCP
print((1 - R) * top + R * basement)  # 6.48 mS/m
```

Noise is independent and Gaussian with a minimum uncertainty of 0.1% of the
largest clean reading. At zero noise this floor applies only to the fit.
Challenge exports omit the hidden model and its clean readings until you reveal it.
"""
