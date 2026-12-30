/* PC-only check of the DSP: frequency response, gain cap and limiter ceiling. */
#include <stdio.h>
#include "dsp.h"
static int fails;
static double level(at_params p, double f, double amp, double rate, double *peak) {
    at_dsp d; at_init(&d, rate); at_set(&d, &p);
    double sum = 0, pk = 0; int n = (int)rate * 2, half = n / 2;
    for (int i = 0; i < n; i++) {
        double y = at_tick(&d, (float)(amp * sin(2 * 3.14159265358979 * f * i / rate)));
        if (fabs(y) > pk) pk = fabs(y);
        if (i >= half) sum += y * y;
    }
    if (peak) *peak = pk;
    return 20 * log10(sqrt(sum / half) * sqrt(2.0) / amp);
}
static void want(const char *n, double got, double exp, double tol) {
    int ok = fabs(got - exp) <= tol; if (!ok) fails++;
    printf("%-34s %7.2f (esperado %6.2f) %s\n", n, got, exp, ok ? "OK" : "FALHOU");
}
int main(void) {
    at_params z = {AT_MAGIC, 1, 0, 0, 0, 0, 0, 0}, p; double pk;
    want("neutro 1k", level(z, 1000, .1, 44100, 0), 0, .02);
    p = z; p.bass = 8;    want("graves +8 em 40Hz", level(p, 40, .05, 44100, 0), 8, .4);
                          want("graves +8 em 5kHz", level(p, 5000, .05, 44100, 0), 0, .2);
    p = z; p.bass = -8;   want("graves -8 em 40Hz", level(p, 40, .05, 44100, 0), -8, .4);
    p = z; p.mid = 8;     want("medios +8 em 1kHz", level(p, 1000, .05, 44100, 0), 8, .1);
    p = z; p.treble = 8;  want("agudos +8 em 15kHz", level(p, 15000, .05, 44100, 0), 8, .4);
                          want("agudos +8 em 100Hz", level(p, 100, .05, 44100, 0), 0, .2);
    p = z; p.gain = 6;    want("ganho +6", level(p, 1000, .05, 44100, 0), 6, .05);
    p = z; p.gain = 60;   want("ganho 60 pedido -> teto 6", level(p, 1000, .05, 44100, 0), 6, .05);
    p = z; p.gain = -12;  want("ganho -12", level(p, 1000, .5, 44100, 0), -12, .05);
    p = z; p.gain = -60;  want("ganho -60 pedido -> -12", level(p, 1000, .5, 44100, 0), -12, .05);
    p = z; p.gain = NAN;  want("ganho invalido -> 0", level(p, 1000, .05, 44100, 0), 0, .05);
    p = z; p.gain = 6; p.bass = 8; p.mid = 8; p.treble = 8;
    double rates[4] = {8000, 22050, 44100, 48000}, fr[4] = {50, 200, 1000, 3000};
    for (int r = 0; r < 4; r++) for (int f = 0; f < 4; f++) {
        level(p, fr[f], 1.0, rates[r], &pk);
        if (!(pk <= AT_CEIL + 1e-4)) { fails++; printf("limitador passou: %f\n", pk); }
    }
    puts(fails ? "RESULTADO: FALHAS" : "RESULTADO: tudo OK (limitador nunca passou do teto)");
    return fails != 0;
}
