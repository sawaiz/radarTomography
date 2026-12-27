"""Analytical models for the HEX-64 hexagonal stacked-patch array.

No full-wave solver is used.  Results are first-order design estimates intended
to rank ideas before spending openEMS time on Chimera.
"""
import json, math, sys
from pathlib import Path
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import eigsh
from scipy.special import j1

C = 299.792458            # mm * GHz
H = 1.2906                # L1-L3 FR4 thickness (mm), JLC04161H-7628
ER = 4.3
OUT = Path(__file__).parent / 'results' / 'hex'
OUT.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------- cavity mode
def eig_domain(mask, h, k=6):
    idx = -np.ones(mask.shape, int); idx[mask] = np.arange(mask.sum()); n = mask.sum()
    rows, cols, vals = [], [], []
    deg = np.zeros(mask.shape)
    for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
        nb = np.roll(mask, shift=(-dy, -dx), axis=(0, 1)); valid = mask & nb
        jj = np.roll(idx, shift=(-dy, -dx), axis=(0, 1)); deg[mask] += (nb & mask)[mask]
        rows.append(idx[valid]); cols.append(jj[valid]); vals.append(-np.ones(valid.sum()))
    rows.append(idx[mask]); cols.append(idx[mask]); vals.append(deg[mask])
    a = coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                   shape=(n, n)).tocsr()
    rng = np.random.default_rng(1)
    ev = eigsh(a, k=k, sigma=-1e-3, which='LM', return_eigenvectors=False,
               v0=rng.normal(size=n), tol=1e-10)
    return np.sort(ev.real) / h ** 2


def hex_mask(W, h):
    half = W / 2 + 4 * h; n = int(2 * half / h)
    xs = (np.arange(n) + 0.5) * h - half
    X, Y = np.meshgrid(xs, xs, indexing='ij'); Rc = W / math.sqrt(3)
    return np.abs(X) <= W / 2, (np.abs(X) <= W / 2) & (np.abs(Y) <= Rc - np.abs(X) / math.sqrt(3))


def disk_mask(a, h):
    half = a + 4 * h; n = int(2 * half / h)
    xs = (np.arange(n) + 0.5) * h - half
    X, Y = np.meshgrid(xs, xs, indexing='ij')
    return X ** 2 + Y ** 2 <= a ** 2


def cavity_constants(h=0.05):
    kd = np.sqrt(np.maximum(eig_domain(disk_mask(16.65, h), h), 0))[1]
    kh = np.sqrt(np.maximum(eig_domain(hex_mask(34.0, h)[1], h), 0))[1]
    aeq = math.sqrt(math.sqrt(3) / 2 * 34.0 ** 2 / math.pi)
    return dict(disk_ka=float(kd * 16.65), hex_kW=float(kh * 34.0),
                hex_kaeq=float(kh * aeq), hex_shape_factor=float(kh * aeq))


def radius_eff(a, er=ER, h=H):
    return a * np.sqrt(1 + 2 * h / (np.pi * a * er) * (np.log(np.pi * a / (2 * h)) + 1.7726))


def f_disk(d, er=ER, h=H):
    return C * 1.841183781 / (2 * np.pi * radius_eff(d / 2, er, h) * np.sqrt(er))


KF = None


def f_hex(W, er=ER, h=H, cal=None):
    A = math.sqrt(3) / 2 * W ** 2; aeq = math.sqrt(A / math.pi)
    v = C * KF / (2 * np.pi * radius_eff(aeq, er, h) * np.sqrt(er))
    return v * (CAL if cal is None else cal)


CAL = 1.0

# ------------------------------------------------------------- two-pole stack
def s11_db(f, f1, f2, cc, Q=30, R=50):
    w = 2 * np.pi * f * 1e9
    z1 = R / (1 + 1j * Q * (f / f1 - f1 / f)); z2 = R / (1 + 1j * Q * (f / f2 - f2 / f))
    yc = 1j * w * cc * 1e-12
    yin = 1 / z1 + yc - yc ** 2 / (1 / z2 + yc)
    return 20 * np.log10(np.abs((1 / yin - 50) / (1 / yin + 50)))


def cc_parallel(Wd, Wp, gap, e0=8.854e-3):
    return e0 * (math.sqrt(3) / 2 * min(Wd, Wp) ** 2) / gap


# --------------------------------------------------------- scalar PSF model
def psf(n, R, z_rows, offsets, tones, axis, umax=60, step=1.0):
    u = np.arange(-umax, umax + 1, step)
    P = []
    for r, z in enumerate(z_rows):
        ang = 2 * np.pi * np.arange(n) / n + offsets[r]
        P.append(np.column_stack([R * np.sin(ang), R * np.cos(ang), np.full(n, z)]))
    P = np.vstack(P)
    q = u[:, None] * np.eye(3)[axis]
    K = np.zeros((len(u), len(u)), complex)
    for f in tones:
        k = 2 * np.pi * (f / 1e9) / C      # C is mm*GHz
        h = np.exp(-1j * k * np.sqrt(np.sum((q[:, None, :] - P[None, :, :]) ** 2, axis=-1)))
        phi = h.conj() @ h.T
        K += phi ** 2 - (h.conj() ** 2) @ (h ** 2).T   # ordered pairs minus same-node terms
    mid = len(u) // 2
    psf = np.abs(K[:, mid]) ** 2; psf /= psf.max()
    def width(side):
        ix = np.flatnonzero(side < .5)
        if not len(ix):
            return float('nan')
        j = ix[0]
        return j - 1 + (.5 - side[j - 1]) / (side[j] - side[j - 1])
    w = width(psf[mid:]) + width(psf[mid::-1])
    # two equal coherent points: first separation with a 3 dB valley and peaks within 8 mm
    split = None
    for hh in range(5, min(46, mid - 1)):
        y = np.abs(K[:, mid - hh] + K[:, mid + hh]) ** 2
        # local maxima
        pk = [i for i in range(1, len(y) - 1) if y[i] > y[i - 1] and y[i] >= y[i + 1]]
        if len(pk) < 2:
            continue
        pk = sorted(sorted(pk, key=lambda i: y[i])[-2:])
        i, j = pk
        if max(abs(u[i] + hh), abs(u[j] - hh)) <= 8 and y[i:j].min() <= min(y[i], y[j]) * 10 ** (-.3):
            split = 2 * hh
            break
    return dict(u=u.tolist(), psf=psf.tolist(), fwhm_mm=float(w), first_split_mm=split)


def main():
    global KF, CAL
    cc = cavity_constants()
    KF = cc['hex_shape_factor']
    CAL = 2.464 / f_disk(33.3)
    print('cavity constants', cc, 'calibration', CAL)

    widths = np.arange(27.0, 40.01, 0.1)
    fc = [float(f_hex(w)) for w in widths]
    rows = [dict(W_mm=float(w), f_MHz=float(1000 * f), f_uncal_MHz=float(1000 * f / CAL))
            for w, f in zip(widths, fc)]
    import csv
    with (OUT / 'resonance.csv').open('w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

    # ---- polarization rank of six radial probes
    ang = np.radians([30, 90, 150, 210, 270, 330])
    M = np.vstack([np.cos(ang), np.sin(ang)])
    sv = np.linalg.svd(M, compute_uv=False)
    W0 = 31.1; A = math.sqrt(3) / 2 * W0 ** 2; aeq = math.sqrt(A / math.pi)
    k = KF / aeq
    feed = float(j1(k * 8.0)); edge = float(j1(KF))
    pol = dict(singular_values=sv.tolist(), condition=float(sv[0] / sv[-1]),
               rank=int(np.linalg.matrix_rank(M)),
               feed_J1=feed, edge_J1=edge, feed_over_edge_power=float((feed / edge) ** 2))

    # ---- stack model
    freq = np.arange(2.30, 2.601, 0.001)
    inband = (freq >= 2.4) & (freq <= 2.48)
    W1 = 31.1; f1 = f_hex(W1)
    cb = cc_parallel(31.1, 31.1, 6.0)
    s_opt = s11_db(freq, f1, f1, cb)
    s_hand = s11_db(freq, f_hex(34), f_hex(39), cc_parallel(34, 39, 5.0))
    single = s11_db(freq, f1, f1, 0.0)
    stack = dict(optimum=dict(Wd=31.1, Wp=31.1, gap=6.0, Cc_pF=float(cb),
                              f_MHz=float(1000 * f1),
                              worst_2400_2480_dB=float(s_opt[inband].max()),
                              coverage_below_m10dB=float(np.mean(s_opt[inband] <= -10))),
                 handoff=dict(Wd=34, Wp=39, gap=5.0, Cc_pF=float(cc_parallel(34, 39, 5.0)),
                              worst_2400_2480_dB=float(s_hand[inband].max()),
                              worst_2300_2600_dB=float(s_hand[(freq >= 2.3) & (freq <= 2.6)].max())),
                 single_worst_2400_2480_dB=float(single[inband].max()),
                 two_pole_worst_2300_2600_dB=float(s_opt[(freq >= 2.3) & (freq <= 2.6)].max()))

    # ---- PSF, validated on the P0 fixed 32-board 800 mm ring first
    tones = np.arange(2400, 2481) * 1e6
    p0_fixed_z = psf(32, 400.0, 61.4 * np.array([-1.5, -.5, .5, 1.5]), np.zeros(4), tones, 2, umax=120)
    p0_fixed_x = psf(32, 400.0, 61.4 * np.array([-1.5, -.5, .5, 1.5]), np.zeros(4), tones, 0, umax=120)
    print('P0 fixed validation: z %.1f (expect 136.4), x %.1f (expect 32.9)' %
          (p0_fixed_z['fwhm_mm'], p0_fixed_x['fwhm_mm']))
    R = 60 / (2 * math.tan(math.pi / 64))
    z = (np.arange(23) - 11) * 51.9615
    off = np.where(np.arange(23) % 2, math.pi / 64, 0.0)
    hz = psf(64, R, z, off, tones, 2, umax=80)
    hx = psf(64, R, z, off, tones, 0, umax=80)
    print('HEX-64 PSF: z %.1f mm (split %s), x %.1f mm (split %s)' %
          (hz['fwhm_mm'], hz['first_split_mm'], hx['fwhm_mm'], hx['first_split_mm']))

    # A1b physical baseline: 60 mm housing (51.9615 mm row pitch), 48 nodes x
    # 23 rows.  Rows 0..22 are centred on z = 0 and alternate by half a pitch.
    R_a1b = 60 / (2 * math.tan(math.pi / 48))
    z_a1b = (np.arange(23) - 11) * 51.9615
    off_a1b = np.where(np.arange(23) % 2, math.pi / 48, 0.0)
    hz_a1b = psf(48, R_a1b, z_a1b, off_a1b, tones, 2, umax=60)
    hx_a1b = psf(48, R_a1b, z_a1b, off_a1b, tones, 0, umax=60)
    print('HEX-A1b PSF: z %.1f mm (split %s), x %.1f mm (split %s)' %
          (hz_a1b['fwhm_mm'], hz_a1b['first_split_mm'], hx_a1b['fwhm_mm'],
           hx_a1b['first_split_mm']))

    summary = dict(cavity=cc, calibration=float(CAL),
                   resonance_311=float(1000 * f_hex(31.1)),
                   resonance_table={str(v): float(1000 * f_hex(v)) for v in
                                    [29, 30, 31, 31.1, 32, 33, 34, 35, 36, 37, 39]},
                   polarization=pol, stack=stack,
                   psf=dict(p0_fixed_vertical_mm=p0_fixed_z['fwhm_mm'],
                            p0_fixed_horizontal_mm=p0_fixed_x['fwhm_mm'],
                            hex_vertical_mm=hz['fwhm_mm'], hex_horizontal_mm=hx['fwhm_mm'],
                            hex_vertical_split_mm=hz['first_split_mm'],
                            hex_horizontal_split_mm=hx['first_split_mm'],
                            hex_rings=64, hex_rows=23, hex_ring_radius_mm=R,
                            a1b=dict(hex_rings=48, hex_rows=23,
                                     hex_ring_radius_mm=R_a1b,
                                     vertical_mm=hz_a1b['fwhm_mm'],
                                     horizontal_mm=hx_a1b['fwhm_mm'],
                                     vertical_split_mm=hz_a1b['first_split_mm'],
                                     horizontal_split_mm=hx_a1b['first_split_mm'])))
    (OUT / 'summary.json').write_text(json.dumps(summary, indent=2))
    np.savez_compressed(OUT / 'psf.npz',
                        u_h=np.array(hx['u']), psf_h=np.array(hx['psf']),
                        u_v=np.array(hz['u']), psf_v=np.array(hz['psf']))
    # figure
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.4))
    ax[0].plot(widths, 1000 * np.array(fc), color='#00786e')
    ax[0].axhspan(2400, 2480, color='#ffb000', alpha=.18)
    ax[0].axvline(31.1, color='#17354b', ls='--', lw=1)
    ax[0].set(xlabel='Hexagon across flats (mm)', ylabel='Predicted modal f (MHz)',
              title='Hex patch modal resonance (calibrated to P2 disk)')
    ax[1].plot(hx['u'], 10 * np.log10(np.array(hx['psf']) + 1e-12), label='horizontal')
    ax[1].plot(hz['u'], 10 * np.log10(np.array(hz['psf']) + 1e-12), label='vertical')
    ax[1].axhline(-3.01, color='#737e85', ls=':', lw=1)
    ax[1].set(xlim=(-80, 80), ylim=(-25, 1), xlabel='Offset (mm)', ylabel='Relative power (dB)',
              title='HEX-64 scalar PSF, 81 tones, 23 rows')
    ax[1].legend()
    for a in ax: a.grid(alpha=.25)
    fig.tight_layout(); fig.savefig(OUT / 'analysis.png', dpi=150)
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
