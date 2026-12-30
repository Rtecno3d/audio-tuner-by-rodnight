# PC-only checks: the menu runs against a fake console, the system part against a temporary folder.
import os, sys, tempfile, types, struct, glob
APP = glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Audio Tuner*", "audiotuner"))[-1]
sys.path.insert(0, APP); sys.dont_write_bytecode = True
c = types.ModuleType("curses")
class error(Exception): pass
c.error = error
for i, n in enumerate(("BLACK", "RED", "GREEN", "YELLOW", "BLUE", "MAGENTA", "CYAN", "WHITE")): setattr(c, "COLOR_" + n, i)
c.KEY_UP, c.KEY_DOWN, c.KEY_LEFT, c.KEY_RIGHT, c.KEY_ENTER, c.KEY_BACKSPACE = 259, 258, 260, 261, 343, 263
c.A_BOLD, c.A_REVERSE = 1 << 20, 1 << 21
c.init_color = lambda *a: None; c.color_pair = lambda n: n << 8
c.curs_set = c.start_color = c.init_pair = c.napms = c.flushinp = lambda *a: None
sys.modules["curses"] = c
if not hasattr(os, "pwrite"):
    os.pwrite = lambda fd, d, o: (os.lseek(fd, o, 0), os.write(fd, d))[1]
for n in ("sync", "chown"):
    if not hasattr(os, n): setattr(os, n, lambda *a: None)
if not hasattr(os, "O_BINARY"): os.O_BINARY = 0
_open = os.open
os.open = lambda p, f, m=0o777: _open(p, f | os.O_BINARY, m)
import system as st, menu
T = tempfile.mkdtemp()
st.HOME, st.BASE, st.AJUSTES, st.RELATORIO = T, T + "/at", T + "/at/settings.bin", T + "/report.txt"
rc, etc = T + "/.asoundrc", T + "/asound.conf"
st.arquivos = lambda: [rc, etc]
menu.PREVIA, menu.POSICAO = T + "/prev", T + "/pos"
quiet = lambda t: None
def w(p, t): open(p, "w", newline="").write(t)
def r(p): return open(p, newline="").read()

# --- system part
A = 'pcm.!default {\n  type plug\n  slave.pcm "dmixer"\n}\npcm.dmixer {\n  type dmix\n}\nctl.!default {\n  type hw\n}\n'
e = st.envolver(A)
assert e.count("pcm.!default") == 1 and "pcm.atuner_orig {" in e and "ctl.!default" in e and e.count("{") == e.count("}")
assert st.desfazer(e) == A and st.envolver(e) == e
assert '"sysdefault"' in st.envolver("")
V = {"bass": 4, "mid": 0, "treble": -2, "gain": 3}
def cenario(antes, depois):
    st.testar = lambda a, c=None: (depois if st.instalado() else antes)[a]
OK64 = {"64": (4, ""), "32": (4, "")}; BOM = {"64": (0, ""), "32": (0, "")}
w(rc, A); cenario(OK64, BOM)
assert st.instalar(V, quiet)[0] and st.instalado() and st.carregar() == V
assert st.instalar(V, quiet)[0]
st.remover(quiet); assert r(rc) == A
for mau in ({"64": (2, ""), "32": (0, "")}, {"64": (0, ""), "32": (2, "")}, {"64": (4, ""), "32": (4, "")}):
    cenario(OK64, mau); assert not st.instalar(V, quiet)[0] and r(rc) == A
cenario({"64": (4, ""), "32": (77, "")}, {"64": (0, ""), "32": (77, "")}); assert st.instalar(V, quiet)[0]; st.remover(quiet)
cenario({"64": (2, ""), "32": (2, "")}, BOM); assert not st.instalar(V, quiet)[0] and r(rc) == A
os.remove(rc); cenario(OK64, {"64": (2, ""), "32": (2, "")}); assert not st.instalar(V, quiet)[0] and not os.path.exists(rc)
w(etc, A); cenario(OK64, BOM); assert st.instalar(V, quiet)[0] and not os.path.exists(rc) and st.INI in r(etc)
st.remover(quiet); assert r(etc) == A
os.remove(etc)
# each connection is tried until one passes everything; what already failed before is not required
for bom in range(len(st.LIGACOES) + 1):
    for orig in (None, A):
        if orig: w(rc, orig)
        def testa(a, c=st.CASOS[0]):
            if a == "32" and c == st.CASOS[3]: return 2, "never worked here"
            t = r(rc) if os.path.exists(rc) else ""
            if st.INI not in t: return 4, ""
            assert t.count("{") == t.count("}") and t.count("pcm.!default") == 1 and ('"atuner_orig"' in t) == bool(orig)
            return (0, "") if bom < len(st.LIGACOES) and st.LIGACOES[bom][1] in t else (0, "") if c == st.CASOS[0] else (-6, "assert")
        st.testar = testa; ev = []
        passou, m_ = st.instalar(V, ev.append)
        assert passou == (bom < len(st.LIGACOES)) and st.instalado() == passou, (bom, m_, ev)
        assert sum("connection" in x for x in ev) == min(bom + 1, len(st.LIGACOES))
        st.remover(quiet); assert (r(rc) == orig) if orig else not os.path.exists(rc)
        if orig: os.remove(rc)
print("ligacoes: OK (tenta as 4 em ordem; se nenhuma passar, devolve o som original)")
open(st.AJUSTES, "wb").write(struct.pack("<II4fII", st.MAGIC, 1, 99, float("nan"), -99, 50, 0, 0))
x = st.carregar(); assert x["bass"] == 8 and x["gain"] <= 6, x
open(st.AJUSTES, "wb").write(b"lixo"); assert st.carregar()["gain"] == 0
print("sistema: OK (liga, desliga e desfaz sozinho em caso de falha)")

# --- menu
class Tela:
    def __init__(s, keys): s.k = list(keys); s.shots = []
    def getmaxyx(s): return 24, 64
    def erase(s): s.g = [[" "] * 64 for _ in range(24)]
    clear = erase
    def addstr(s, y, x, t, a=0):
        if not 0 <= y < 24: raise error()
        for i, ch in enumerate(t):
            p = (a >> 8) & 255
            s.g[y][x + i] = "%" if p in (3, 5, 6, 7, 8, 9, 10) and ch == " " else ch
    def refresh(s): s.shots.append("\n".join("".join(l).rstrip() for l in s.g))
    def keypad(s, *a): pass
    timeout = keypad
    def getch(s): return s.k.pop(0)
tocadas = []
Real = menu.Tocador
for nome, rc_, quer in (("intro", 0, False), ("intro", 2, False), ("game", 2, True)):
    q = Real(); q.nome = nome
    q.proc = types.SimpleNamespace(poll=lambda: 0, returncode=rc_, stderr=types.SimpleNamespace(read=lambda: "x"))
    assert bool(q.caiu()) == quer and q.nome is None and q.proc is None
class Falso(menu.Tocador):
    def tocar(s, n, modo="play"):
        s.nome = n; b = f"{APP}/music/{n}.bars"; s.barras = open(b, "rb").read() if os.path.exists(b) else b""; tocadas.append((n, modo))
        open(menu.POSICAO, "wb").write(struct.pack("<I", 15120))
    def parar(s): s.nome = None
menu.Tocador = Falso
rel_real, rels = st.relatorio, []
st.relatorio = lambda ev, completo=True: rels.append((completo, list(ev)))
U, D, Lf, Rg, E, X = 259, 258, 260, 261, 10, 27
os.remove(st.AJUSTES)
def roda(keys): t = Tela(keys); menu.rodar(t); t.fim = t.shots.pop(); assert "Saindo" in t.fim; return t
t = roda([D, D, D, Rg, E, E, E, E, X]);                 assert "LOCK 4/5" in t.shots[-1] and "[------|---] +0 dB" in t.shots[-1]
t = roda([D, D, D] + [E] * 5 + [E, Rg, X]);             assert "locked" in t.shots[-1]
t = roda([D, D, D] + [E] * 5 + [Rg] + [Rg] * 20 + [X]); assert "[---------|] +6 dB" in t.shots[-1] and "LOCK " not in t.shots[-1]
aviso = next(s for s in t.shots if "danificar" in s)
t = roda([D, D, D] + [Lf] * 20 + [X]); assert "[|---------] -12 dB" in t.shots[-1]
t = roda([D, D, D] + [Lf] * 3 + [Rg] * 9 + [X]); assert "+0 dB" in t.shots[-1].splitlines()[5] and "locked" in t.shots[-1]
cenario(OK64, BOM)
t = roda([Rg, Rg] + [U] * 6 + [E, X]);  assert "Saved!" in t.shots[-1] and st.carregar()["bass"] == 4
assert "Exit (no save)" in t.shots[-2] and "Exit (no save)" not in t.shots[-1]
st.remover(quiet); rels.clear()
t = roda([Rg, Rg] + [U] * 5 + [E]);    assert not t.k and st.instalado() and st.carregar()["bass"] == 8   # Save and Exit leaves by itself
assert all(not c_ for c_, _ in rels) and rels[-1][1][-1].endswith("closed"), "a saida nao pode esperar o relatorio completo"
st.remover(quiet); cenario(OK64, OK64); rels.clear()
t = roda([Lf] + [U] * 5 + [E, X]);     assert "Not supported" in t.shots[-1] and any(c_ for c_, _ in rels) and not st.instalado()   # failed: stays and explains
cenario(OK64, BOM)
for tecla in menu.SAIR: assert not roda([tecla]).k
assert not roda([U, E]).k
import subprocess as sp
prova = ("import sys,types,time;sys.argv=['x'];exec(open(%r,encoding='utf-8').read().split('import system as st, menu')[0]);import menu;"
         "menu.PRAZO=1;menu.st.relatorio=lambda *a,**k:None;t=types.SimpleNamespace(getmaxyx=lambda:(24,64),addstr=lambda *a:None,refresh=lambda:None);"
         "menu.fechar(t,types.SimpleNamespace(parar=lambda:time.sleep(60)),types.SimpleNamespace(fechar=None),print,[])" % os.path.abspath(__file__)).replace("__file__", repr(os.path.abspath(__file__)))
ini = __import__("time").time(); z = sp.run([sys.executable, "-c", prova.replace("exec(open", "__file__=%r;exec(open" % os.path.abspath(__file__), 1)], timeout=20, capture_output=True, text=True)
assert z.returncode == 0 and __import__("time").time() - ini < 10, z.stderr
print("saida: OK (Save and Exit, SELECT, Exit; fecha sozinho mesmo se algo travar)")
t = roda([Rg, D, D, D, D, E, -1, -1, X])
s = roda([U, U, E, E, X]); assert any("livepix.gg/remixeddreams" in q for q in s.shots)
print("menu: OK (trava de 5 cliques, aviso, teto e salvar)\n" + aviso + "\n" + "=" * 64 + "\n" + t.shots[-1])
tocadas.clear(); roda([-1, D, D, D, D, E, X]); assert tocadas == [("intro", "once"), ("retro", "play")], tocadas
print("abertura: OK (toca uma vez e sai de cena)")
# --- LED
import led as luz, collections
class TErr(Exception): pass
luz.termios = types.SimpleNamespace(error=TErr, tcflush=lambda fd, q: None, TCOFLUSH=1)
porta = T + "/tty"; open(porta, "w").close(); luz.PORTA = porta
luz.Led._abrir = lambda s: os.open(porta, os.O_WRONLY | os.O_APPEND)
def bytes_led(): return open(porta, "rb").read()
luz.GPIO, luz.CONFIG_ES = T + "/gpio", T + "/es.cfg"; os.makedirs(luz.GPIO + "/gpio65")
pino = luz.GPIO + "/gpio65/"
real_escrever = luz._escrever
def escreve(p, v):                                   # a GPIO "direction" of high/low also moves the pin
    if p.endswith("/direction"): real_escrever(pino + "value", "1" if v == "high" else "0"); v = "out"
    return real_escrever(p, v)
luz._escrever = escreve
def cena(cor, energia="1"):
    open(porta, "w").close(); real_escrever(pino + "value", energia); real_escrever(pino + "direction", "out")
    w(luz.CONFIG_ES, '<?xml version="1.0"?>\n<bool name="DrawClock" value="false" />\n' + (f'<string name="JoyLedColor" value="{cor}" />\n' if cor else ""))
zero = {c_: 0 for c_ in st.CAMPOS}
def toca(q, musica="music", segundos=20):
    toc = Real(); toc.nome = musica; toc.barras = open(f"{APP}/music/{musica}.bars", "rb").read()
    for i in range(segundos * 15):
        open(menu.POSICAO, "wb").write(struct.pack("<I", 120 + int(i * 1000 / 15) + 1)); q.pulsar(toc.niveis(zero), i / 15)
for tp, quer in (("mcu_led", True), ("gpio", False), ("ws2812", False), ("", False)):
    luz.tipo = lambda: tp
    cena("red"); q = luz.Led(); assert q.ok == quer
    if not quer: q.estilo = "beat"; toca(q, segundos=2); q.fechar(); assert bytes_led() == b""
luz.tipo = lambda: "mcu_led"
for estilo, permitidos, maximo in (("beat", {0, *luz.ARCO}, 5), ("blue", {0, 2, 4, 7}, 8.4)):
    for musica in ("retro", "game", "music"):
        cena("breath_purple"); q = luz.Led(); q.estilo = estilo; toca(q, musica); q.fechar(); b = bytes_led()
        assert set(b[:-1]) <= permitidos and 5 < len(b) and len(b) / 20 <= maximo and b[-1] == 0x16, (estilo, musica, b[:40])
        print(f"LED {estilo:<5} {musica:<5}: {len(b) / 20:.1f} comandos/s, volta para a cor da pessoa")
for cor, fim in (("red", 3), ("white", 7), ("flow", 8), ("breath", 0x18), ("breath_cyan", 0x14), (None, 2)):
    cena(cor); antes = r(luz.CONFIG_ES); q = luz.Led(); q.trocar(); toca(q, segundos=3); q.soltar()
    assert bytes_led()[-1] == fim and r(pino + "value") == "1", cor
    n_ = len(bytes_led()); q.fechar(); assert len(bytes_led()) == n_ and r(luz.CONFIG_ES) == antes
cena("off", "0"); q = luz.Led(); toca(q, segundos=2); q.fechar(); assert bytes_led() == b"" and r(pino + "value") == "0"
cena("off", "0"); q = luz.Led(); q.trocar(); toca(q, segundos=1); assert r(pino + "value") == "1" and bytes_led() == b""   # waiting for the controller
q.fechar(); assert r(pino + "value") == "0"
cena("off", "0"); q = luz.Led(); q.trocar(); toca(q, segundos=4); assert len(bytes_led()) > 3; q.trocar(-1); assert r(pino + "value") == "0" and bytes_led()[-1] == 0
print("cor do sistema: OK (cores, efeitos, desligado; config do sistema intacta)")
def ruim(s): raise OSError("x")
luz.Led._abrir, bom = ruim, luz.Led._abrir
cena("red"); q = luz.Led(); q.trocar(); q.pulsar([1.0] * 14, 1.0); q.fechar(); assert not q.ok and q.erro
luz.Led._abrir = bom
cena("red"); arq = set(os.listdir(st.BASE))
t = roda([D] * 4 + [E, -1, -1, X]); assert "Sound Neon: OFF" in t.shots[-1] and bytes_led() == b"", "desligado nao pode tocar no LED"
t = roda([D] * 7 + [E, X]); assert "Sound Neon: RGB beat" in t.shots[-1]
t = roda([X]); assert "Sound Neon: OFF" in t.shots[-1] and set(os.listdir(st.BASE)) == arq, "LED nao pode ser salvo"
cores = set(); orig = Tela.addstr
def espia(s, y, x_, tx, a_=0):
    if tx == "  " and 16 <= y <= 20: cores.add((a_ >> 8) & 255)
    orig(s, y, x_, tx, a_)
Tela.addstr = espia
t = roda([D] * 7 + [E, E, U, U, U, E, -1, -1, X]); assert "Sound Neon: Baby blue" in t.shots[-1] and bytes_led()[-1] == 3
assert cores and cores <= set(range(5, 11)) and len(cores) == 6, cores
print("LED: OK, barras RGB tambem no Baby blue\n" + t.shots[-1])
luz.tipo = lambda: ""
t = roda([D] * 4 + [E, -1, X]); assert "Sound Neon" not in t.shots[-1] and "%%" in t.shots[-1]
print("sem LED: OK, botao escondido e barras RGB")
