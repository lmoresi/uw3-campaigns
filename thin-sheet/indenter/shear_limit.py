# Largest interior angle of the mapped mesh vs t, from the map alone.
# Map: X = x, Y = y + d(x,t)(1 - y/L0), d = U0 t p(x), p = [tanh((x-c+hw)/w) - tanh((x-c-hw)/w)]/2.
# Jacobian J = [[1,0],[a, b]], a = d'(x)(1-y/L0), b = 1 - d/L0. Worst at y = 0 (bottom row).
# Reference cells: the mesh's triangles. Use the worst t=0 triangle angles from the cell 0.05 log (angle_max 89.6 => right triangles).
import numpy as np
U0,hw,c,L0 = 1.0,0.5,1.0,1.5
def worst_angle(t,w,legs):
    x = np.linspace(0,2,4001)
    p  = (np.tanh((x-c+hw)/w)-np.tanh((x-c-hw)/w))/2
    dp = (1/np.cosh((x-c+hw)/w)**2 - 1/np.cosh((x-c-hw)/w)**2)/(2*w)
    a = U0*t*dp; b = 1-U0*t*p/L0
    worst = 0
    for e1,e2 in legs:  # triangle with edges e1, e2 from a vertex
        for ai,bi in zip(a,b):
            J = np.array([[1,0],[ai,bi]])
            P = [np.zeros(2), J@e1, J@e2]
            for k in range(3):
                u = P[(k+1)%3]-P[k]; v = P[(k+2)%3]-P[k]
                ang = np.degrees(np.arccos(np.dot(u,v)/np.linalg.norm(u)/np.linalg.norm(v)))
                worst = max(worst,ang)
    return worst
# right isoceles triangles in both diagonal orientations (unit legs; angles are scale free)
legs = [(np.array([1,0]),np.array([0,1])), (np.array([-1,0]),np.array([0,1])),
        (np.array([1,0]),np.array([1,1])), (np.array([-1,0]),np.array([-1,1]))]
print("check vs runs at t=0.5, w=0.2:", round(worst_angle(0.5,0.2,legs[:2]),1), "(right-angle corner cells only)")
for m in (1,2,4):
    w = 0.2*m
    ts = np.linspace(0.05,3,60); A = [worst_angle(t,w,legs[:2]) for t in ts]
    i = next((k for k,v in enumerate(A) if v>150), None)
    print(f"taper {w}: max|d'|/t = {U0/(2*w):.3f}; angle at t=0.5 {worst_angle(0.5,w,legs[:2]):.1f}, t=1 {worst_angle(1,w,legs[:2]):.1f}; passes 150 at t ~ {ts[i] if i is not None else '>3'}")
