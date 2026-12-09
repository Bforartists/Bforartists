import sys, json; sys.path.insert(0,'.')
import harness as H
RULE = "carry2,pivot,mixed,shape,ik,dof,nmoved,nall,depth,state,pivotv,ratio"
for label, kw in (("final: c2 0.5, band 0.4-2.5", dict(carry2_frac=0.5, ratio_band_rel=(0.4,2.5))),
                  ("c2 0.3", dict(carry2_frac=0.3, ratio_band_rel=(0.4,2.5))),
                  ("c2 0.7", dict(carry2_frac=0.7, ratio_band_rel=(0.4,2.5))),
                  ("c2 0.9", dict(carry2_frac=0.9, ratio_band_rel=(0.4,2.5))),
                  ("band 0.5-2.0", dict(carry2_frac=0.5, ratio_band_rel=(0.5,2.0))),
                  ("band 0.25-4", dict(carry2_frac=0.5, ratio_band_rel=(0.25,4.0))),
                  ("band = abs (0.8-1.25): no gain", dict(carry2_frac=0.5, ratio_band_rel=None))):
    out = H.run("mine_base", list_cap=999, order=RULE, rel=True, **kw)
    H.show(out, label)
