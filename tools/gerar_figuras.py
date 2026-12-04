"""Gera os diagramas (Figuras 1 e 2) e o grafico de estabilidade em funcao de Ts (Figura 3) do relatorio do Trabalho 4.
Uso: python gerar_figuras.py  (cria fig_arquitetura4.png, fig_fluxo4.png e fig_ts4.png na pasta atual; requer numpy e matplotlib)"""
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle
plt.rcParams.update({"font.size": 10})
Rth,Cth,Kf,Ta,T0=40/9,305.0,0.375,25.0,65.0
tau=Rth*Cth; K=-Kf*Rth*(T0-Ta); Kp=tau/(-K*100.0); Ki=Kp/tau

def box(ax,x,y,w,h,txt,fc,ec,dashed=False,fs=9.5):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle="round,pad=0.02,rounding_size=0.08",lw=1.8,ec=ec,fc=fc,ls="--" if dashed else "-"))
    ax.text(x+w/2,y+h/2,txt,ha="center",va="center",fontsize=fs,weight="bold",color="#1F3864")
def arr(ax,x1,y1,x2,y2,txt=None,dy=0.14,dx=0,color="#333",ls="-"):
    ax.add_patch(FancyArrowPatch((x1,y1),(x2,y2),arrowstyle="-|>",mutation_scale=14,lw=1.6,color=color,ls=ls))
    if txt: ax.text((x1+x2)/2+dx,(y1+y2)/2+dy,txt,ha="center",va="bottom",fontsize=9)

# ---------- FIG 1: arquitetura ----------
fig,ax=plt.subplots(figsize=(12.5,6)); ax.set_xlim(0,14); ax.set_ylim(0,7); ax.axis("off")
ax.add_patch(FancyBboxPatch((0.3,1.2),10.6,5.2,boxstyle="round,pad=0.02,rounding_size=0.15",lw=2.4,ec="#C00000",fc="#FFF5F5"))
ax.text(0.55,6.1,"MICROCONTROLADOR FÍSICO — ESP32 DevKit (executa tudo o que está dentro desta caixa)",fontsize=10,weight="bold",color="#C00000",va="center")
box(ax,0.7,4.2,2.0,1.1,"Timer periódico\nesp_timer\nTs = 2 s","#FFE699","#BF9000")
box(ax,0.7,2.3,2.0,1.1,"Perfil de ensaio\nr(t), d(t)","#FFE699","#BF9000")
ax.add_patch(Circle((3.6,2.85),0.27,lw=1.6,ec="#2F5496",fc="white")); ax.text(3.6,2.85,"+ −",ha="center",va="center",fontsize=10,weight="bold",color="#2F5496")
box(ax,4.3,2.25,2.2,1.2,"Controlador PI\n(Tustin)\nμ[k]=μ[k−1]−q0·e[k]+q1·e[k−1]","#FCE4D6","#C55A11",fs=8.3)
box(ax,7.0,2.25,1.7,1.2,"Atuador virtual\nsat. [0,1] + PWM 10 bits","#E8E8E8","#595959",True,fs=8.3)
box(ax,9.0,2.25,1.7,1.2,"Planta virtual\nθ[k+1]=a·θ[k]+b·μ+(1−a)·d","#E8E8E8","#595959",True,fs=7.6)
box(ax,6.4,4.2,2.6,1.1,"Sensor virtual (DS18B20)\natraso 1 amostra, ruído,\nquantização 0,0625 °C","#E8E8E8","#595959",True,fs=8.3)
arr(ax,2.7,2.85,3.33,2.85,"r",dy=0.12); arr(ax,3.87,2.85,4.3,2.85,"e[k]",dy=0.12)
arr(ax,6.5,2.85,7.0,2.85,"μ",dy=0.12); arr(ax,8.7,2.85,9.0,2.85,None); ax.text(8.85,3.62,"μ_app",ha="center",fontsize=9)
ax.plot([10.7,10.7],[2.85,4.75],color="#333",lw=1.6); arr(ax,10.7,4.75,9.0,4.75,"θ[k]",dy=0.1)
arr(ax,6.4,4.75,5.9,4.75); ax.plot([5.9,3.6],[4.75,4.75],color="#333",lw=1.6)
arr(ax,3.6,4.75,3.6,3.12,"θ_meas (realimentação)",dx=1.0,dy=0.1)
arr(ax,1.7,4.2,1.7,3.4,"dispara\na amostra",dx=0.55,dy=-0.2,color="#BF9000")
ax.plot([1.7,1.7],[2.3,1.6],color="#7F6000",lw=1.5); ax.plot([1.7,9.85],[1.6,1.6],color="#7F6000",lw=1.5); arr(ax,9.85,1.6,9.85,2.25,None,color="#7F6000"); ax.text(5.5,1.68,"d (perturbação em Ta)",fontsize=8.5,ha="center",color="#7F6000")
ax.text(5.6,0.75,"Legenda: caixas contínuas = lógica executada no ESP32; tracejadas = modelos virtuais (também executados no ESP32)",fontsize=8,ha="center",color="#444")
# PC
box(ax,11.5,2.2,2.2,1.5,"Computador (PC)\nlogger.py\nanalyze.py","#DCE6F5","#2F5496",fs=9.5)
arr(ax,10.9,3.0,11.5,3.0,None,color="#2F5496"); ax.text(11.2,1.75,"USB-serial\nCSV, 115200 bps",ha="center",fontsize=8,color="#2F5496")
plt.tight_layout(); plt.savefig("fig_arquitetura4.png",dpi=200,bbox_inches="tight",facecolor="white"); plt.close()

# ---------- FIG 2: fluxo do firmware ----------
fig,ax=plt.subplots(figsize=(11,3.9)); ax.set_xlim(0,14); ax.set_ylim(0,4.6); ax.axis("off")
steps=[("1. Timer\n(esp_timer)\nmarca tick","#FFE699","#BF9000"),("2. Sensor\nvirtual\nθ_meas","#E8E8E8","#595959"),("3. Erro\ne = r − θ_meas","#DCE6F5","#2F5496"),
       ("4. PI Tustin\nμ_cmd","#FCE4D6","#C55A11"),("5. Saturação +\nanti-windup","#FCE4D6","#C55A11"),("6. PWM 10 bits\nμ_app","#E8E8E8","#595959"),
       ("7. Planta\nvirtual\nθ[k+1]","#E8E8E8","#595959")]
x=0.2
for i,(t,fc,ec) in enumerate(steps):
    box(ax,x,1.9,1.75,1.4,t,fc,ec,dashed=(fc=="#E8E8E8"),fs=8.6)
    if i<len(steps)-1: arr(ax,x+1.75,2.6,x+1.98,2.6)
    x+=1.98
box(ax,4.0,0.2,6.0,0.9,"8. Registro serial (CSV): k, t_us, dt_us, exec_us, r, θ_meas, e, μ_cmd, μ_app, duty, θ_true, d, sat","#E2EFDA","#548235",fs=8.6)
ax.add_patch(FancyArrowPatch((13.0,1.9),(10.0,0.8),arrowstyle="-|>",mutation_scale=14,lw=1.6,color="#548235"))
ax.text(7.0,4.0,"Uma amostra (executada a cada Ts = 2 s; duração medida ≈ 125 µs)",ha="center",fontsize=10,weight="bold")
plt.tight_layout(); plt.savefig("fig_fluxo4.png",dpi=200,bbox_inches="tight",facecolor="white"); plt.close()

# ---------- FIG 3: polos em funcao de Ts ----------
Tsv=np.linspace(0.5,260,2600); mods={0:[],1:[]}
for T in Tsv:
    a=np.exp(-T/tau); b=K*(1-a); q0=-(Kp+Ki*T/2); q1=Kp-Ki*T/2
    for d in (0,1):
        base=np.polymul([1,-1],[1,-a]); bz=np.concatenate([[0],b*np.array([q0,q1])])
        if d: base=np.polymul([1,0],base); bz=np.concatenate([[0],bz])
        r=np.roots(base+bz); r=r[np.abs(r-a)>1e-6] if True else r
        mods[d].append(np.abs(r).max())
fig,ax=plt.subplots(figsize=(8.5,4.2))
ax.plot(Tsv,mods[0],"b-",lw=2,label="sem atraso no sensor"); ax.plot(Tsv,mods[1],"r-",lw=2,label="com atraso de 1 amostra (caso implementado)")
ax.axhline(1,color="k",lw=1); ax.axvline(2,color="g",ls=":"); ax.text(3,0.45,"Ts adotado = 2 s",color="g",fontsize=9)
ax.axvline(25.5,color="r",ls="--",lw=1); ax.text(26.5,0.1,"oscilatório\n(Ts≈25,5 s)",color="r",fontsize=8)
ax.axvline(100.5,color="r",ls="--",lw=1); ax.text(101.5,0.1,"instável\n(Ts≈100 s)",color="r",fontsize=8)
ax.axvline(200.5,color="b",ls="--",lw=1); ax.text(201.5,0.1,"instável\n(Ts≈200 s)",color="b",fontsize=8)
ax.set_xlabel("Período de amostragem Ts [s]"); ax.set_ylabel("Maior módulo dos polos de malha fechada (|z|)"); ax.set_ylim(0,1.3); ax.grid(alpha=.3); ax.legend(fontsize=8,loc="upper left")
ax.set_title("Estabilidade da malha discreta em função de Ts (exceto o polo cancelado em z = 0,9985)",fontsize=9)
plt.tight_layout(); plt.savefig("fig_ts4.png",dpi=200); plt.close(); print("ok")
