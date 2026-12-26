"""Compare S at t = 0.5 along lines normal to the indenter, indenter-frame vs shortening-mesh drivers.
Coordinate: s = distance from the indenter face (frame: y; shortening: y - d(x))."""
import numpy as np
U0, HW, TAPER, C = 1.0, 0.5, 0.2, 1.0
d = lambda x: U0*0.5*(np.tanh((x-C+HW)/TAPER)-np.tanh((x-C-HW)/TAPER))/2
pairs = {
 "n1 c05":  ("if_mesh_c05_L15_fields.npz", "shi_n1_c05_f5_fields.npz"),
 "n1 c025": ("o0_mesh_c025_fields.npz",    "shi_n1_c025_f5_fields.npz"),
 "n3 c05":  ("n3_c05_e3_fields.npz",       "shi_n3_c05_f5_fields.npz"),
 "n3 c025": ("n3_c025_e3_fields.npz",      "shi_n3_c025_f5_fields.npz")}
svals = [0.0, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.3, 0.5, 0.75, 1.0]
for label,(ff,fs) in pairs.items():
    F, Sh = np.load("fields/" + ff), np.load("fields/" + fs)
    print(f"== {label}  t frame {float(F['time']):.3f} shortening {float(Sh['time']):.3f}")
    for x0 in (1.0, 0.8, 0.75):
        j = int(np.argmin(abs(F['x'][0]-x0)))
        yf, Sf = F['y'][:,j], F['S'][:,j]
        ys, Ss = Sh['y'][:,j], np.ma.filled(Sh['S'][:,j].astype(float), np.nan)
        ok = np.isfinite(Ss); ss = ys[ok]-d(x0); Ss = Ss[ok]
        print(f"  x {x0}: face shift d {d(x0):.4f}; north edge at s = 1.5 (frame) and {1.5-d(x0):.4f} (shortening)")
        print("   s      frame   short   short-frame")
        for s in svals:
            a = np.interp(s+0.005, yf, Sf) if s==0 else np.interp(s, yf, Sf)
            b = np.interp(s, ss, Ss) if s>=ss[0] else np.nan
            print(f"   {s:5.3f}  {a:.4f}  {b:.4f}  {b-a:+.4f}")
        print(f"   first sample: frame s={yf[0]:.4f} S={Sf[0]:.4f}; shortening s={ss[0]:.4f} S={Ss[0]:.4f}")
        print(f"   integral of (S-1) ds: frame {np.trapezoid(Sf-1,yf):.4f} shortening {np.trapezoid(Ss-1,ss):.4f}")
