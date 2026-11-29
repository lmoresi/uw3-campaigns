| # | Form | As SymPy builds it | Truth | (B) strict | (B) fields |
|---|---|---|---|---|---|
| 1 | point | `T1` | taken | taken | taken |
| 2 | difference | `-T1 + T2` | taken | taken | taken |
| 3 | difference*2 | `-2*T1 + 2*T2` | taken | refused | refused |
| 4 | 0.5*difference | `-0.5*T1 + 0.5*T2` | taken | refused | refused |
| 5 | difference/1300 | `-T1/1300 + T2/1300` | taken | refused | refused |
| 6 | Mul(2,difference) | `-2*T1 + 2*T2` | taken | refused | refused |
| 7 | alpha*difference | `alpha*(-T1 + T2)` | taken | taken | taken |
| 8 | average | `T1/2 + T2/2` | taken | refused | refused |
| 9 | alpha*delta | `alpha*dT` | no point | taken | taken |
| 10 | TK-T1 | `-T1 + TK` | taken | refused | refused |
| 11 | T1-TK | `T1 - TK` | taken | refused | refused |
| 12 | ratio of differences | `(-T1 + T3)/(-T1 + T2)` | taken | taken | taken |
| 13 | difference squared | `(-T1 + T2)**2` | taken | taken | taken |
| 14 | Abs | `Abs(T1 - T2)` | taken | taken | taken |
| 15 | sqrt | `sqrt(-T1 + T2)` | taken | taken | taken |
| 16 | Max | `Max(T1, T2)` | taken | refused | refused |
| 17 | Min | `Min(T1, T2)` | taken | refused | refused |
| 18 | average of three | `0.333333333333333*T1 + 0.333333333333333*T2 + 0.333333333333` | taken | refused | refused |
| 19 | exp of a difference | `exp(T1/1000 - T2/1000)` | taken | refused | refused |
| 20 | difference/DK | `(-T1 + T2)/DK` | taken | taken | taken |
| 21 | TK*difference/DK | `TK*(-T1 + T2)/DK` | taken | taken | taken |
| 22 | (T1+TK)/2 | `T1/2 + TK/2` | taken | refused | refused |
| 23 | tanh | `-tanh(T1/10 - T2/10)` | taken | refused | refused |
| 24 | erf | `-erf(T1/10 - T2/10)` | taken | refused | refused |
| 25 | rational in a difference | `(-T1 + T2)/((-T1 + T2)**2 + 1)` | taken | taken | taken |
| 26 | Piecewise in exp | `exp(Piecewise((-T1 + T2, T1 < T2), (0, True))/100)` | taken | refused | refused |
| 27 | 1.1*T2-0.1*T3-T1 | `-T1 + 1.1*T2 - 0.1*T3` | taken | refused | refused |
| 28 | T1+dT (point plus delta) | `T1 + dT` | taken | refused | refused |
| 29 | T1-dT | `T1 - dT` | taken | refused | refused |
| 30 | TF+dF | `TF + dF` | taken | refused | refused |
| 31 | alpha*(T2-TK)/DK | `alpha*(T2 - TK)/DK` | taken | refused | refused |
| 32 | TK*T2/TK | `T2` | taken | taken | taken |
| 33 | alpha*(T2-TK)*Tg | `Tg*alpha*(T2 - TK)` | taken | refused | refused |
| 34 | Piecewise points on x | `Piecewise((T1, x < 0.5), (T2, True))` | taken | refused | refused |
| 35 | x*T1+(1-x)*T2 | `T1*x + T2*(1 - x)` | taken | refused | refused |
| 36 | sin2 T1 + cos2 T2 | `T1*sin(x)**2 + T2*cos(x)**2` | taken | refused | refused |
| 37 | x*(T2-T1) | `x*(-T1 + T2)` | taken | taken | taken |
| 38 | rga*(TfU-T0) | `rga*(-T0 + TfU)` | taken | refused | taken |
| 39 | rga*(TfK-T0) | `rga*(-T0 + TfK)` | taken | refused | taken |
| 40 | rga*(TfC-T0) | `rga*(-T0 + TfC)` | taken | taken | taken |
| 41 | c*(TfK-T0)/DK | `c*(-T0 + TfK)/DK` | taken | refused | taken |
| 42 | c*DK*(TfK-T0)/DK | `c*(-T0 + TfK)` | taken | refused | taken |
| 43 | C*(T2-T1) unitless C | `C*(-T1 + T2)` | taken | taken | taken |
| 44 | TfU+T1 (unitless) | `T1 + TfU` | taken | refused | refused |
| 45 | FK exp(-b*(TfU-T0)) | `exp(-b*(-T0 + TfU))` | taken | refused | taken |
| 46 | FK exp(-b*(TfK-T0)) | `exp(-b*(-T0 + TfK))` | taken | refused | taken |
| 47 | kap*(1+b*(TfK-T0))*(1+x) | `kap*(x + 1)*(b*(-T0 + TfK) + 1)` | taken | refused | taken |
| 48 | kap*(1+b*(T1-T0))*(1+x) | `kap*(x + 1)*(b*(-T0 + T1) + 1)` | taken | taken | taken |
| 49 | mixed: exp(-Ea/(R*TfK))*(1+b*(T1-T0)) | `(b*(-T0 + T1) + 1)*exp(-Ea/(Rg*TfK))` | taken | taken | taken |
| 50 | Arrhenius on K field + c*(T2-T1) | `c*(-T1 + T2) + exp(-Ea/(Rg*TfK))` | taken | taken | taken |
| 51 | tanh((TfK-T0)/10) | `-tanh(T0/10 - TfK/10)` | taken | refused | refused |
| 52 | Piecewise on TfK>T0 | `Piecewise((-T0 + TfK, T0 < TfK), (0, True))` | taken | refused | refused |
| 53 | Max(0, TfK-T0) | `Max(0, -T0 + TfK)` | taken | refused | taken |
| 54 | sqrt(Abs(TfK-T0)) | `sqrt(Abs(T0 - TfK))` | taken | refused | taken |
| 55 | VEP yield 0.3+1e-3*(T2-T1) | `-0.001*T1 + 0.001*T2 + 0.3` | taken | refused | refused |
| 56 | VEP yield 0.3*(1+b*(T1-T0)) | `0.3*b*(-T0 + T1) + 0.3` | taken | taken | taken |
| 57 | 1 + k*TfU - k*T0 | `-T0*k + TfU*k + 1` | taken | refused | refused |
| 58 | 1 + k*TfK - k*T0 | `-T0*k + TfK*k + 1` | taken | refused | refused |
| 59 | k*TfK - k*T0 | `-T0*k + TfK*k` | taken | refused | refused |
| 60 | alpha*T2 - alpha*T1 | `-T1*alpha + T2*alpha` | taken | refused | refused |
| 61 | sum of 5 k_i*(Tf-T0) factored | `k0*(-T0 + TfK) + k1*(-T0 + TfK) + k2*(-T0 + TfK) + k3*(-T0 +` | taken | refused | taken |
| 62 | sum of 5 (k_i*Tf - k_i*T0) expanded | `-T0*k0 - T0*k1 - T0*k2 - T0*k3 - T0*k4 + TfK*k0 + TfK*k1 + T` | taken | refused | refused |
| 63 | product of 3 (1+k_i*(Tf-T0)) | `(k0*(-T0 + TfK) + 1)*(k1*(-T0 + TfK) + 1)*(k2*(-T0 + TfK) + ` | taken | refused | taken |
| 64 | product of 3 (1+k_i*Tf-k_i*T0) | `(-T0*k0 + TfK*k0 + 1)*(-T0*k1 + TfK*k1 + 1)*(-T0*k2 + TfK*k2` | taken | refused | refused |
| 65 | (T2-T1)*(T3-T1) | `(-T1 + T2)*(-T1 + T3)` | taken | taken | taken |
| 66 | T2-T1 + T3-Ts | `-T1 + T2 + T3 - Ts` | taken | refused | refused |
| 67 | (T-Ts)/(Tm-Ts) | `(T1 - Ts)/(Tm - Ts)` | taken | taken | taken |
| 68 | T1*T2 - T2*T1 | `0` | no point | taken | taken |
| 69 | T1 + 0*T2 | `T1` | taken | taken | taken |
| 70 | sin2*T1+cos2*T2 point | `T1*sin(x)**2 + T2*cos(x)**2` | taken | refused | refused |
| 71 | Heaviside(T2-T1) | `Heaviside(-T1 + T2)` | taken | taken | taken |
| 72 | T40 - T1 (point less point) | `-T1 + T40` | taken | taken | taken |
| 73 | TF - T1 (degF less degC) | `-T1 + TF` | taken | refused | refused |
| 74 | gx*(T2-T1) | `gx*(-T1 + T2)` | taken | taken | taken |
| 75 | (TfK-T0)*TK/DK | `TK*(-T0 + TfK)/DK` | taken | refused | taken |
| 76 | exp(-Ea/(R*TK))*(T2-T1) | `(-T1 + T2)*exp(-Ea/(Rg*TK))` | taken | taken | taken |
| 77 | 2*T | `2*T1` | refused | refused | refused |
| 78 | alpha*T | `T1*alpha` | refused | refused | refused |
| 79 | T*T | `T1*T2` | refused | refused | refused |
| 80 | T**2 | `T1**2` | refused | refused | refused |
| 81 | 1/T | `1/T1` | refused | refused | refused |
| 82 | exp(T) | `exp(T1/1000)` | refused | refused | refused |
| 83 | sin(T) | `sin(T1)` | refused | refused | refused |
| 84 | Arrhenius degC | `exp(-Ea/(Rg*T1))` | refused | refused | refused |
| 85 | alpha*(T1+dT) | `alpha*(T1 + dT)` | refused | refused | refused |
| 86 | -T | `-T1` | refused | refused | refused |
| 87 | condition T1>300 | `Piecewise((1.0, T1 > 300), (0.0, True))` | refused | refused | refused |
| 88 | T1+TK | `T1 + TK` | refused | refused | refused |
| 89 | one*T1 | `T1*one` | refused | refused | refused |
| 90 | z*T1 | `T1*z` | refused | refused | refused |
| 91 | log(T1-10) | `log(T1 - 10)` | refused | refused | refused |
| 92 | sqrt(T1-400) | `sqrt(T1 - 400)` | refused | refused | refused |
| 93 | acos(T1/300) | `acos(T1/300)` | refused | refused | refused |
| 94 | sin(16 pi T) | `sin(16*pi*T1)` | refused | refused | refused |
| 95 | 1e15+2T | `2*T1 + 1.0e+15` | refused | refused | refused |
| 96 | difference under condition on point | `Piecewise((-T1 + T2, T1 > 25), (0, True))` | refused | refused | refused |
| 97 | regional scaled point | `c*Piecewise((-T1 + T3, x < 0.5), (T1, True))` | refused | refused | refused |
| 98 | taper | `T1*Max(0, x - 0.9)` | refused | refused | refused |
| 99 | (x-0.6)*T | `T1*(x - 0.6)` | refused | refused | refused |
| 100 | one branch scaled | `Piecewise((2*T1, x < 0.5), (T1, True))` | refused | refused | refused |
| 101 | Max(T1,25) | `Max(25, T1)` | refused | refused | refused |
| 102 | T1*(1+1e-9) | `1.000000001*T1` | refused | refused | refused |
| 103 | TfU*T0 | `T0*TfU` | refused | refused | refused |
| 104 | TfK*T1/TK | `T1*TfK/TK` | refused | refused | refused |
| 105 | T1+TfK | `T1 + TfK` | refused | refused | refused |
| 106 | (1+b*TfK)*(TfK-T0) | `(-T0 + TfK)*(TfK*b + 1)` | refused | refused | taken |
| 107 | exp(-Ea/(R*TfC)) | `exp(-Ea/(Rg*TfC))` | refused | refused | refused |
| 108 | gx*T1 | `T1*gx` | refused | refused | refused |
| 109 | VEP yield 0.3*(1+b*T0) | `0.3*T0*b + 0.3` | refused | refused | refused |
| 110 | VEP viscosity 1+b*T0 | `T0*b + 1` | refused | refused | refused |
| 111 | T1*TK/DK | `T1*TK/DK` | refused | refused | refused |
| 112 | 2*T1-T2 | `2*T1 - T2` | taken | refused | refused |
| 113 | T1+T2-T3 | `T1 + T2 - T3` | taken | refused | refused |

strict: truth no point -> taken: 2, truth refused -> refused: 35, truth taken -> refused: 51, truth taken -> taken: 25

fields: truth no point -> taken: 2, truth refused -> refused: 34, truth refused -> taken: 1, truth taken -> refused: 39, truth taken -> taken: 37
