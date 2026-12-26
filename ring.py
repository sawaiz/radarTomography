"""RingLab geometry and two reciprocal forward models. Distances are in mm."""
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent
C = 299792458000.
F = np.arange(2400, 2481)*1e6
Z = np.arange(-300., 301., 20.)
ANGLE = np.arange(32)*np.pi/16
R = 30/np.tan(np.pi/32)
PORTS = R*np.column_stack((np.sin(ANGLE), np.cos(ANGLE), np.zeros(32)))
NORMAL = -PORTS/R
RIGHT = np.column_stack((np.cos(ANGLE), -np.sin(ANGLE), np.zeros(32)))
UP = np.array([0., 0., 1.])
SLANT = (RIGHT-UP)/np.sqrt(2)
np.testing.assert_allclose(PORTS[:, :2], np.loadtxt(ROOT/'RingLab'/'Ring32.csv',
                           skiprows=1, usecols=(2,3), delimiter=','), atol=.0001)


def ideal(points, weights, z, frequencies=F):
    """Normalized phase-only scattered coefficient [frequency, rx, tx]."""
    r = np.linalg.norm(np.asarray(points)[:,None,:]-PORTS-UP*z, axis=-1)
    h = np.exp((-2j*np.pi/C)*frequencies[:,None,None]*r)
    return np.einsum('fmr,fmt,m->frt', h, h, weights)


def dyadic(offset, k):
    """Electric dipole propagator in inverse mm, exp(+jwt), no self terms."""
    r = np.linalg.norm(offset, axis=-1)
    if np.any(r == 0):
        raise ValueError('Coincident source and receiver')
    n = offset / r[...,None]
    nn = n[..., :,None]*n[...,None,:]
    kr = k[:,None]*r.reshape(1,-1)
    w = (1/kr**2 + 1j/kr).reshape((len(k),)+r.shape+(1,1))
    coef = (np.exp(-1j*kr)/r.ravel()).reshape(w.shape)
    return coef*((np.eye(3)-nn) + w*(3*nn-np.eye(3)))


def links(points, z, k):
    """Vector field per ideal slant dipole, [frequency, point, port, xyz]."""
    d = np.asarray(points)[:,None,:]-PORTS-z*UP
    return np.einsum('fmpij,pj->fmpi', dyadic(d,k), SLANT)


def background(k):
    """Free-space transfer between matched lossless short dipoles.
    First pass only, reception does not re-radiate into any other port.
    """
    rx, tx = np.triu_indices(32, 1)
    g = dyadic(PORTS[rx]-PORTS[tx], k)
    transfer = (1j*.75/k[:,None])*np.einsum('ni,fnij,nj->fn',SLANT[rx],g,SLANT[tx])
    s = np.zeros((len(k), 32, 32), complex)
    s[:,rx,tx] = s[:,tx,rx] = transfer
    return s


def beads(points, radii, eps, z, k, coupled=True):
    """Small dielectric spheres. Solve for local vector fields at the beads.
    Quasistatic polarizability with radiation damping, no higher multipoles.
    """
    points = np.asarray(points, float)
    radii, eps = np.asarray(radii), np.asarray(eps,complex)
    n = len(points)
    if not (len(radii)==len(eps)==n and np.all(radii>0) and np.all(eps.imag<=0)):
        raise ValueError('Check bead parameters and dielectric loss sign')
    if np.max(k)*np.max(radii) > .4:
        raise ValueError('Use a smaller bead or a full wave solver')
    alpha = 4*np.pi*radii**3*(eps-1)/(eps+2)
    a = alpha/(1+1j*k[:,None]**3*alpha/(6*np.pi))
    beta = k[:,None]**2*a/(4*np.pi)
    e = links(points,z,k).transpose(0,1,3,2).reshape(len(k),3*n,32)
    drive = e
    if n > 1 and coupled:
        system = np.tile(np.eye(3*n, dtype=complex), (len(k),1,1))
        for i,j in zip(*np.triu_indices(n,1)):
            d = points[i]-points[j]
            if np.linalg.norm(d) <= radii[i]+radii[j]:
                raise ValueError('Overlapping beads')
            g = dyadic(d,k)
            x, y = slice(3*i,3*i+3), slice(3*j,3*j+3)
            system[:,x,y] = -g*beta[:,j,None,None]
            system[:,y,x] = -g*beta[:,i,None,None]
        drive = np.linalg.solve(system, e)
    moment = np.repeat(beta,3,axis=1)[...,None]*drive
    # Reciprocal receive link uses transpose, not Hermitian transpose.
    return (1j*.75/k[:,None,None])*(e.swapaxes(1,2) @ moment)


def outgoing(s, a_src, gamma=None):
    """... x rx x tx and ... x tx -> ... x rx, in sqrt(W).
    Optional per-port load reflection solves b = S(a_src + diag(gamma) b).
    """
    rhs = s @ np.asarray(a_src)[...,None]
    if gamma is not None:
        rhs = np.linalg.solve(np.eye(s.shape[-1])-s*np.asarray(gamma)[...,None,:], rhs)
    return rhs[...,0]
