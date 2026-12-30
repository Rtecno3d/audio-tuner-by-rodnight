/* Audio Tuner by Rodnight - 3-band EQ + capped gain + look-ahead limiter (one channel). */
#ifndef AT_DSP_H
#define AT_DSP_H
#include <math.h>
#include <stdint.h>
#include <string.h>

#define AT_MAGIC 0x314E5441u   /* "ATN1" */
#define AT_EQ_MAX 8.0f         /* dB, each band */
#define AT_GAIN_MAX 6.0f       /* dB, hard cap: enforced here no matter what the settings file says */
#define AT_GAIN_MIN -12.0f     /* dB, for units whose sound distorts */
#define AT_CEIL 0.97f          /* limiter ceiling */
#define AT_LOOK 64             /* look-ahead samples */

typedef struct { uint32_t magic, seq; float bass, mid, treble, gain; uint32_t r0, r1; } at_params; /* 32 bytes */

typedef struct { double b0, b1, b2, a1, a2, z1, z2; } at_biquad;

typedef struct {
    double rate;
    at_params cur;
    int flat;
    at_biquad q[3];
    double pre;
    float delay[AT_LOOK];
    int pos, hold;
    float env, target, att, rel;
} at_dsp;

static float at_clamp(float v, float lo, float hi) {
    if (!(v >= lo)) return v < lo ? lo : 0.0f;   /* NaN -> 0 */
    return v > hi ? hi : v;
}

static void at_norm(at_biquad *q, double b0, double b1, double b2, double a0, double a1, double a2) {
    q->b0 = b0 / a0; q->b1 = b1 / a0; q->b2 = b2 / a0; q->a1 = a1 / a0; q->a2 = a2 / a0;
}

static void at_shelf(at_biquad *q, double rate, double f, double db, int high) {
    double A = pow(10.0, db / 40.0), w = 2.0 * 3.14159265358979 * f / rate;
    double c = cos(w), al = sin(w) / 2.0 * sqrt(2.0), k = 2.0 * sqrt(A) * al, s = high ? -1.0 : 1.0;
    at_norm(q, A * ((A + 1) - s * (A - 1) * c + k), s * 2 * A * ((A - 1) - s * (A + 1) * c),
            A * ((A + 1) - s * (A - 1) * c - k), (A + 1) + s * (A - 1) * c + k,
            s * -2 * ((A - 1) + s * (A + 1) * c), (A + 1) + s * (A - 1) * c - k);
}

static void at_peak(at_biquad *q, double rate, double f, double Q, double db) {
    double A = pow(10.0, db / 40.0), w = 2.0 * 3.14159265358979 * f / rate, al = sin(w) / (2 * Q), c = cos(w);
    at_norm(q, 1 + al * A, -2 * c, 1 - al * A, 1 + al / A, -2 * c, 1 - al / A);
}

static void at_set(at_dsp *d, const at_params *p) {
    at_params n = *p;
    if (n.magic != AT_MAGIC) return;
    if (memcmp(&n, &d->cur, sizeof n) == 0) return;
    d->cur = n;
    n.bass = at_clamp(n.bass, -AT_EQ_MAX, AT_EQ_MAX);
    n.mid = at_clamp(n.mid, -AT_EQ_MAX, AT_EQ_MAX);
    n.treble = at_clamp(n.treble, -AT_EQ_MAX, AT_EQ_MAX);
    n.gain = at_clamp(n.gain, AT_GAIN_MIN, AT_GAIN_MAX);
    d->flat = n.bass == 0 && n.mid == 0 && n.treble == 0 && n.gain == 0;
    double top = d->rate * 0.45;
    at_shelf(&d->q[0], d->rate, 200.0 < top ? 200.0 : top, n.bass, 0);
    at_peak(&d->q[1], d->rate, 1000.0 < top ? 1000.0 : top, 0.7, n.mid);
    at_shelf(&d->q[2], d->rate, 5000.0 < top ? 5000.0 : top, n.treble, 1);
    d->pre = pow(10.0, n.gain / 20.0);
}

static void at_init(at_dsp *d, double rate) {
    memset(d, 0, sizeof *d);
    d->rate = rate < 4000 ? 4000 : rate;
    d->flat = 1;
    d->env = d->target = 1.0f;
    d->pre = 1.0;
    d->att = (float)(1.0 - exp(-5.0 / AT_LOOK));
    d->rel = (float)(1.0 - exp(-1.0 / (0.12 * d->rate)));
}

static float at_tick(at_dsp *d, float in) {
    double x = in;
    if (!(x > -16.0 && x < 16.0)) x = 0.0;       /* NaN / garbage */
    if (!d->flat) {
        for (int i = 0; i < 3; i++) {
            at_biquad *q = &d->q[i];
            double y = q->b0 * x + q->z1;
            q->z1 = q->b1 * x - q->a1 * y + q->z2;
            q->z2 = q->b2 * x - q->a2 * y;
            if (fabs(q->z1) < 1e-20) q->z1 = 0;
            if (fabs(q->z2) < 1e-20) q->z2 = 0;
            x = y;
        }
        x *= d->pre;
    }
    float s = (float)x, out = d->delay[d->pos];
    d->delay[d->pos] = s;
    d->pos = (d->pos + 1) % AT_LOOK;
    float a = fabsf(s), need = (!d->flat && a > AT_CEIL) ? AT_CEIL / a : 1.0f;
    if (need <= d->target) { d->target = need; d->hold = AT_LOOK; }
    else if (d->hold > 0) d->hold--;
    else d->target += (need - d->target) * d->rel;
    d->env += (d->target - d->env) * (d->target < d->env ? d->att : d->rel);
    out *= d->env;
    float lim = d->flat ? 1.0f : AT_CEIL;
    return out > lim ? lim : out < -lim ? -lim : out;
}
#endif
