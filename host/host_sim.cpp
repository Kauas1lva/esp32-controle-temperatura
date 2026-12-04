// Simulacao no PC do MESMO nucleo (control_core.h). Gera CSV no mesmo formato do firmware.
// Compilar: g++ -O2 -std=c++11 -I../include host_sim.cpp -o host_sim
// Uso: ./host_sim csv  [nonlinear 0/1] [noise] [Ts] [len_s] [r_step] [t_step] [d_step] [t_dist] [antiwindup]
//      ./host_sim summary
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
#include "control_core.h"
using namespace core;

struct Run { std::vector<Sample> v; double Ts; };

Run simulate(Config cfg, double len, double r_step, double t_step, double d_step, double t_dist) {
  Loop L; L.configure(cfg); L.reset();
  Run out; out.Ts = cfg.Ts;
  for (double t = 0; t <= len + 1e-9; t += cfg.Ts) {
    real r = (t >= t_step) ? (real)r_step : 0;
    real d = (t >= t_dist) ? (real)d_step : 0;
    out.v.push_back(L.step(r, d));
  }
  return out;
}
void metrics(const Run& run, double r_step, double t_step, const char* nome) {
  const std::vector<Sample>& v = run.v; double Ts = run.Ts;
  double yf = 0; int n = 0;
  for (size_t i = v.size() * 9 / 10; i < v.size(); i++) { yf += v[i].theta_true; n++; }
  yf /= n;
  double t10 = -1, t90 = -1, ts = 0, ymax = -1e9;
  for (size_t i = 0; i < v.size(); i++) {
    double t = i * Ts, y = v[i].theta_true;
    if (t < t_step) continue;
    if (t10 < 0 && y >= 0.1 * r_step) t10 = t;
    if (t90 < 0 && y >= 0.9 * r_step) t90 = t;
    if (y > ymax) ymax = y;
    if (std::fabs(y - r_step) > 0.02 * std::fabs(r_step)) ts = t - t_step + Ts;
  }
  printf("%-34s yf=%.4f  ess=%.2f%%  tr=%.0fs  ts(2%% ref)=%.0fs  os=%.2f%%  mu_min=%.3f\n", nome, yf,
         (r_step - yf) / r_step * 100, t90 - t10, ts, std::fmax(0.0, (ymax - yf) / yf * 100), 0.0);
}
int main(int argc, char** argv) {
  if (argc > 1 && !strcmp(argv[1], "summary")) {
    Config c; c.noise_std = 0;
    metrics(simulate(c, 1500, 2, 60, 0, 1e9), 2, 60, "linear, sem ruido, Ts=2 s");
    c.noise_std = 0.05; metrics(simulate(c, 1500, 2, 60, 0, 1e9), 2, 60, "linear, ruido 0,05 C, Ts=2 s");
    c.noise_std = 0; c.nonlinear = true; metrics(simulate(c, 3000, 2, 60, 0, 1e9), 2, 60, "NAO linear (Eq.1), Ts=2 s");
    c.nonlinear = false; c.Ts = 20; metrics(simulate(c, 3000, 2, 60, 0, 1e9), 2, 60, "linear, Ts=20 s");
    c.Ts = 100; metrics(simulate(c, 6000, 2, 60, 0, 1e9), 2, 60, "linear, Ts=100 s");
    c.Ts = 150; metrics(simulate(c, 9000, 2, 60, 0, 1e9), 2, 60, "linear, Ts=150 s");
    c.Ts = 210; metrics(simulate(c, 12000, 2, 60, 0, 1e9), 2, 60, "linear, Ts=210 s");
    return 0;
  }
  Config c;
  c.nonlinear  = argc > 2 ? atoi(argv[2]) != 0 : false;
  c.noise_std  = argc > 3 ? atof(argv[3]) : 0.05;
  c.Ts         = argc > 4 ? atof(argv[4]) : 2.0;
  double len   = argc > 5 ? atof(argv[5]) : 1500;
  double rs    = argc > 6 ? atof(argv[6]) : 2.0;
  double ts_   = argc > 7 ? atof(argv[7]) : 60;
  double ds    = argc > 8 ? atof(argv[8]) : 0;
  double td    = argc > 9 ? atof(argv[9]) : 600;
  c.antiwindup = argc > 10 ? atoi(argv[10]) != 0 : true;
  Run run = simulate(c, len, rs, ts_, ds, td);
  printf("# CFG Ts=%.3f nonlinear=%d noise=%.3f host_sim\n", c.Ts, c.nonlinear, c.noise_std);
  printf("k,t_us,dt_us,exec_us,t_s,r,theta_meas,e,mu_cmd,mu_app,duty,theta_true,d,sat\n");
  for (size_t i = 0; i < run.v.size(); i++) {
    const Sample& s = run.v[i];
    printf("%u,%lld,%lld,0,%.1f,%.4f,%.4f,%.4f,%.5f,%.5f,%d,%.4f,%.3f,%d\n", s.k, (long long)(i * c.Ts * 1e6),
           (long long)(i ? c.Ts * 1e6 : 0), i * c.Ts, (double)s.r, (double)s.theta_meas, (double)s.e, (double)s.mu_cmd,
           (double)s.mu_app, s.duty, (double)s.theta_true, (double)s.d, s.sat ? 1 : 0);
  }
  printf("# END overruns=0\n");
  return 0;
}
