"""Analise do ensaio do Trabalho 4: compara (1) sistema continuo do Trabalho 3, (2) sistema discretizado previsto
e (3) o registro obtido no ESP32. Calcula metricas e estatisticas de periodicidade.
Uso:  python analyze.py ensaio_nominal.csv --out fig_nominal
Requer: numpy, matplotlib  (pip install numpy matplotlib)
"""
import argparse, math
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# ---- parametros do projeto (Trabalhos 1 a 3) ----
RTH, CTH, KF, TA, T0, U0 = 40/9, 305.0, 0.375, 25.0, 65.0, 0.5
TAU = RTH*CTH; KG = -KF*RTH*(T0-TA)
LAMBDA = 100.0; KP = TAU/(-KG*LAMBDA); KI = KP/TAU; MU_LIM = 0.5

ap = argparse.ArgumentParser(); ap.add_argument("csv"); ap.add_argument("--out", default="analise")
args = ap.parse_args()

meta, rows, header, end = [], [], None, ""
for ln in open(args.csv, encoding="utf-8", errors="ignore"):
    ln = ln.strip()
    if not ln: continue
    if ln.startswith("#"):
        meta.append(ln)
        if ln.startswith("# END"): end = ln
    elif ln.startswith("k,"): header = ln.split(",")
    else:
        try: rows.append([float(x) for x in ln.split(",")])
        except ValueError: pass
D = np.array(rows); col = {h: D[:, i] for i, h in enumerate(header)}
t = col["t_s"]; r = col["r"]; Ts = t[1]-t[0]
ym, yt, e, mu_c, mu_a, d = col["theta_meas"], col["theta_true"], col["e"], col["mu_cmd"], col["mu_app"], col["d"]
istep = np.argmax(r != 0); tstep = t[istep]; ramp = r[-1] if r[-1] != 0 else r.max()

# ---- (1) continuo (Trabalho 3): Y/R = 0,01/(s+0,01) apos o cancelamento polo-zero ----
y_cont = np.where(t >= tstep, ramp*(1-np.exp(-(t-tstep)/LAMBDA)), 0.0)

# ---- (2) discretizado previsto: mesma equacao de diferencas, sem ruido, sem atraso, sem quantizacao ----
a_pl = math.exp(-Ts/TAU); b_pl = KG*(1-a_pl); kits2 = KI*Ts/2
x = 0.0; I = 0.0; ep = 0.0; y_disc = np.zeros_like(t); mu_disc = np.zeros_like(t)
for k in range(len(t)):
    y_disc[k] = x; ek = r[k]-x
    dI = kits2*(ek+ep); In = I+dI; mc = -(KP*ek+In); ms = min(max(mc, -MU_LIM), MU_LIM)
    if not (abs(mc) > MU_LIM and ((mc < 0 and dI > 0) or (mc > 0 and dI < 0))): I = In
    ep = ek; mu_disc[k] = ms
    x = a_pl*x + b_pl*ms + (1-a_pl)*d[k]

# ---- metricas ----
def metr(y, nome):
    n = len(y); yf = np.mean(y[int(0.9*n):])
    m = t >= tstep; tt = t[m]-tstep; yy = y[m]
    def first(c): 
        i = np.argmax(c); return tt[i] if c.any() else float("nan")
    t10, t90 = first(yy >= 0.1*ramp), first(yy >= 0.9*ramp)
    def settle(base):
        out = np.where(np.abs(yy-base) > 0.02*abs(base))[0]
        return 0.0 if len(out) == 0 else (tt[out[-1]+1] if out[-1]+1 < len(tt) else float("nan"))
    return dict(nome=nome, final=yf, ess=ramp-yf, ess_pct=(ramp-yf)/ramp*100, tr=t90-t10,
                ts_ref=settle(ramp), ts_final=settle(yf), os=max(0.0, (yy.max()-yf)/abs(yf)*100))
M = [metr(y_cont, "continuo (T3)"), metr(y_disc, "discretizado previsto"),
     metr(yt, "ESP32 - saida real da planta"), metr(ym, "ESP32 - saida medida (sensor)")]
print("\n==== Metricas (referencia %.2f C no instante %.0f s; Ts = %.3f s) ====" % (ramp, tstep, Ts))
print("%-32s %9s %9s %9s %9s %11s %12s %8s" % ("", "final[C]", "ess[C]", "ess[%]", "tr[s]", "ts(ref)[s]", "ts(final)[s]", "os[%]"))
for m in M:
    print("%-32s %9.4f %9.4f %9.2f %9.0f %11.0f %12.0f %8.2f" % (m["nome"], m["final"], m["ess"], m["ess_pct"], m["tr"], m["ts_ref"], m["ts_final"], m["os"]))
print("\nDiferenca ESP32 x discretizado previsto (saida real): RMS = %.4f C, maximo = %.4f C" % (
    np.sqrt(np.mean((yt-y_disc)**2)), np.max(np.abs(yt-y_disc))))
print("Diferenca discretizado x continuo: RMS = %.4f C, maximo = %.4f C" % (
    np.sqrt(np.mean((y_disc-y_cont)**2)), np.max(np.abs(y_disc-y_cont))))
print("Esforco de controle: mu pedido min = %.3f, mu aplicado min = %.3f, amostras saturadas = %d" % (mu_c.min(), mu_a.min(), int(col["sat"].sum())))

# ---- periodicidade ----
dt = col["dt_us"][1:]/1e6
if dt.size and dt.max() > 0:
    print("Periodo medido: media = %.6f s, desvio = %.6f s, minimo = %.6f s, maximo = %.6f s (nominal %.3f s)" % (dt.mean(), dt.std(), dt.min(), dt.max(), Ts))
    print("Tempo de execucao do passo de controle: media = %.1f us, maximo = %.0f us" % (col["exec_us"].mean(), col["exec_us"].max()))
print(end or "# (sem linha de fim)")

# ---- graficos ----
fig, ax = plt.subplots(figsize=(9, 4.6))
ax.plot(t, r, "k:", lw=1.2, label="referencia r(t)")
ax.plot(t, y_cont, "b-", lw=2, label="continuo (Trabalho 3)")
ax.plot(t, y_disc, "g--", lw=2, label="discretizado previsto (Tustin, Ts=%.1f s)" % Ts)
ax.plot(t, yt, "r-", lw=1.4, label="ESP32: saida real da planta virtual")
ax.plot(t, ym, ".", color="orange", ms=3, label="ESP32: saida medida (sensor virtual)")
ax.set_xlabel("Tempo [s]"); ax.set_ylabel("theta(t) = T(t) - T0 [C]"); ax.grid(alpha=.3); ax.legend(fontsize=8)
ax.set_title("Resposta a referencia em degrau de %.1f C" % ramp)
fig.tight_layout(); fig.savefig(args.out + "_saida.png", dpi=170); plt.close(fig)

fig, axs = plt.subplots(2, 1, figsize=(9, 6), sharex=True)
axs[0].plot(t, mu_disc, "g--", lw=2, label="mu previsto (discretizado)"); axs[0].plot(t, mu_c, "r-", lw=1.2, label="mu pedido (ESP32)")
axs[0].plot(t, mu_a, "b-", lw=1.2, label="mu aplicado (ESP32)"); axs[0].axhline(-MU_LIM, color="k", lw=.8); axs[0].axhline(MU_LIM, color="k", lw=.8)
axs[0].set_ylabel("mu(t) [-]"); axs[0].legend(fontsize=8); axs[0].grid(alpha=.3)
axs[1].plot(t, e, "m-", lw=1.2, label="erro e(t) = r - theta_medido"); axs[1].set_ylabel("e(t) [C]"); axs[1].set_xlabel("Tempo [s]")
axs[1].legend(fontsize=8); axs[1].grid(alpha=.3)
fig.tight_layout(); fig.savefig(args.out + "_controle.png", dpi=170); plt.close(fig)

if dt.size and dt.max() > 0:
    fig, ax = plt.subplots(figsize=(7, 3.6)); ax.plot(col["k"][1:], (dt-Ts)*1e3, lw=.9)
    ax.set_xlabel("amostra k"); ax.set_ylabel("periodo medido - Ts [ms]"); ax.grid(alpha=.3); ax.set_title("Regularidade do periodo de amostragem")
    fig.tight_layout(); fig.savefig(args.out + "_jitter.png", dpi=170); plt.close(fig)
print("Graficos salvos com prefixo:", args.out)
