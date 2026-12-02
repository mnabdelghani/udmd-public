"""Finite-event and Brownian--Poisson experiments.

The paper profile preserves the uploaded script's random draw order and
formulas. A reporting lag is never substituted for an exact left limit.
Matplotlib's default color cycle is used; figures are separate axes.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any
import csv
import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.special import gammaln, logsumexp
from scipy.stats import poisson
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

FloatArray = NDArray[np.float64]


def summary(x: ArrayLike) -> dict[str, float]:
    """Across-path sample mean, SD (ddof=1), and standard error of the mean."""
    values = np.asarray(x, dtype=float)
    if values.size < 2 or not np.isfinite(values).all():
        raise ValueError("summary requires at least two finite observations")
    sd = float(values.std(ddof=1))
    return {"mean": float(values.mean()), "sd": sd, "se": sd / np.sqrt(values.size)}


def savefig(fig: Any, out: Path, name: str) -> None:
    out.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    # Suppress PDF timestamps, not statistical variability or source provenance.
    fig.savefig(out / f"{name}.pdf", bbox_inches="tight",
                metadata={"CreationDate": None, "ModDate": None})
    fig.savefig(out / f"{name}.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        raise ValueError("Cannot write an empty table")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def finite_components(signals: ArrayLike, innovations: ArrayLike,
                      q0: float, q1: float) -> dict[str, FloatArray]:
    """Arrays at t-, t and t+; martingale arrays below use t+ endpoints."""
    sig = np.asarray(signals, dtype=float)
    eps = np.asarray(innovations, dtype=float)
    if sig.ndim != 2 or sig.shape != eps.shape or sig.shape[1] < 1:
        raise ValueError("signals and innovations must have equal nonempty 2-D shapes")
    if not np.isfinite(sig).all() or not np.isfinite(eps).all():
        raise ValueError("Nonfinite finite-event inputs")
    q = q0 + q1 * sig
    increments = q - eps
    if np.any(increments <= 0):
        raise ValueError("The lifted process must have strictly positive increments")
    cp = np.cumsum(increments, axis=1)
    prev = np.column_stack((np.zeros(sig.shape[0]), cp[:, :-1]))
    return {
        "lift": cp, "previous": prev, "decision": prev + q,
        "A": np.broadcast_to(q0 * np.arange(1, sig.shape[1] + 1)[None, :], sig.shape),
        "N": q1 * np.cumsum(sig, axis=1) - np.cumsum(eps, axis=1),
        "Aobs": np.cumsum(q, axis=1), "R": -np.cumsum(eps, axis=1),
    }


def finite_event(config: dict[str, Any], figures: Path, tables: Path) -> dict[str, Any]:
    seed, paths, m = (int(config[k]) for k in ("seed", "paths", "events"))
    q0, q1, a = (float(config[k]) for k in ("q0", "q1", "a"))
    if paths < 2 or m < 8 or a < 0 or q0 <= abs(q1) + max(a, 0.30):
        raise ValueError("Need paths>=2, events>=8, a>=0 and q0>|q1|+max(a,0.30)")
    rng = np.random.default_rng(seed)
    # Keep these two draws in this order to reproduce the uploaded experiment.
    sig = rng.choice([-1., 1.], size=(paths, m))
    unit = rng.uniform(-1, 1, size=(paths, m))
    eps = a * unit
    comp = finite_components(sig, eps, q0, q1)
    cp, prev, decision, A, N, Aobs, R = (comp[k] for k in
        ("lift", "previous", "decision", "A", "N", "Aobs", "R"))
    for lhs, rhs in ((cp, N + A), (cp, R + Aobs), (cp - decision, -eps)):
        np.testing.assert_allclose(lhs, rhs, rtol=1e-12, atol=1e-12)
    result: dict[str, Any] = {
        "seed": seed, "paths": paths, "events": m, "q0": q0, "q1": q1, "a": a,
        "terminal_lift": summary(cp[:, -1]),
        "terminal_canonical_A": summary(np.full(paths, q0 * m)),
        "terminal_canonical_N": summary(N[:, -1]),
        "terminal_optional_accumulation": summary(Aobs[:, -1]),
        "terminal_pure_right_information_R": summary(R[:, -1]),
        "negative_right_jump_fraction": float((eps > 0).mean()),
        "nonmonotone_path_fraction": float((eps > 0).any(axis=1).mean()),
        "mean_downward_right_variation_per_event": float(np.maximum(eps, 0).mean()),
        "max_canonical_identity_error": float(np.max(np.abs(cp - (N + A)))),
    }
    amplitudes = [0, .05, .10, .15, .20, .25, .30]
    rows = []
    for amp in amplitudes:
        e = amp * unit
        nc = q1 * np.cumsum(sig, axis=1) - np.cumsum(e, axis=1)
        rows.append({"a": amp, "negative_fraction": float((e > 0).mean()),
            "mean_downward": float(np.maximum(e, 0).mean()), "theory_downward": amp / 4,
            "canonical_N_terminal_sd": float(nc[:, -1].std(ddof=1)),
            "theory_N_terminal_sd": float(np.sqrt(m * (q1*q1 + amp*amp/3)))})
    result["amplitude_study"] = rows
    write_csv(tables / "finite_amplitude.csv", rows)
    write_csv(tables / "finite_terminal.csv", [
        {"quantity": name, **result[name]} for name in
        ("terminal_lift", "terminal_canonical_A", "terminal_canonical_N",
         "terminal_optional_accumulation", "terminal_pure_right_information_R")])

    k, show = 0, 8
    xx: list[int] = []
    values: dict[str, list[float]] = {key: [] for key in ["lift", "projection", "left", "spike"]}
    for j in range(show):
        pre, post, d = prev[k, j], cp[k, j], decision[k, j]
        xx += [3*j, 3*j+1, 3*j+2]
        values["lift"] += [pre, post, post]
        values["projection"] += [pre, d, post]
        values["left"] += [pre, pre, post]
        values["spike"] += [pre, d + .1*sig[k, j], post]
    fig, ax = plt.subplots(figsize=(8.2, 4.1))
    for key, label, ls in [("lift", r'$C^+$', '-'), ("projection", r'$D={}^o C^+$', '--'),
                           ("left", r'$C^{\rm pre}$', ':'), ("spike", r'$C^{\rm sp}$', '-.')]:
        ax.plot(xx, values[key], linestyle=ls, marker='.', label=label)
    ax.set_xticks([3*j+1 for j in range(show)], [str(j+1) for j in range(show)])
    ax.set_xlabel('Event number (each event displayed as t−, t, t+)')
    ax.set_ylabel('Cumulative residual'); ax.legend(ncol=2, fontsize=9); ax.grid(alpha=.25)
    savefig(fig, figures, 'udmd_section10_descents')
    write_csv(tables / "finite_path.csv", [{"display_index": x, **{key: vals[i] for key, vals in values.items()}}
                                              for i, x in enumerate(xx)])
    fig, ax = plt.subplots(figsize=(7.6, 3.9))
    ax.plot(amplitudes, [r['mean_downward'] for r in rows], marker='o', label='Monte Carlo')
    ax.plot(amplitudes, [r['theory_downward'] for r in rows], linestyle='--', label=r'Exact $a/4$')
    ax.set_xlabel('Right-information amplitude a'); ax.set_ylabel('Mean downward right variation per event')
    ax.legend(); ax.grid(alpha=.25)
    savefig(fig, figures, 'udmd_section10_downward_variation')
    fig, ax = plt.subplots(figsize=(7.6, 3.9))
    nn = q1 * np.cumsum(sig[k])
    ax.step(np.arange(m+1), np.r_[0, nn], where='post', label=fr'Canonical $N$ at $a=0$, $q_1={q1}$')
    ax.plot(np.arange(m+1), np.zeros(m+1), linestyle='--', label=r'Right-information $R=0$')
    ax.set_xlabel('Number of completed events'); ax.set_ylabel('Martingale component')
    ax.legend(fontsize=9); ax.grid(alpha=.25)
    savefig(fig, figures, 'udmd_section10_compatible')
    return result


def state_filter(ell: ArrayLike, t: float, u: float, rho: float = .5,
                 lam: float = 5., gamma: float = .25) -> FloatArray:
    """Poisson-truncated E[Y_T | W_t + gamma*N_u = ell], T>=t.

    Prior tail truncation is NOT a uniform posterior relative-error bound.
    The experiment separately checks an enlarged truncation on sampled states.
    """
    ell = np.asarray(ell, dtype=float)
    if ell.ndim != 1 or not np.isfinite(ell).all():
        raise ValueError("ell must be a finite one-dimensional array")
    if not np.isfinite([t, u, rho, lam, gamma]).all() or not (0 <= u <= t and lam >= 0 and abs(rho) <= 1):
        raise ValueError("Need finite parameters, 0<=u<=t, lambda>=0, |rho|<=1")
    if t == 0:
        return np.full_like(ell, 100., dtype=float)
    if u == 0 or lam == 0:
        return 100 * np.exp(rho*ell - .5*rho*rho*t)
    mu = lam*u
    kmax = max(16, int(poisson.ppf(1-1e-14, mu)) + 5)
    k = np.arange(kmax+1)
    lp = -mu + k*np.log(mu) - gammaln(k+1)
    w = ell[:, None] - gamma*k[None, :]
    den = lp[None, :] - w*w/(2*t)
    ans = 100*np.exp(-.5*rho*rho*t + logsumexp(den + rho*w, axis=1) - logsumexp(den, axis=1))
    if not np.isfinite(ans).all():
        raise ArithmeticError('Nonfinite state filter')
    return ans


def ensemble_hedge(v: ArrayLike, x: ArrayLike) -> FloatArray:
    """Unconditional ensemble regression; not an adapted replication strategy."""
    v, x = np.asarray(v, dtype=float), np.asarray(x, dtype=float)
    if v.ndim != 2 or v.shape != x.shape or min(v.shape) < 2:
        raise ValueError("v and x need equal 2-D shapes with >=2 paths and times")
    dv, dx = np.diff(v, axis=1), np.diff(x, axis=1)
    dv -= dv.mean(axis=0); dx -= dx.mean(axis=0)
    den = (dx*dx).sum(axis=0)
    if np.any(den <= 0):
        raise ValueError("Degenerate increment variance in ensemble regression")
    return (dv*dx).sum(axis=0) / den


def brownian_poisson(config: dict[str, Any], figures: Path, tables: Path) -> dict[str, Any]:
    seed, paths, steps = (int(config[k]) for k in ("seed", "paths", "steps"))
    lam, gamma, rho = (float(config[k]) for k in ("lambda", "gamma", "rho"))
    if paths < 8 or steps < 1000 or steps % 1000 or lam <= 0 or abs(rho) > 1:
        raise ValueError("Need paths>=8, steps a positive multiple of 1000, lambda>0, |rho|<=1")
    rng = np.random.default_rng(seed)
    T = 1.; dt = T/steps
    # Preserve original RNG order: all Brownian draws, all Poisson draws, then B_T.
    W = np.column_stack((np.zeros(paths), np.cumsum(rng.normal(0, np.sqrt(dt), (paths, steps)), axis=1)))
    counts = np.cumsum(rng.poisson(lam*dt, (paths, steps)), axis=1)
    if counts.max() > np.iinfo(np.int16).max:
        raise OverflowError("Poisson count exceeds int16 storage; change storage dtype")
    N = np.column_stack((np.zeros(paths, dtype=np.int16), counts.astype(np.int16)))
    del counts
    BT = rng.normal(0, 1, paths)
    YT = 100*np.exp(rho*W[:, -1] + np.sqrt(1-rho*rho)*BT - .5)
    drift = .5 + lam*np.expm1(gamma)
    stride = steps//100
    indices = np.arange(0, steps+1, stride)
    times = indices*dt
    current = np.empty((paths, len(indices)))
    lagged = np.empty_like(current); Xr = np.empty_like(current); Xl = np.empty_like(current)
    delta = dt
    for j, i in enumerate(indices):
        t = i*dt; u = max(t-delta, 0)
        ellr = W[:, i] + gamma*N[:, i]
        ellg = W[:, i] + gamma*N[:, max(i-1, 0)]
        current[:, j] = state_filter(ellr, t, t, rho, lam, gamma)
        lagged[:, j] = state_filter(ellg, t, u, rho, lam, gamma)
        Xr[:, j] = 100*np.exp(ellr-drift*t)
        Xl[:, j] = 100*np.exp(ellg-drift*t)
    diff = np.abs(current-lagged)
    mesh = []
    for lag in [.020, .010, .005, .001]:
        dsteps = round(lag/dt)
        for i in [steps//4, steps//2, 3*steps//4, steps]:
            t = i*dt; ell = W[:, i] + gamma*N[:, i-dsteps]
            vg = state_filter(ell, t, t-dsteps*dt, rho, lam, gamma)
            vr = current[:, i//stride]
            mesh.append({'delta': dsteps*dt, 't': t, **summary(np.abs(vr-vg))})
    result: dict[str, Any] = {
        'seed': seed, 'paths': paths, 'steps': steps, 'lambda': lam, 'gamma': gamma, 'rho': rho,
        'baseline_delta': dt, 'evaluation_step': .01, 'mesh_study': mesh,
        'terminal_X_current': summary(Xr[:, -1]), 'terminal_X_delayed': summary(Xl[:, -1]),
        'terminal_Y': summary(YT), 'theory_mean_X_current': 100.,
        'theory_mean_X_delayed': float(100*np.exp(-lam*np.expm1(gamma)*dt)),
        'theory_mean_Y': 100.,
        'terminal_state_filter_current': summary(current[:, -1]),
        'terminal_state_filter_delayed': summary(lagged[:, -1]),
        'pointwise_discrepancy': [{'t': float(times[j]), **summary(diff[:, j])} for j in [25, 50, 75, 100]],
    }
    errors = []
    checked_paths = min(paths, 1000)
    for j in [25, 50, 75, 100]:
        t = times[j]; ell = W[:checked_paths, indices[j]] + gamma*N[:checked_paths, indices[j]]
        k = np.arange(100); w = ell[:, None] - gamma*k
        den = -lam*t + k*np.log(lam*t) - gammaln(k+1) - w*w/(2*t)
        ref = 100*np.exp(-.5*rho*rho*t + logsumexp(den + rho*w, axis=1) - logsumexp(den, axis=1))
        errors.append(float(np.max(np.abs(ref-current[:checked_paths, j]) / np.maximum(1, ref))))
    result['max_checked_relative_truncation_difference'] = max(errors)
    if max(errors) >= 1e-9:
        raise ArithmeticError("Enlarged Poisson truncation check failed")
    avg = diff.mean(axis=0); se = diff.std(axis=0, ddof=1)/np.sqrt(paths)
    fig, ax = plt.subplots(figsize=(7.6, 3.9))
    ax.plot(times, avg, label=fr'Mean $|v^r-v^\delta|$, $\delta={dt:g}$')
    ax.fill_between(times, np.maximum(0, avg-1.96*se), avg+1.96*se, alpha=.2,
                    label='Pointwise 95% Monte Carlo intervals')
    ax.set_xlabel('Observation time'); ax.set_ylabel('Absolute reduced-state valuation difference')
    ax.legend(fontsize=8); ax.grid(alpha=.25)
    savefig(fig, figures, 'udmd_old_filter_difference')
    br, bg = ensemble_hedge(current, Xr), ensemble_hedge(lagged, Xl)
    fig, ax = plt.subplots(figsize=(7.6, 3.9))
    ax.plot(times[1:], br, label='Current observation')
    ax.plot(times[1:], bg, linestyle='--', label=f'Reporting lag {dt:g}')
    ax.set_xlabel('End of 0.01-length interval'); ax.set_ylabel('Ensemble linear-regression coefficient')
    ax.legend(); ax.grid(alpha=.25)
    savefig(fig, figures, 'udmd_old_hedge_ratios')
    path, display_lag = 7, round(.01/dt)
    vals = []
    for i in indices:
        t = i*dt
        vals.append(state_filter(np.array([W[path, i] + gamma*N[path, max(i-display_lag, 0)]]),
                                 t, max(t-display_lag*dt, 0), rho, lam, gamma)[0])
    full = 100*np.exp(rho*W[path, indices] - .5*rho*rho*times)
    fig, ax = plt.subplots(figsize=(7.6, 3.9))
    ax.plot(times, current[path], label='Current reduced-state value')
    ax.plot(times, vals, linestyle='--', label='Delayed reduced-state value (lag 0.01)')
    ax.plot(times, full, linestyle=':', label='Full continuous-observation benchmark')
    ax.set_xlabel('Observation time'); ax.set_ylabel('Conditional value (fixed simulated path 7)')
    ax.legend(fontsize=8); ax.grid(alpha=.25)
    savefig(fig, figures, 'udmd_old_filtered_paths')
    write_csv(tables / 'brownian_mesh.csv', mesh)
    write_csv(tables / 'brownian_discrepancy.csv', [
        {'t': float(t), 'mean': float(avg[j]), 'se': float(se[j])} for j, t in enumerate(times)])
    write_csv(tables / 'brownian_hedge.csv', [
        {'t': float(t), 'current': float(br[j]), 'delayed': float(bg[j])} for j, t in enumerate(times[1:])])
    write_csv(tables / 'brownian_path.csv', [
        {'t': float(t), 'current': float(current[path, j]), 'delayed_lag_001': float(vals[j]),
         'full_observation': float(full[j])} for j, t in enumerate(times)])
    return result


def projection_schematic(figures: Path, tables: Path) -> None:
    """Fixed illustrative path; not a recovered historical simulation figure.

    Positive innovations at events 1, 3, 4 reproduce the caption's qualitative
    pattern. The coordinates are saved explicitly, not presented as MC output.
    """
    signs = np.array([[1., -1., 1., -1., 1.]])
    eps = np.array([[.20, -.15, .10, .18, -.22]])
    comp = finite_components(signs, eps, .6, .15)
    xx, cp, projection, left = [], [], [], []
    for j in range(5):
        pre, post, d = (comp[k][0, j] for k in ('previous', 'lift', 'decision'))
        xx += [3*j, 3*j+1, 3*j+2]
        cp += [pre, post, post]; projection += [pre, d, post]; left += [pre, pre, post]
    fig, ax = plt.subplots(figsize=(8.2, 4.1))
    ax.plot(xx, cp, marker='.', label=r'$C^+$')
    ax.plot(xx, left, linestyle=':', marker='.', label=r'$C^+_{-}$')
    ax.plot(xx, projection, linestyle='--', marker='.', label=r'$D={}^o C^+$')
    ax.set_xticks([3*j+1 for j in range(5)], [str(j+1) for j in range(5)])
    ax.set_xlabel('Event number (each event displayed as t−, t, t+)')
    ax.set_ylabel('Cumulative residual'); ax.legend(); ax.grid(alpha=.25)
    savefig(fig, figures, 'udmd_fig_projection')
    write_csv(tables / 'projection_schematic_inputs.csv', [
        {'event': j+1, 'signal': float(signs[0, j]), 'innovation': float(eps[0, j])} for j in range(5)])
