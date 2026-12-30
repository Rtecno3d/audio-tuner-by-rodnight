/* Audio Tuner by Rodnight - helper.
 *   atplay test [rate ch [sdl]] play 0.3 s of silence on "default"; sdl = opened step by step, like SDL games
 *        exit 0 = ok, 4 = ok but EQ plugin not loaded, 2 = cannot play, 77 = no ALSA library for this arch
 *   atplay play x.wav params pos    loop a 16-bit WAV with a live preview of the EQ
 *   atplay once x.wav params pos    same, but plays a single time (opening sound) */
#include <dlfcn.h>
#include <fcntl.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include "dsp.h"

typedef void pcm_t;
static int (*p_open)(pcm_t **, const char *, int, int);
static int (*p_params)(pcm_t *, int, int, unsigned, unsigned, int, unsigned);
static long (*p_writei)(pcm_t *, const void *, unsigned long);
static int (*p_recover)(pcm_t *, int, int);
static int (*p_drain)(pcm_t *);
static int (*p_drop)(pcm_t *);
static int (*p_close)(pcm_t *);
static const char *(*p_err)(int);
typedef void hw_t;
static int (*h_malloc)(hw_t **);
static int (*h_any)(pcm_t *, hw_t *);
static int (*h_access)(pcm_t *, hw_t *, int);
static int (*h_format)(pcm_t *, hw_t *, int);
static int (*h_channels)(pcm_t *, hw_t *, unsigned);
static int (*h_rate)(pcm_t *, hw_t *, unsigned *, int *);
static int (*h_period)(pcm_t *, hw_t *, unsigned long *, int *);
static int (*h_pmin)(pcm_t *, hw_t *, unsigned *, int *);
static int (*h_pfirst)(pcm_t *, hw_t *, unsigned *, int *);
static int (*h_set)(pcm_t *, hw_t *);
static volatile sig_atomic_t stop;
static void on_sig(int s) { (void)s; stop = 1; }

static int load(void) {
    void *h = dlopen("libasound.so.2", RTLD_NOW);
    if (!h) { fprintf(stderr, "%s\n", dlerror()); return -1; }
    *(void **)&p_open = dlsym(h, "snd_pcm_open");
    *(void **)&p_params = dlsym(h, "snd_pcm_set_params");
    *(void **)&p_writei = dlsym(h, "snd_pcm_writei");
    *(void **)&p_recover = dlsym(h, "snd_pcm_recover");
    *(void **)&p_drain = dlsym(h, "snd_pcm_drain");
    *(void **)&p_drop = dlsym(h, "snd_pcm_drop");
    *(void **)&p_close = dlsym(h, "snd_pcm_close");
    *(void **)&p_err = dlsym(h, "snd_strerror");
    return p_open && p_params && p_writei && p_recover && p_drain && p_drop && p_close && p_err ? 0 : -1;
}
static pcm_t *start_sdl(unsigned ch, unsigned rate) {
    void *h = dlopen("libasound.so.2", RTLD_NOW);
    pcm_t *pcm = NULL; hw_t *w = NULL; unsigned n = 2; unsigned long period = 1024;
    *(void **)&h_malloc = dlsym(h, "snd_pcm_hw_params_malloc");
    *(void **)&h_any = dlsym(h, "snd_pcm_hw_params_any");
    *(void **)&h_access = dlsym(h, "snd_pcm_hw_params_set_access");
    *(void **)&h_format = dlsym(h, "snd_pcm_hw_params_set_format");
    *(void **)&h_channels = dlsym(h, "snd_pcm_hw_params_set_channels");
    *(void **)&h_rate = dlsym(h, "snd_pcm_hw_params_set_rate_near");
    *(void **)&h_period = dlsym(h, "snd_pcm_hw_params_set_period_size_near");
    *(void **)&h_pmin = dlsym(h, "snd_pcm_hw_params_set_periods_min");
    *(void **)&h_pfirst = dlsym(h, "snd_pcm_hw_params_set_periods_first");
    *(void **)&h_set = dlsym(h, "snd_pcm_hw_params");
    if (!h_malloc || !h_any || !h_access || !h_format || !h_channels || !h_rate || !h_period || !h_pmin || !h_pfirst || !h_set) return NULL;
    int e = p_open(&pcm, "default", 0, 0);
    if (e < 0) { fprintf(stderr, "open: %s\n", p_err(e)); return NULL; }
    const char *step = "malloc";
    if ((e = h_malloc(&w)) >= 0 && (step = "any", e = h_any(pcm, w)) >= 0 && (step = "access", e = h_access(pcm, w, 3)) >= 0
        && (step = "format", e = h_format(pcm, w, 2)) >= 0 && (step = "channels", e = h_channels(pcm, w, ch)) >= 0
        && (step = "rate", e = h_rate(pcm, w, &rate, NULL)) >= 0 && (step = "period", e = h_period(pcm, w, &period, NULL)) >= 0
        && (step = "periods_min", e = h_pmin(pcm, w, &n, NULL)) >= 0 && (step = "periods", e = h_pfirst(pcm, w, &n, NULL)) >= 0
        && (step = "hw_params", e = h_set(pcm, w)) >= 0) return pcm;
    fprintf(stderr, "sdl %s: %s\n", step, p_err(e)); p_close(pcm);
    return NULL;
}
static pcm_t *start(unsigned ch, unsigned rate) {
    pcm_t *pcm = NULL;
    int e = p_open(&pcm, "default", 0, 0);
    if (e < 0) { fprintf(stderr, "open: %s\n", p_err(e)); return NULL; }
    e = p_params(pcm, 2 /* S16_LE */, 3 /* RW_INTERLEAVED */, ch, rate, 1, 120000);
    if (e < 0) { fprintf(stderr, "set_params: %s\n", p_err(e)); p_close(pcm); return NULL; }
    return pcm;
}
static int push(pcm_t *pcm, const int16_t *b, long n, unsigned ch) {
    int tries = 0;
    while (n > 0 && !stop) {
        long w = p_writei(pcm, b, (unsigned long)n);
        if (w < 0) {
            if (++tries > 20 || p_recover(pcm, (int)w, 1) < 0) { fprintf(stderr, "write: %s\n", p_err((int)w)); return -1; }
            continue;
        }
        b += w * ch; n -= w;
    }
    return 0;
}
static int plugin_loaded(void) {
    char line[512]; int ok = 0;
    FILE *f = fopen("/proc/self/maps", "r");
    if (!f) return 0;
    while (fgets(line, sizeof line, f)) if (strstr(line, "audiotuner_eq")) ok = 1;
    fclose(f);
    return ok;
}
static int cmd_test(unsigned rate, unsigned ch, int sdl) {
    static int16_t z[2 * 1600];
    if (rate < 8000 || rate > 48000 || ch < 1 || ch > 2) return 1;
    pcm_t *pcm = sdl ? start_sdl(ch, rate) : start(ch, rate);
    if (!pcm) return 2;
    int ok = plugin_loaded(), r = 0;
    for (int i = 0; i < 9 && r == 0; i++) r = push(pcm, z, rate / 30, ch);
    if (r == 0) p_drain(pcm);
    p_close(pcm);
    return r ? 2 : ok ? 0 : 4;
}
static uint32_t le32(const uint8_t *p) { return p[0] | p[1] << 8 | p[2] << 16 | (uint32_t)p[3] << 24; }
static int cmd_play(const char *wav, const char *par, const char *posf, int once) {
    FILE *f = fopen(wav, "rb");
    if (!f) { perror(wav); return 1; }
    fseek(f, 0, SEEK_END); long size = ftell(f); rewind(f);
    uint8_t *b = size > 44 && size < 64L * 1024 * 1024 ? malloc((size_t)size) : NULL;
    if (!b || fread(b, 1, (size_t)size, f) != (size_t)size || memcmp(b, "RIFF", 4) || memcmp(b + 8, "WAVE", 4)) {
        fprintf(stderr, "not a usable WAV\n"); return 1;
    }
    fclose(f);
    unsigned ch = 0, rate = 0, bits = 0, fmt = 0; const uint8_t *data = NULL; long len = 0;
    for (long o = 12; o + 8 <= size;) {
        long n = (long)le32(b + o + 4);
        if (n < 0 || n > size - o - 8) n = size - o - 8;
        if (!memcmp(b + o, "fmt ", 4) && n >= 16) {
            fmt = b[o + 8] | b[o + 9] << 8; ch = b[o + 10]; rate = le32(b + o + 12); bits = b[o + 22];
        } else if (!memcmp(b + o, "data", 4)) { data = b + o + 8; len = n; }
        o += 8 + n + (n & 1);
    }
    if (!data || bits != 16 || (fmt != 1 && fmt != 0xFFFE) || ch < 1 || ch > 2 || rate < 8000 || rate > 96000) {
        fprintf(stderr, "WAV must be 16-bit PCM, mono or stereo\n"); return 1;
    }
    long frames = len / (2 * ch), pos = 0;
    if (frames < 1) return 1;
    setenv("AUDIOTUNER_BYPASS", "1", 1);          /* never apply the EQ twice */
    pcm_t *pcm = start(ch, rate);
    if (!pcm) return 2;
    int fd = open(par, O_RDONLY), pfd = open(posf, O_WRONLY);
    at_dsp d[2]; at_init(&d[0], rate); at_init(&d[1], rate);
    int16_t out[2 * 512];
    int done = 0;
    while (!stop && !done) {
        at_params p;
        if (fd >= 0 && pread(fd, &p, sizeof p, 0) == (ssize_t)sizeof p) { at_set(&d[0], &p); at_set(&d[1], &p); }
        for (int i = 0; i < 512; i++) {
            if (pos >= frames && !once) pos = 0;
            if (pos >= frames) { done = 1; for (unsigned c = 0; c < ch; c++) out[i * ch + c] = 0; continue; }
            for (unsigned c = 0; c < ch; c++) {
                const uint8_t *s = data + (pos * ch + c) * 2;
                out[i * ch + c] = (int16_t)lrintf(at_tick(&d[c], (int16_t)(s[0] | s[1] << 8) / 32768.0f) * 32767.0f);
            }
            pos++;
        }
        uint32_t ms = (uint32_t)((double)pos * 1000.0 / rate);   /* position for the menu's bars */
        if (pfd >= 0 && pwrite(pfd, &ms, 4, 0) != 4) pfd = -1;
        if (push(pcm, out, 512, ch) < 0) return 2;
    }
    if (done) p_drain(pcm); else p_drop(pcm);
    p_close(pcm);
    return 0;
}
int main(int argc, char **argv) {
    signal(SIGTERM, on_sig); signal(SIGINT, on_sig); signal(SIGHUP, on_sig);
    if (load() < 0) return 77;
    if (argc == 2 && !strcmp(argv[1], "test")) return cmd_test(44100, 2, 0);
    if (argc >= 4 && !strcmp(argv[1], "test")) return cmd_test((unsigned)atoi(argv[2]), (unsigned)atoi(argv[3]), argc > 4);
    if (argc == 5 && !strcmp(argv[1], "play")) return cmd_play(argv[2], argv[3], argv[4], 0);
    if (argc == 5 && !strcmp(argv[1], "once")) return cmd_play(argv[2], argv[3], argv[4], 1);
    fprintf(stderr, "usage: atplay test | atplay play file.wav params pos\n");
    return 1;
}
