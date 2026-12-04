// =====================================================================================
// main.cpp - Trabalho 4: controlador PI digital no ESP32 + planta/sensor/atuador virtuais
// A logica de controle e os modelos estao em include/control_core.h (mesmas equacoes do relatorio).
// Este arquivo cuida de: periodicidade (esp_timer), perfil de ensaio, comandos e registro serial.
// =====================================================================================
#include <Arduino.h>
#include "esp_timer.h"
#include "control_core.h"

#define LED_PIN 2        // LED azul da maioria das placas DevKit: mostra o PWM do atuador (opcional)
#define USE_LED_PWM 1

static core::Loop   ctl;
static core::Config cfg;
static esp_timer_handle_t timer = nullptr;

// ---- Sincronizacao com o timer (periodo de amostragem) ----
static volatile bool     tick_pending = false;
static volatile int64_t  tick_us = 0;       // instante do disparo (base de tempo do ESP32)
static volatile uint32_t overruns = 0;      // disparos perdidos (amostra anterior nao terminou)

// ---- Perfil de ensaio (alteravel por comandos seriais) ----
static float R_STEP = 2.0f;    // amplitude do degrau de referencia [°C]
static float T_STEP = 60.0f;   // instante do degrau [s]
static float D_STEP = 0.0f;    // amplitude do degrau de perturbacao em Ta [°C]
static float T_DIST = 600.0f;  // instante da perturbacao [s]
static float RUN_LEN = 1500.0f;// duracao do ensaio [s]

static bool running = false;
static uint32_t k = 0;
static int64_t last_tick_us = 0;
static String rx;

// Chamado pelo timer a cada Ts: so marca a amostra e guarda o instante (execucao curta).
static void on_timer(void*) {
  if (tick_pending) overruns++;
  tick_us = esp_timer_get_time();
  tick_pending = true;
}

static void led_write(int duty) {
#if USE_LED_PWM
  #if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 3
    ledcWrite(LED_PIN, duty);
  #else
    ledcWrite(0, duty);
  #endif
#endif
}

static void print_cfg() {
  Serial.printf("# CFG Ts=%.3f nonlinear=%d noise=%.4f delay=%d pwm_bits=%d antiwindup=%d real=%s "
                "Kp=%.6f Ti=%.3f Ki=%.6e R=%.3f t_step=%.1f D=%.3f t_dist=%.1f len=%.1f\n",
                cfg.Ts, cfg.nonlinear, cfg.noise_std, cfg.delay, cfg.pwm_bits, cfg.antiwindup,
                sizeof(real) == 4 ? "float" : "double", core::KP, core::TI, core::KI,
                R_STEP, T_STEP, D_STEP, T_DIST, RUN_LEN);
}

static void start_run() {
  ctl.configure(cfg);
  ctl.reset();
  k = 0; overruns = 0; tick_pending = false; last_tick_us = 0;
  print_cfg();
  Serial.println("k,t_us,dt_us,exec_us,t_s,r,theta_meas,e,mu_cmd,mu_app,duty,theta_true,d,sat");
  running = true;
  esp_timer_stop(timer);
  esp_timer_start_periodic(timer, (uint64_t)(cfg.Ts * 1e6));
  tick_us = esp_timer_get_time();
  tick_pending = true;                   // amostra k=0 executa imediatamente (t = 0)
}

static void stop_run(bool finished) {
  esp_timer_stop(timer);
  running = false; tick_pending = false;
  led_write(0);
  Serial.printf("# END %s overruns=%lu\n", finished ? "ok" : "stop", (unsigned long)overruns);
}

static void handle_cmd(String s) {
  s.trim();
  if (s.length() == 0) return;
  if (s == "stop") { if (running) stop_run(false); return; }
  if (running) { Serial.println("# ocupado: envie 'stop' antes de alterar parametros"); return; }
  if (s == "go") { start_run(); return; }
  if (s == "?") { print_cfg(); return; }
  char c = s.charAt(0);
  float v = s.substring(1).toFloat();
  switch (c) {
    case 'T': if (v > 0.05f) cfg.Ts = v; break;                 // periodo de amostragem [s]
    case 'n': cfg.noise_std = v; break;                         // ruido do sensor [°C]
    case 'm': cfg.nonlinear = (v != 0); break;                  // modelo da planta: 0 linear, 1 nao linear
    case 'e': cfg.delay = (v >= 1) ? 1 : 0; break;              // atraso do sensor (amostras)
    case 'a': cfg.antiwindup = (v != 0); break;                 // anti-windup liga/desliga
    case 'r': R_STEP = v; break;                                // degrau de referencia [°C]
    case 's': T_STEP = v; break;                                // instante do degrau [s]
    case 'd': D_STEP = v; break;                                // degrau de perturbacao em Ta [°C]
    case 'w': T_DIST = v; break;                                // instante da perturbacao [s]
    case 'L': RUN_LEN = v; break;                               // duracao do ensaio [s]
    default: Serial.println("# comando desconhecido"); return;
  }
  Serial.print("# OK "); print_cfg();
}

void setup() {
  Serial.begin(115200);
  delay(300);
#if USE_LED_PWM
  #if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 3
    ledcAttach(LED_PIN, 5000, 10);
  #else
    ledcSetup(0, 5000, 10); ledcAttachPin(LED_PIN, 0);
  #endif
#endif
  esp_timer_create_args_t args = {};
  args.callback = &on_timer;
  args.name = "ctrl_ts";
  esp_timer_create(&args, &timer);
  Serial.println("# READY - Trabalho 4 (PI digital, Tustin). Comandos: go, stop, ?, T<s>, n<C>, m<0|1>, e<0|1>, a<0|1>, r<C>, s<s>, d<C>, w<s>, L<s>");
  print_cfg();
}

void loop() {
  // Recebe comandos pela serial (sem bloquear)
  while (Serial.available()) {
    char ch = (char)Serial.read();
    if (ch == '\n' || ch == '\r') { handle_cmd(rx); rx = ""; }
    else if (rx.length() < 40) rx += ch;
  }

  // Executa uma amostra do controlador a cada disparo do timer
  if (running && tick_pending) {
    int64_t now = tick_us;
    tick_pending = false;
    float t_s = (float)((double)k * cfg.Ts);
    float r = (t_s >= T_STEP) ? R_STEP : 0.0f;       // referencia
    float d = (t_s >= T_DIST) ? D_STEP : 0.0f;       // perturbacao em Ta

    int64_t t_a = esp_timer_get_time();
    core::Sample s = ctl.step(r, d);                 // sensor -> erro -> PI -> atuador -> planta
    int64_t exec_us = esp_timer_get_time() - t_a;
    led_write(s.duty);

    int64_t dt_us = (k == 0) ? 0 : (now - last_tick_us);
    last_tick_us = now;
    Serial.printf("%lu,%lld,%lld,%lld,%.1f,%.4f,%.4f,%.4f,%.5f,%.5f,%d,%.4f,%.3f,%d\n",
                  (unsigned long)k, (long long)now, (long long)dt_us, (long long)exec_us, t_s,
                  (double)s.r, (double)s.theta_meas, (double)s.e, (double)s.mu_cmd, (double)s.mu_app,
                  s.duty, (double)s.theta_true, (double)s.d, s.sat ? 1 : 0);
    k++;
    if (t_s >= RUN_LEN) stop_run(true);
  }
  delay(1);
}
