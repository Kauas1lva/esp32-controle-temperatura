// =====================================================================================
// control_core.h  -  Nucleo do sistema de controle digital (Trabalho 4)
// Sem dependencias de Arduino/ESP32: o mesmo codigo roda no ESP32 e no PC (host_sim.cpp).
// Contem: controlador PI discreto (Tustin) + modelos virtuais de planta, sensor e atuador.
// =====================================================================================
#pragma once
#include <cmath>
#include <cstdint>

#ifdef REAL_DOUBLE
typedef double real;     // precisao dupla (para o estudo de precisao numerica)
#else
typedef float real;      // precisao simples (FPU do ESP32)
#endif

namespace core {

// ---------- Parametros fisicos (Trabalhos 1 a 3) ----------
const double RTH = 40.0 / 9.0;                          // resistencia termica [°C/W]
const double CTH = 305.0;                               // capacitancia termica [J/°C]
const double KF  = 0.375;                               // ganho da ventoinha [W/°C]
const double TA  = 25.0;                                // temperatura ambiente [°C]
const double T0  = 65.0;                                // temperatura no ponto de operacao [°C]
const double U0  = 0.5;                                 // comando no ponto de operacao [-]
const double PH  = (T0 - TA) * (1.0 / RTH + KF * U0);   // potencia do aquecedor [W] (= 16,5)
const double TAU = RTH * CTH;                           // constante de tempo [s]  (= 1355,56)
const double KG  = -KF * RTH * (T0 - TA);               // ganho estatico [°C]      (= -66,67)

// ---------- Controlador PI projetado (Trabalho 3) ----------
const double LAMBDA = 100.0;                            // constante de tempo desejada de malha fechada [s]
const double KP = TAU / ((-KG) * LAMBDA);               // ganho proporcional [1/°C]      (= 0,2033)
const double TI = TAU;                                  // tempo integral [s]
const double KI = KP / TI;                              // ganho integral [1/(°C·s)]      (= 1,5e-4)
const double MU_LIM = 0.5;                              // |mu| maximo (u em [0,1] => mu em [-0,5; +0,5])

// ---------- Sensor virtual (DS18B20, 12 bits) ----------
const double Q_SENS = 0.0625;                           // resolucao [°C]
const double T_SENS_MIN = -55.0, T_SENS_MAX = 125.0;    // faixa de medicao [°C]

// Gerador pseudoaleatorio (xorshift32) + Box-Muller: ruido gaussiano reprodutivel
struct Rng {
  uint32_t s;
  Rng() : s(2463534242u) {}
  uint32_t next() { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return s; }
  double uni() { return (next() + 1.0) / 4294967297.0; }
  double gauss() { double u1 = uni(), u2 = uni(); return std::sqrt(-2.0 * std::log(u1)) * std::cos(6.283185307179586 * u2); }
};

struct Config {
  double Ts;          // periodo de amostragem [s]
  bool   nonlinear;   // false: planta linear dos Trabalhos 1-3; true: Equacao 1 (nao linear)
  double noise_std;   // desvio-padrao do ruido do sensor [°C]
  int    delay;       // atraso do sensor em amostras (0 ou 1)
  int    pwm_bits;    // resolucao do PWM do atuador
  bool   antiwindup;  // anti-windup por limitacao (clamping) do integrador
  Config() : Ts(2.0), nonlinear(false), noise_std(0.05), delay(1), pwm_bits(10), antiwindup(true) {}
};

struct Sample {
  uint32_t k;
  real r;            // referencia [°C] (desvio em relacao a T0)
  real theta_meas;   // saida medida pelo sensor virtual [°C] (desvio) = sinal de realimentacao
  real e;            // erro de controle [°C]
  real mu_cmd;       // comando pedido pelo controlador (antes da saturacao)
  real mu_app;       // comando efetivamente aplicado pelo atuador (saturado e quantizado)
  int  duty;         // contagem do PWM
  real theta_true;   // saida real da planta virtual [°C] (desvio)
  real d;            // perturbacao em Ta [°C]
  bool sat;          // true se o comando pedido ultrapassou o limite
};

class Loop {
 public:
  Config cfg;

  void configure(const Config& c) {
    cfg = c;
    a_pl  = (real)std::exp(-cfg.Ts / TAU);          // polo discreto da planta (ZOH)
    b_pl  = (real)KG * (1 - a_pl);                  // ganho discreto da planta (ZOH)
    kits2 = (real)(KI * cfg.Ts / 2.0);              // Ki*Ts/2 (integrador por Tustin)
    kp    = (real)KP;
  }
  void reset() { x = x_prev = I = e_prev = 0; k = 0; rng = Rng(); }

  // Executa UM periodo de amostragem (ordem: sensor -> erro -> PI -> atuador -> planta).
  Sample step(real r, real d) {
    Sample s; s.k = k; s.r = r; s.d = d;

    // 1) Sensor virtual: le a saida da planta (com atraso), soma ruido, satura e quantiza.
    real src = (cfg.delay >= 1) ? x_prev : x;
    double noise = (cfg.noise_std > 0.0) ? cfg.noise_std * rng.gauss() : 0.0;
    double T_abs = T0 + (double)src + noise;
    if (T_abs < T_SENS_MIN) T_abs = T_SENS_MIN;
    if (T_abs > T_SENS_MAX) T_abs = T_SENS_MAX;
    T_abs = std::floor(T_abs / Q_SENS + 0.5) * Q_SENS;
    s.theta_meas = (real)(T_abs - T0);

    // 2) Erro de controle
    s.e = r - s.theta_meas;

    // 3) Controlador PI discreto (Tustin):  mu[k] = -( Kp*e[k] + I[k] )
    //    I[k] = I[k-1] + (Ki*Ts/2) * ( e[k] + e[k-1] )
    real dI = kits2 * (s.e + e_prev);
    real I_new = I + dI;
    real mu_c = -(kp * s.e + I_new);
    real mu_s = mu_c;
    s.sat = false;
    if (mu_c >  (real)MU_LIM) { mu_s =  (real)MU_LIM; s.sat = true; }
    if (mu_c < -(real)MU_LIM) { mu_s = -(real)MU_LIM; s.sat = true; }
    bool freeze = cfg.antiwindup && s.sat && ((mu_c < 0 && dI > 0) || (mu_c > 0 && dI < 0));
    if (!freeze) I = I_new;              // anti-windup: congela o integrador se ele agrava a saturacao
    s.mu_cmd = mu_c;
    e_prev = s.e;

    // 4) Atuador virtual: u = U0 + mu, limitado a [0,1] e quantizado pelo PWM
    int levels = (1 << cfg.pwm_bits) - 1;
    real u = (real)U0 + mu_s;
    s.duty = (int)std::floor(u * levels + 0.5);
    if (s.duty < 0) s.duty = 0;
    if (s.duty > levels) s.duty = levels;
    real u_q = (real)s.duty / (real)levels;
    s.mu_app = u_q - (real)U0;

    // 5) Planta virtual: x = theta = T - T0
    s.theta_true = x;
    real x_next;
    if (!cfg.nonlinear) {
      // Linear (Trabalhos 1-3), ZOH exato: theta[k+1] = a*theta[k] + b*mu[k] + (1-a)*d[k]
      x_next = a_pl * x + b_pl * s.mu_app + (1 - a_pl) * d;
    } else {
      // Nao linear (Equacao 1): Cth dT/dt = Ph - (T-Ta)/Rth - Kf*u*(T-Ta), integrada por Euler em subpassos
      int N = (int)std::ceil(cfg.Ts / 0.05); if (N < 1) N = 1; if (N > 4000) N = 4000;
      real h = (real)(cfg.Ts / N), th = x;
      for (int i = 0; i < N; i++) {
        real dTa = (real)(T0 - TA) + th - d;                   // T - Ta [°C]
        real f = ((real)PH - dTa / (real)RTH - (real)KF * u_q * dTa) / (real)CTH;
        th += h * f;
      }
      x_next = th;
    }
    x_prev = x;
    x = x_next;
    k++;
    return s;
  }

 private:
  real a_pl, b_pl, kits2, kp, x, x_prev, I, e_prev;
  uint32_t k;
  Rng rng;
};

}  // namespace core
