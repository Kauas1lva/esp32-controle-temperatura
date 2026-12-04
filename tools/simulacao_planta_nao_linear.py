"""Simulacao em Python da planta nao linear (Equacao 1) com o PI digital (Ts = 2 s, sem ruido).
Uso: python simulacao_planta_nao_linear.py [Ti]   (Ti padrao = tau = 1355,56 s; com 739.4 reproduz o ajuste citado na Secao 9.3)"""
import numpy as np
Rth, Cth, Kf, Ta, T0, U0 = 40/9, 305.0, 0.375, 25.0, 65.0, 0.5
Ph = (T0-Ta)*(1/Rth + Kf*U0)
tau, K = Rth*Cth, -Kf*Rth*(T0-Ta)
import sys
TI = float(sys.argv[1]) if len(sys.argv)>1 else tau
Kp = tau/(abs(K)*100); Ki = Kp/TI
print("Ph", Ph, "| modelo T1-T3: tau", round(tau,1), "K", round(K,2))
Gt = 1/Rth + Kf*U0
print("linearizacao completa (Taylor) no ponto U0: tau", round(Cth/Gt,1), "K", round(-Kf*(T0-Ta)/Gt,2))

def run(plant, Ts=2.0, dr=2.0, T=4000, sub=40, noise=0.0, quant=0.0, seed=1):
    rng = np.random.default_rng(seed)
    n = int(T/Ts); h = Ts/sub
    T_pl = T0; theta_lin = 0.0; z = 0.0
    tt = np.arange(n)*Ts; yy = np.zeros(n); mm = np.zeros(n)
    for k in range(n):
        meas = (T_pl if plant=='nl' else T0+theta_lin) + noise*rng.standard_normal()
        if quant: meas = round(meas/quant)*quant
        e = (T0+dr) - meas
        u_c = -(Kp*e + z)                      # mu pedido
        mu = np.clip(u_c, -0.5, 0.5)
        if not ((u_c < -0.5 and e > 0) or (u_c > 0.5 and e < 0)):
            z += Ki*e*Ts*(1)                   # BE (integrador)
        yy[k] = (T_pl if plant=='nl' else T0+theta_lin) - T0; mm[k] = mu
        for _ in range(sub):                   # planta continua (ZOH em u)
            if plant == 'nl':
                u = U0 + mu
                T_pl += h*(Ph - (T_pl-Ta)/Rth - Kf*u*(T_pl-Ta))/Cth
            else:
                theta_lin += h*(K*mu - theta_lin)/tau
    return tt, yy, mm
def met(t, y, dr):
    out = np.where(np.abs(y-dr) > 0.02*dr)[0]
    ts = t[out[-1]+1] if len(out) and out[-1]+1 < len(t) else (t[-1] if len(out) else 0)
    return ts, max(0, (y.max()-dr)/dr*100), y[-1]
for nome, pl in (("linear T1-T3", "lin"), ("nao linear (Eq.1)", "nl")):
    t, y, m = run(pl)
    ts, os_, yf = met(t, y, 2.0)
    print(f"{nome}: ts={ts:.0f}s os={os_:.2f}% yf={yf:.3f} mu_min={m.min():.3f}")
t, y, m = run("lin", noise=0.05, quant=0.0625); print("linear + ruido 0,05 C + quantizacao 0,0625:", "rms(y-ref) final 500s=", np.std(y[-250:]).round(4), "mu std", np.std(m[-250:]).round(4))
