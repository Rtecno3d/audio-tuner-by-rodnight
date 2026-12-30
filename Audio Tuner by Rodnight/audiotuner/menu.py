#!/usr/bin/env python3
# Audio Tuner by Rodnight - on-device menu.
# Up/down: select   Left/right: change (live, only on the test music until saved)
import os, sys, curses, math, struct, subprocess, textwrap, threading, time
os.environ["TERM"] = "linux"
os.environ["ESCDELAY"] = "25"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import system as st
import support
import led as luz

MARCA, VERSAO = "Audio Tuner by Rodnight", "v0.9.5"
ITENS = [("bass", "Bass"), ("mid", "Mid"), ("treble", "Treble"), ("gain", "Volume / Gain")]
MUSICAS = {"retro": "8-bit (retro games)", "game": "16-bit (console games)", "music": "Rodnight (PS1 / ports)"}
BOTOES = ["retro", "game", "music", "led", "default", "save", "save_exit", "remove", "about", "support", "exit"]
CLIQUES = 5
SAIR = (27, ord("q"), curses.KEY_BACKSPACE)
PRAZO = 5                                          # seconds the app may take to close, whatever happens
SALVO = {}                                         # values of the last save
BANDAS, FPS = 14, 15
PREVIA, POSICAO = "/dev/shm/audiotuner_preview.bin", "/dev/shm/audiotuner_pos.bin"

class Tocador:
    def __init__(self):
        self.proc = self.nome = None
        self.barras, self.topo = b"", [0.0] * BANDAS

    def existe(self, nome):
        return os.path.exists(f"{st.AQUI}/music/{nome}.wav")

    def parar(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()                 # sudo passes the signal on; the helper closes the sound cleanly
            try:
                self.proc.wait(3)
            except subprocess.TimeoutExpired:
                subprocess.run(["pkill", "-KILL", "-f", f"{st.BASE}/bin/atplay64"], timeout=2)   # the helper itself, not only sudo
                self.proc.kill(); self.proc.wait(1)
        self.proc = self.nome = None

    def tocar(self, nome, modo="play"):
        self.parar()
        with open(POSICAO, "wb") as f:
            f.write(bytes(4))
        os.chmod(POSICAO, 0o666)                  # written by the helper, which runs as "ark"
        try:
            with open(f"{st.AQUI}/music/{nome}.bars", "rb") as f:
                self.barras = f.read()
        except OSError:
            self.barras = b""
        self.proc = subprocess.Popen(["sudo", "-u", "ark", "-H", f"{st.BASE}/bin/atplay64", modo,
                                      f"{st.AQUI}/music/{nome}.wav", PREVIA, POSICAO],
                                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        self.nome = nome

    def caiu(self):
        """Error text if the helper stopped by itself."""
        if self.proc and self.proc.poll() is not None:
            erro = (self.proc.stderr.read() or "").strip() + f" (code {self.proc.returncode})"
            fim = self.nome == "intro"             # the opening sound ends by itself, never bother the user with it
            self.proc = self.nome = None
            return None if fim else erro
        return None

    def niveis(self, vals):
        """Height (0-1) of each bar now; the bars follow the EQ settings too."""
        total = len(self.barras) // BANDAS
        if not self.nome or not total:
            return None
        try:
            with open(POSICAO, "rb") as f:
                ms = struct.unpack("<I", f.read(4))[0]
        except (OSError, struct.error):
            return None
        q = int(max(0, ms - 120) * FPS / 1000) % total
        linha = self.barras[q * BANDAS:(q + 1) * BANDAS]
        saida = []
        for b, n in enumerate(linha):
            f = 45 * (15000 / 45) ** ((b + .5) / BANDAS)
            db = (vals["bass"] / (1 + (f / 200) ** 2) + vals["treble"] / (1 + (5000 / f) ** 2)
                  + vals["mid"] * math.exp(-(math.log2(f / 1000) / 1.3) ** 2) + vals["gain"])
            saida.append(max(0.0, min(1.0, (n + db * 1.6 - 6) / 54)))
        return saida

def escrever(tela, y, x, txt, attr=0):
    h, w = tela.getmaxyx()
    try:
        tela.addstr(y, x, txt[: max(0, w - x - 1)], attr)
    except curses.error:
        pass

def rotulo(b, toc, vals, led):
    if b == "led":
        return led.nome()
    if b in MUSICAS:
        if not toc.existe(b):
            return f"{MUSICAS[b]} - soon"
        return ("Stop: " if toc.nome == b else "Play: ") + MUSICAS[b]
    return {"default": "Default (0)", "save": "OK - Save", "save_exit": "Save and Exit", "remove": "Remove / Original sound",
            "about": "Attention / Atencao", "support": "Support / Apoie", "exit": "Exit" if vals == SALVO else "Exit (no save)"}[b]

def desenhar(tela, vals, sel, msg, toc, solto, cliques, botoes, led):
    tela.erase()
    h, w = tela.getmaxyx()
    larg = min(44, w - 2)
    x, y = max(0, (w - larg) // 2), max(0, (h - 24) // 2)
    sel_attr = curses.A_REVERSE | curses.color_pair(1)
    escrever(tela, y, x, MARCA.center(larg), curses.A_BOLD | curses.color_pair(2))
    escrever(tela, y + 1, x, "-" * larg)
    for i, (k, nome) in enumerate(ITENS):
        v = vals[k]
        if k == "gain":
            barra = "[" + "".join("|" if c == (v + 12) // 2 else "-" for c in range(10)) + "]"
            estado = "" if solto else f" LOCK {cliques}/{CLIQUES}"
            linha = f"{nome:<13} {barra} {v:+d} dB{estado}"
        else:
            p = (v + 8) // 2
            barra = "[" + "".join("|" if c == p else "-" for c in range(9)) + "]"
            linha = f"{nome:<13} < {barra} > {v:+d} dB"
        escrever(tela, y + 2 + i, x + 1, linha.ljust(larg - 2), sel_attr if sel == i else 0)
    for j, b in enumerate(botoes):
        escrever(tela, y + 6 + j, x + 1, rotulo(b, toc, vals, led).center(larg - 2), sel_attr if sel == len(ITENS) + j else 0)
    niveis = toc.niveis(vals)
    if niveis:
        led.pulsar(niveis)
        ALT = 15 - len(botoes)
        giro = led.passo + int(time.monotonic() * 3)               # colors walk along the bars and jump on the beat
        cx = x + (larg - BANDAS * 3) // 2
        for b, n in enumerate(niveis):
            alto = int(round(n * ALT))
            toc.topo[b] = max(alto, toc.topo[b] - 0.25)          # little cap that falls slowly
            for r in range(ALT):
                yy, xx = y + 20 - r, cx + b * 3
                if r < alto:
                    escrever(tela, yy, xx, "  ", curses.color_pair(5 + (b - giro) % 6))
                elif r == int(toc.topo[b]) and r:
                    escrever(tela, yy, xx, "__", curses.A_BOLD | curses.color_pair(4))
    escrever(tela, y + 21, x, "Left/Right: change  A: confirm  SELECT: exit".center(larg))
    escrever(tela, y + 22, x, msg.center(larg), curses.color_pair(2))
    escrever(tela, y + 23, x, VERSAO.rjust(larg))
    tela.refresh()

AVISO = [
    ("ATTENTION - BETA SOFTWARE", [
        "This is a free BETA tool. Use it at your own risk.", "",
        "It adds an equalizer to the system sound. It does not touch the firmware.", "",
        "Volume / gain boost and strong bass can damage the small speaker. Stop if you hear crackling. Use headphones at low volume.", "",
        "To go back: choose Remove / Original sound.", "",
        "Do this BEFORE deleting the app from the SD card."]),
    ("ATENCAO - SOFTWARE BETA", [
        "Esta e uma ferramenta BETA e gratuita. Use por sua conta e risco.", "",
        "Ela coloca um equalizador no som do sistema. Nao mexe no firmware.", "",
        "O aumento de volume / ganho e o grave forte podem danificar o alto-falante. Pare se ouvir estalos. No fone, use volume baixo.", "",
        "Para voltar: escolha Remove / Original sound.", "",
        "Faca isso ANTES de apagar o app do cartao SD."]),
]
PERIGO = ["Esta opcao pode danificar o seu aparelho.", "Utilize com cuidado.", "",
          "This option can damage your device.", "Use it with care."]

def tela_texto(tela, titulo, linhas, rodape):
    tela.erase()
    h, w = tela.getmaxyx()
    larg = min(60, w - 4)
    x = max(0, (w - larg) // 2)
    texto = [t for l in linhas for t in (textwrap.wrap(l, larg) or [""])]
    y = max(0, (h - len(texto) - 5) // 2)
    escrever(tela, y, x, titulo.center(larg), curses.A_BOLD | curses.color_pair(1))
    escrever(tela, y + 1, x, "-" * larg)
    for i, l in enumerate(texto):
        escrever(tela, y + 3 + i, x, l)
    escrever(tela, min(h - 1, y + 4 + len(texto)), x, rodape.center(larg), curses.color_pair(2))
    tela.refresh()

def tela_aviso(tela):
    tela.timeout(-1)
    for n, (t, l) in enumerate(AVISO):
        tela_texto(tela, t, l, "Press any button: next / Proxima" if n == 0 else "Press any button to go back / Voltar")
        tela.getch()

def tela_suporte(tela):
    tela.timeout(-1)
    tela.erase()
    h, w = tela.getmaxyx()
    escrever(tela, 0, 0, "Support / Apoie".center(w - 1), curses.A_BOLD | curses.color_pair(2))
    escrever(tela, 1, 0, "Liked the app? Scan with your phone:".center(w - 1))
    tela.refresh()
    try:
        geo = support.geometria()
        cel_w, cel_h = geo[0] / max(1, w), geo[1] / max(1, h)
        res = support.mostrar(int(cel_h * 3))
    except (OSError, ValueError):
        res = None
    if res:
        linha = int(res[1] / cel_h) + 1
        for xc, (nome, sub) in zip(res[0], (("Buy Me a Coffee", "card - worldwide"), ("LivePix", "Pix - Brasil"))):
            col = int(xc / cel_w)
            escrever(tela, linha, max(0, col - len(nome) // 2), nome, curses.A_BOLD)
            escrever(tela, linha + 1, max(0, col - len(sub) // 2), sub)
    else:
        escrever(tela, 4, 2, "buymeacoffee.com/rtecno3d")
        escrever(tela, 6, 2, "livepix.gg/remixeddreams")
    escrever(tela, h - 1, 0, "Press any button to go back / Voltar".center(w - 1), curses.color_pair(2))
    tela.refresh()
    tela.getch()
    tela.clear()

def confirmar_ganho(tela):
    # needs Right on the d-pad, so hammering A cannot accept it by accident
    tela.timeout(-1)
    tela_texto(tela, "!! WARNING / AVISO !!", PERIGO, "RIGHT: unlock / liberar    A: cancel / cancelar")
    curses.napms(700)
    curses.flushinp()
    while True:
        k = tela.getch()
        if k == curses.KEY_RIGHT:
            return True
        if k in (10, 13, 27, curses.KEY_ENTER):
            return False

def fechar(tela, toc, led, log, eventos):
    """Leave quickly. If the sound or the LED port hangs, the app closes anyway."""
    fim = threading.Timer(PRAZO, os._exit, (0,))
    fim.daemon = True
    fim.start()
    try:
        h, w = tela.getmaxyx()
        escrever(tela, h - 2, 0, " " * (w - 1))
        escrever(tela, h - 2, 0, "Closing... / Saindo...".center(w - 1), curses.A_BOLD | curses.color_pair(2))
        tela.refresh()
        st.relatorio(eventos, completo=False)      # first the log, so a hang below can be seen in it
        for nome, f in (("player", toc.parar), ("led", led.fechar)):
            try:
                f()
            except (OSError, subprocess.SubprocessError) as e:
                log(f"closing {nome}: {e!r}")
        log(led.resumo()); log("closed")
        st.relatorio(eventos, completo=False)
        for p in (PREVIA, POSICAO):
            try:
                os.remove(p)
            except OSError:
                pass
    finally:
        fim.cancel()

def rodar(tela):
    curses.curs_set(0)
    try:
        curses.start_color()
        for n, (a, b) in enumerate([(curses.COLOR_YELLOW, curses.COLOR_BLACK), (curses.COLOR_CYAN, curses.COLOR_BLACK),
                                    (curses.COLOR_BLACK, curses.COLOR_CYAN), (curses.COLOR_WHITE, curses.COLOR_BLACK)]
                                   + [(curses.COLOR_BLACK, c) for c in (curses.COLOR_RED, curses.COLOR_YELLOW, curses.COLOR_GREEN,
                                                                       curses.COLOR_CYAN, curses.COLOR_BLUE, curses.COLOR_MAGENTA)], 1):
            curses.init_pair(n, a, b)
    except curses.error:
        pass
    try:                                       # nicer tones; the standard ones where the console palette is fixed
        curses.init_color(curses.COLOR_BLUE, 537, 812, 941)
        for c, r, g, b in ((curses.COLOR_RED, 1000, 300, 370), (curses.COLOR_YELLOW, 1000, 690, 200),
                           (curses.COLOR_GREEN, 310, 890, 470), (curses.COLOR_MAGENTA, 780, 430, 1000)):
            curses.init_color(c, r, g, b)
    except curses.error:
        pass
    tela.keypad(True)
    eventos = []
    log = lambda t: eventos.append(f"{time.strftime('%H:%M:%S')} {t}")
    vals = st.carregar()
    SALVO.clear(); SALVO.update(vals)
    log(f"start {VERSAO}, saved {vals}, installed {st.instalado()}")
    toc = Tocador()
    st.preparar()
    st.gravar_vivo(PREVIA, vals)
    sel, cliques, solto = 0, 0, False
    msg = "Play a music and move the bars"
    led = luz.Led()
    log(led.resumo())
    botoes = [b for b in BOTOES if b != "led" or led.ok]
    total = len(ITENS) + len(botoes)
    try:
        if toc.existe("intro"):
            toc.tocar("intro", "once")
        while True:
            erro = toc.caiu()
            if not toc.nome:
                led.soltar()
            if erro:
                log(f"player stopped: {erro}")
                msg = "Could not play. See report.txt"
            desenhar(tela, vals, sel, msg, toc, solto, cliques, botoes, led)
            tela.timeout(66 if toc.nome else -1)
            k = tela.getch()
            if k == -1:
                continue
            if k in SAIR:
                log(f"exit by key {k}")
                break
            item = ITENS[sel][0] if sel < len(ITENS) else None
            if k in (curses.KEY_UP, curses.KEY_DOWN):
                sel = (sel + (1 if k == curses.KEY_DOWN else -1)) % total
                cliques = 0
            elif k in (curses.KEY_LEFT, curses.KEY_RIGHT) and not item and botoes[sel - len(ITENS)] == "led":
                led.trocar(1 if k == curses.KEY_RIGHT else -1)
            elif k in (curses.KEY_LEFT, curses.KEY_RIGHT) and item:
                sobe = k == curses.KEY_RIGHT
                if item == "gain" and sobe and not solto and vals[item] >= 0:   # lowering is always free
                    msg = f"Boost locked: press A {CLIQUES} times"
                    continue
                a, b = st.LIMITE[item]
                novo = max(a, min(b, vals[item] + (1 if item == "gain" else 2) * (1 if sobe else -1)))
                if novo != vals[item]:
                    vals[item] = novo
                    st.gravar_vivo(PREVIA, vals)
                msg = "Not saved yet"
            elif k in (10, 13, curses.KEY_ENTER):
                if item == "gain" and not solto:
                    cliques += 1
                    if cliques >= CLIQUES:
                        cliques = 0
                        solto = confirmar_ganho(tela)
                        msg = "Unlocked! Go slowly" if solto else "Still locked"
                    continue
                if item:
                    sel += 1
                    continue
                b = botoes[sel - len(ITENS)]
                if b in MUSICAS:
                    if not toc.existe(b):
                        msg = "This music is not in the package yet"
                    elif toc.nome == b:
                        toc.parar(); msg = "Stopped"
                    else:
                        toc.tocar(b); log(f"play {b}"); msg = "Playing: change the values and listen"
                elif b == "led":
                    led.trocar(); msg = "LED does not follow the music" if led.estilo == "off" else "Play a music to see the LED" if not toc.nome else "Playing: change the values and listen"
                elif b == "default":
                    vals = {c: 0 for c in st.CAMPOS}
                    st.gravar_vivo(PREVIA, vals)
                    msg = "Back to 0 (not saved yet)"
                elif b == "about":
                    tela_aviso(tela)
                elif b == "support":
                    tela_suporte(tela)
                elif b in ("save", "save_exit", "remove"):
                    toc.parar()
                    desenhar(tela, vals, sel, "Testing the sound... do not turn off", toc, solto, cliques, botoes, led)
                    ok = True
                    try:
                        if b == "remove":
                            st.remover(log); msg = "Original sound restored"
                        else:
                            ok, msg = st.instalar(vals, log)
                            if ok:
                                SALVO.update(vals)
                    except OSError as e:
                        log(f"{b} failed: {e!r}")
                        ok, msg = False, "Failed. See report.txt"
                    log(f"{b}: {msg}")
                    curses.flushinp()
                    if ok and b == "save_exit":
                        break
                    if not ok:                 # the full report takes some seconds: only when something went wrong
                        desenhar(tela, vals, sel, msg + "...", toc, solto, cliques, botoes, led)
                        st.relatorio(eventos)
                        curses.flushinp()
                else:
                    log("exit by menu")
                    break
    finally:
        fechar(tela, toc, led, log, eventos)

if __name__ == "__main__":
    curses.wrapper(rodar)
