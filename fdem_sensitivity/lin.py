"""Ideal EM34-3 survey. Conductivities are in S/m internally, mS/m on screen."""
import numpy as np
from shared.em_model import Earth
from .model import ORIENTATIONS, cumulative

PAIRS = {10: 6400, 20: 1600, 40: 400}
CHANNELS = tuple((s, o) for s in PAIRS for o in ORIENTATIONS)
CASES = {
    'Conductive basement': Earth(.002, .009, 12),
    'Resistive basement': Earth(.009, .002, 12),
    'Homogeneous earth': Earth(.005, .005, 12),
    'Thin conductive cover': Earth(.009, .002, 3),
}
START = Earth(.004, .006, 20)
MAX_MS = 10
MAX_DEPTH = 60


def weights(h):
    """Layer fractions in survey order. R(h) includes the entire lower half-space."""
    lower = np.array([cumulative(h, s, o) for s, o in CHANNELS])
    return np.column_stack((1 - lower, lower))


def readings(earth):
    earth.validate()
    return weights(earth.thickness) @ (1000 * np.array([earth.sigma1, earth.sigma2]))


def fit(measured, uncertainty, fixed_depth=None):
    """Solve for both conductivities at each candidate depth on a 0.1 m grid."""
    depths = (np.array([fixed_depth]) if fixed_depth is not None else
              np.arange(10, 10 * MAX_DEPTH + 1) / 10)
    # Evaluate all two-column weighted least-squares problems in one pass.
    a = np.stack([weights(h) for h in depths]) / uncertainty[None, :, None]
    b = measured / uncertainty
    at = a.transpose(0, 2, 1)
    sigmas = np.linalg.solve(at @ a, at @ b[:, None])[:, :, 0]
    costs = np.sum(((a @ sigmas[:, :, None])[:, :, 0] - b)**2, axis=1)
    costs[((sigmas < 1) | (sigmas > MAX_MS)).any(axis=1)] = np.inf
    # A constrained optimum is either interior or on one of the four edges.
    for i in (0, 1):
        j = 1 - i
        col = a[:, :, j]
        for end in (1., float(MAX_MS)):
            target = b - end * a[:, :, i]
            other = np.clip(np.sum(col * target, axis=1) / np.sum(col**2, axis=1), 1, MAX_MS)
            edge_cost = np.sum((col * other[:, None] - target)**2, axis=1)
            better = edge_cost < costs
            costs[better] = edge_cost[better]
            sigmas[better, i] = end
            sigmas[better, j] = other[better]
    best = int(np.argmin(costs))
    return Earth(*(sigmas[best] / 1000), float(depths[best]))
