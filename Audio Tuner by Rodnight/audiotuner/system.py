#!/usr/bin/env python3
# Audio Tuner by Rodnight - settings, ALSA install/undo and report.
# Undo by hand:  sudo python3 system.py remove
import glob, os, re, shutil, struct, subprocess, sys, time

AQUI = os.path.dirname(os.path.abspath(__file__))
HOME = "/home/ark"
BASE = HOME + "/.config/audiotuner"            # ext4: keeps working even if the ports folder is deleted
AJUSTES = BASE + "/settings.bin"               # read live by the plugin
RELATORIO = os.path.join(AQUI, "report.txt")   # on the FAT partition, readable on a PC
MAGIC = 0x314E5441
CAMPOS = ("bass", "mid", "treble", "gain")
LIMITE = {"bass": (-8, 8), "mid": (-8, 8), "treble": (-8, 8), "gain": (-12, 6)}
INI, FIM = "# AUDIOTUNER BEGIN", "# AUDIOTUNER END"

def empacotar(v, seq=1):
    return struct.pack("<II4fII", MAGIC, seq, *(float(v[c]) for c in CAMPOS), 0, 0)

def gravar_vivo(caminho, v):
    # rewritten in place (never truncated): the plugin keeps this file mapped
    dados = empacotar(v)
    fd = os.open(caminho, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        os.pwrite(fd, dados, 0)
        os.fsync(fd)
    finally:
        os.close(fd)

def carregar():
    v = {c: 0 for c in CAMPOS}
    try:
        with open(AJUSTES, "rb") as f:
            d = struct.unpack("<II4fII", f.read(32))
        if d[0] == MAGIC:
            for c, x in zip(CAMPOS, d[2:6]):
                a, b = LIMITE[c]
                v[c] = max(a, min(b, int(round(x))))
    except (OSError, ValueError, OverflowError, struct.error):
        pass
    return v

def _ler(p):
    try:
        with open(p, encoding="utf-8", errors="surrogateescape", newline="") as f:
            return f.read()
    except OSError:
        return None

def _gravar(p, texto):
    # atomic write that keeps owner and mode
    try:
        st = os.stat(p); dono, modo = (st.st_uid, st.st_gid), st.st_mode & 0o777
    except OSError:
        st = os.stat(os.path.dirname(p)); dono, modo = (st.st_uid, st.st_gid), 0o644
    tmp = p + ".atmp"
    with open(tmp, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
        f.write(texto); f.flush(); os.fsync(f.fileno())
    os.chmod(tmp, modo); os.chown(tmp, *dono)
    os.replace(tmp, p)

DEFAULT = re.compile(r"(?m)^([ \t]*)pcm\.!?default\b")

# Ways to connect the EQ, tried in this order until one passes every test on this device.
# "unchanged": only the inner plug negotiates rate and channels. Two plugs doing it make alsa-lib abort on
# some systems (snd1_pcm_hw_param_get_min assertion, seen on RF35H / dArkOS4Clone / Debian 13).
LIGACOES = (("unchanged", 'slave { pcm "atuner_fx" rate unchanged channels unchanged }'),
            ("48000", 'slave { pcm "atuner_fx" format FLOAT rate 48000 channels 2 }'),
            ("44100", 'slave { pcm "atuner_fx" format FLOAT rate 44100 channels 2 }'),
            ("auto", 'slave.pcm "atuner_fx"'))

def envolver(texto, ligacao=LIGACOES[0][1]):
    """Put the EQ in front of whatever the current 'default' output is."""
    texto = desfazer(texto)
    tem = bool(DEFAULT.search(texto))
    novo = DEFAULT.sub(r"\1pcm.atuner_orig", texto)
    if novo and not novo.endswith("\n"):
        novo += "\n"
    return novo + f"""{INI}
pcm.atuner_fx {{
  type ladspa
  slave.pcm {{ type plug slave.pcm "{'atuner_orig' if tem else 'sysdefault'}" }}
  path "{BASE}/lib"
  plugins [ {{ label "audiotuner_eq" input {{ controls [ 1.0 ] }} }} ]
}}
pcm.!default {{ type plug {ligacao} }}
{FIM}
"""

def desfazer(texto):
    if INI not in texto:
        return texto
    texto = re.sub(re.escape(INI) + r".*?" + re.escape(FIM) + r"\n?", "", texto, flags=re.S)
    return re.sub(r"(?m)^([ \t]*)pcm\.atuner_orig\b", r"\1pcm.!default", texto)

def arquivos():
    return [os.path.realpath(HOME + "/.asoundrc"), os.path.realpath("/etc/asound.conf")]

def instalado():
    return any(INI in (_ler(p) or "") for p in arquivos())

def escolher():
    for p in arquivos():
        if DEFAULT.search(desfazer(_ler(p) or "")):
            return p
    return arquivos()[0]

def _como_ark(cmd, **k):
    return subprocess.run(["sudo", "-u", "ark", "-H"] + cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, **k)

# The ways games open the sound: rate, channels, and step by step like SDL
CASOS = (("44100", "2"), ("48000", "2"), ("32000", "2"), ("22050", "1"), ("44100", "2", "sdl"), ("48000", "2", "sdl"))

def testar(arq, caso=CASOS[0]):
    """Exit code of the helper: 0 ok+EQ, 4 ok without EQ, 2 cannot play, 77 arch not present."""
    try:
        r = _como_ark([f"{BASE}/bin/atplay{arq}", "test", *caso], timeout=8)
    except (OSError, subprocess.SubprocessError) as e:
        return 2, str(e)
    saida = (r.stdout + r.stderr).strip()
    if arq == "32" and r.returncode != 0 and not glob.glob("/lib/ld-linux-armhf.so.3"):
        return 77, "no 32-bit support on this system"
    return r.returncode, saida

def preparar():
    """Copy helper + plugin to ext4. Does not change how the system plays sound."""
    for sub in ("lib", "bin"):
        os.makedirs(f"{BASE}/{sub}", exist_ok=True)
        for f in os.listdir(f"{AQUI}/{sub}"):
            destino = f"{BASE}/{sub}/{f}"
            with open(f"{AQUI}/{sub}/{f}", "rb") as a:
                novo = a.read()
            try:
                with open(destino, "rb") as a:
                    if a.read() == novo:
                        continue
            except OSError:
                pass
            with open(destino + ".atmp", "wb") as a:     # replace, never overwrite a mapped library
                a.write(novo); a.flush(); os.fsync(a.fileno())
            os.chmod(destino + ".atmp", 0o755)
            os.replace(destino + ".atmp", destino)
    for d in (BASE, BASE + "/lib", BASE + "/bin"):
        os.chmod(d, 0o755)

def instalar(v, log):
    """Save and switch the EQ on. Any failed check puts the old configuration back."""
    preparar()
    gravar_vivo(AJUSTES, v)
    if instalado():
        r, s = testar("64"); log(f"already on, test 64-bit: {r} {s}")
        if r == 0:
            return True, "Saved! Works in every game"
        remover(log)
    antes = {(a, c): testar(a, c) for a in ("64", "32") for c in CASOS}
    log("before: " + "; ".join(f"{a} {' '.join(c)} = {r} {s}".strip() for (a, c), (r, s) in antes.items()))
    if antes["64", CASOS[0]][0] not in (0, 4):
        return False, "Sound is busy or failed. See report"
    alvo = escolher()
    original = _ler(alvo)
    log(f"target: {alvo} (existed: {original is not None})")
    if original is not None and not os.path.exists(BASE + "/backup.conf"):
        shutil.copy2(alvo, BASE + "/backup.conf")
    precisa = [k for k, (r, _) in antes.items() if r in (0, 4)]     # whatever worked before has to work with the EQ too
    ok = False
    try:
        for nome, ligacao in LIGACOES:
            _gravar(alvo, envolver(original or "", ligacao))
            falha = next((f"{a} {' '.join(c)} = {r} {s}" for a, c in precisa for r, s in [testar(a, c)] if r != 0), "")
            log(f"connection '{nome}': {falha or f'ok in {len(precisa)} tests'}")
            if not falha:
                ok = True
                break
    finally:
        if not ok:
            if original is None:
                os.remove(alvo)
            else:
                _gravar(alvo, original)
            log("test failed: original configuration restored")
        os.sync()
    return ok, "Saved! Works in every game" if ok else "Not supported here. Sound restored"

def remover(log=print):
    for p in arquivos():
        t = _ler(p)
        if t and INI in t:
            limpo = desfazer(t)
            if limpo.strip():
                _gravar(p, limpo)
            else:
                os.remove(p)
            log(f"restored: {p}")
    os.sync()

_sistema = []                                      # system part of the last full report of this session

def relatorio(eventos, completo=True):
    """Everything needed to diagnose without SSH. No personal data is collected."""
    topo = [f"AUDIO TUNER by Rodnight - report {time.strftime('%Y-%m-%d %H:%M')}", "== events"] + eventos
    if completo:
        _sistema[:] = _coletar()
    try:
        with open(RELATORIO, "w", encoding="utf-8", errors="replace") as f:
            f.write("\n".join(topo + _sistema) + "\n"); f.flush(); os.fsync(f.fileno())
    except OSError:
        pass

def _coletar():
    partes = []
    cmds = [["uname", "-a"], ["cat", "/etc/os-release"], ["cat", "/proc/asound/cards"], ["cat", "/proc/asound/pcm"],
            ["aplay", "-l"], ["amixer"], ["cat", "/etc/asound.conf"], ["cat", HOME + "/.asoundrc"],
            ["ls", "-la", BASE, BASE + "/lib", BASE + "/bin"], ["python3", "--version"],
            ["console_detect", "--shell"], ["ls", "-la", "/sys/class/leds", "/dev/ttyS2", "/usr/local/bin/mcu_led"],
            ["grep", "-rIl", "mcu_led", "/opt/system", "/usr/local/bin", "/etc/systemd/system", HOME + "/.config"]]
    for c in cmds:
        try:
            r = subprocess.run(c, capture_output=True, text=True, errors="replace", timeout=6)
            partes += ["", "== " + " ".join(c), (r.stdout + r.stderr).strip()]
        except (OSError, subprocess.SubprocessError) as e:
            partes += ["", "== " + " ".join(c), f"({e})"]
    libs = [p for d in ("/usr/lib", "/lib") for p in glob.glob(d + "/*/libasound.so.2*")]
    return partes + ["", "== libasound"] + sorted(libs)

if __name__ == "__main__" and sys.argv[1:] == ["remove"]:
    remover()
