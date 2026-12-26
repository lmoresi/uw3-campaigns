import numpy as np
a, b = np.load("c3_wall_u0.npz"), np.load("c3_short_u0.npz")  
assert a["x"].shape == b["x"].shape and np.allclose(a["x"], b["x"]) and np.allclose(a["y"], b["y"])
d = np.hypot(a["ux"] - b["ux"], a["uy"] - b["uy"])
print("first-step velocity: max |u_short - u_wall| =", d.max(), " max |u| =", np.hypot(a["ux"], a["uy"]).max())
