/* Audio Tuner by Rodnight - LADSPA plugin loaded by ALSA's built-in "ladspa" PCM.
 * Settings are read live from a small shared file, so changes need no restart. */
#include <fcntl.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#include "dsp.h"

#define SETTINGS "/home/ark/.config/audiotuner/settings.bin"

/* minimal LADSPA 1.1 ABI */
typedef struct { int hint; float lo, hi; } Hint;
typedef struct Desc {
    unsigned long UniqueID; const char *Label; int Properties;
    const char *Name, *Maker, *Copyright;
    unsigned long PortCount; const int *PortDescriptors; const char *const *PortNames; const Hint *PortRangeHints;
    void *ImplementationData;
    void *(*instantiate)(const struct Desc *, unsigned long);
    void (*connect_port)(void *, unsigned long, float *);
    void (*activate)(void *);
    void (*run)(void *, unsigned long);
    void (*run_adding)(void *, unsigned long);
    void (*set_run_adding_gain)(void *, float);
    void (*deactivate)(void *);
    void (*cleanup)(void *);
} Desc;

typedef struct { at_dsp d; float *in, *out, *ctl; const at_params *live; int bypass; } Inst;

static void *inst_new(const Desc *desc, unsigned long rate) {
    (void)desc;
    Inst *p = calloc(1, sizeof *p);
    if (!p) return NULL;
    at_init(&p->d, (double)rate);
    p->bypass = getenv("AUDIOTUNER_BYPASS") != NULL;
    int fd = open(SETTINGS, O_RDONLY | O_CLOEXEC);
    if (fd >= 0) {
        struct stat st;
        if (fstat(fd, &st) == 0 && st.st_size >= (off_t)sizeof(at_params)) {
            void *m = mmap(NULL, sizeof(at_params), PROT_READ, MAP_SHARED, fd, 0);
            if (m != MAP_FAILED) p->live = m;
        }
        close(fd);
    }
    return p;
}
static void inst_port(void *h, unsigned long port, float *data) {
    Inst *p = h;
    if (port == 0) p->in = data; else if (port == 1) p->out = data; else p->ctl = data;
}
static void inst_run(void *h, unsigned long n) {
    Inst *p = h;
    if (!p->in || !p->out) return;
    if (p->bypass) { if (p->in != p->out) memmove(p->out, p->in, n * sizeof(float)); return; }
    if (p->live) { at_params s; memcpy(&s, p->live, sizeof s); at_set(&p->d, &s); }
    for (unsigned long i = 0; i < n; i++) p->out[i] = at_tick(&p->d, p->in[i]);
}
static void inst_free(void *h) {
    Inst *p = h;
    if (p->live) munmap((void *)p->live, sizeof(at_params));
    free(p);
}

static const int ports[3] = { 1 | 8, 2 | 8, 1 | 4 };   /* audio in, audio out, control in */
static const char *const names[3] = { "Input", "Output", "Version" };
static const Hint hints[3] = { {0, 0, 0}, {0, 0, 0}, {0, 0, 0} };
static const Desc desc = {
    4177301, "audiotuner_eq", 0, "Audio Tuner EQ", "Rodnight", "Rodnight", 3, ports, names, hints, NULL,
    inst_new, inst_port, NULL, inst_run, NULL, NULL, NULL, inst_free
};

__attribute__((visibility("default"))) const Desc *ladspa_descriptor(unsigned long i) { return i == 0 ? &desc : NULL; }
