"""Contribuicao de cada efeito (atraso, quantizacao, ruido) na diferenca entre o discretizado ideal e o ESP32.
Replica em Python (double) o algoritmo de control_core.h, incluindo o gerador de ruido xorshift32 + Box-Muller.
Uso: python decomposicao_efeitos.py ensaio_nominal.csv"""
import sys, math
import numpy as np

RTH, CTH, KF, TA, T0, U0 = 40/9, 305.0, 0.375, 25.0, 65.0, 0.5
TAU = RTH*CTH; KG = -KF*RTH*(T0-TA); KP = TAU/(-KG*100.0); KI = KP/TAU
Q = 0.0625; LIM = 0.5

class Rng:
    def __init__(self): self.s = 2463534242
    def nxt(self):
        s = self.s; s ^= (s << 13) & 0xFFFFFFFF; s ^= s >> 17; s ^= (s << 5) & 0xFFFFFFFF; self.s = s; return s
    def uni(self): return (self.nxt() + 1.0) / 4294967297.0
    def gauss(self):
        u1, u2 = self.uni(), self.uni(); return math.sqrt(-2.0*math.log(u1))*math.cos(6.283185307179586*u2)

def simular(delay, noise, qs, qp, Ts=2.0, T=1500.0, dr=2.0, tstep=60.0):
    n = int(T/Ts)+1; a = math.exp(-Ts/TAU); b = KG*(1-a); kits2 = KI*Ts/2
    x = xp = I = ep = 0.0; rng = Rng(); y = np.zeros(n); mu = np.zeros(n)
    for k in range(n):
        t = k*Ts; r = dr if t >= tstep else 0.0
        src = xp if delay else x
        Tabs = T0 + src + (noise*rng.gauss() if noise > 0 else 0.0)
        Tabs = min(max(Tabs, -55.0), 125.0)
        if qs: Tabs = math.floor(Tabs/Q + 0.5)*Q
        e = r - (Tabs - T0)
        dI = kits2*(e + ep); In = I + dI; mc = -(KP*e + In); ms = min(max(mc, -LIM), LIM)
        sat = abs(mc) > LIM
        if not (sat and ((mc < 0 and dI > 0) or (mc > 0 and dI < 0))): I = In
        ep = e
        u = U0 + ms
        if qp: u = math.floor(u*1023 + 0.5)/1023
        mu[k] = u - U0; y[k] = x
        xp = x; x = a*x + b*mu[k]
    return np.arange(n)*Ts, y, mu

def metricas(t, y, dr=2.0, tstep=60.0):
    yf = y[int(0.9*len(y)):].mean(); m = t >= tstep; tt = t[m]-tstep; yy = y[m]
    tr = tt[np.argmax(yy >= 0.9*dr)] - tt[np.argmax(yy >= 0.1*dr)]
    fora = np.where(np.abs(yy-yf) > 0.02*abs(yf))[0]; ts = tt[fora[-1]+1] if len(fora) else 0.0
    return yf, tr, ts, max(0.0, (yy.max()-yf)/yf*100)

casos = [("A. Discreto ideal (sem atraso, ruido nem quantizacao)", dict(delay=0, noise=0.0, qs=False, qp=False)),
         ("B. A + atraso de 1 amostra", dict(delay=1, noise=0.0, qs=False, qp=False)),
         ("C. B + quantizacao (sensor e PWM)", dict(delay=1, noise=0.0, qs=True, qp=True)),
         ("D. C + ruido 0,05 C (modelo completo)", dict(delay=1, noise=0.05, qs=True, qp=True))]
res = [(nome,)+simular(**kw) for nome, kw in casos]
tA, yA, _ = res[0][1:]
esp = None
if len(sys.argv) > 1:
    rows = []; hdr = None
    for ln in open(sys.argv[1], encoding="utf-8", errors="ignore"):
        ln = ln.strip()
        if ln.startswith("k,"): hdr = ln.split(",")
        elif ln and not ln.startswith("#"):
            try: rows.append([float(v) for v in ln.split(",")])
            except ValueError: pass
    D = np.array(rows); esp = D[:, hdr.index("theta_true")]
print("%-55s %8s %7s %9s %8s %12s %12s" % ("Caso", "final", "tr[s]", "ts(final)", "os[%]", "RMS vs A", "max vs A"))
for nome, t, y, mu in res:
    yf, tr, ts, os_ = metricas(t, y)
    print("%-55s %8.4f %7.0f %9.0f %8.2f %12.4f %12.4f" % (nome, yf, tr, ts, os_, np.sqrt(np.mean((y-yA)**2)), np.max(np.abs(y-yA))))
if esp is not None:
    n = min(len(esp), len(yA)); yf, tr, ts, os_ = metricas(np.arange(n)*2.0, esp[:n])
    print("%-55s %8.4f %7.0f %9.0f %8.2f %12.4f %12.4f" % ("ESP32 (registro)", yf, tr, ts, os_, np.sqrt(np.mean((esp[:n]-yA[:n])**2)), np.max(np.abs(esp[:n]-yA[:n]))))
    yD = res[3][2]
    print("Modelo completo (D) x ESP32: RMS = %.5f C, maximo = %.5f C" % (np.sqrt(np.mean((esp[:n]-yD[:n])**2)), np.max(np.abs(esp[:n]-yD[:n]))))
