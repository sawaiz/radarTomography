"""Re-use the A16 generator with the cortical compartment replaced by muscle."""
from . import a16_arm as sim
from . import a16_arm_shadow as shadow
import numpy as np

dest=sim.out.parent/'a16_bones'
dest.mkdir(exist_ok=True)
def main():
    old=sim.phantom
    def no_bone(p):
        t=old(p)
        t[t==4]=3
        return t
    saved=sim.out
    null=dest/'null'
    null.mkdir(exist_ok=True)
    try:
        # Keep the original seed, quadrature and radio model for a paired comparison.
        sim.phantom=shadow.phantom=no_bone
        sim.out=shadow.out=null
        sim.create()
        shadow.main()
        assert not np.any(np.load(null/'rf.npz')['bone_delta'])
    finally:
        sim.phantom=shadow.phantom=old
        sim.out=shadow.out=saved
if __name__=='__main__':main()
