#!/usr/bin/env python3
# Audio Tuner by Rodnight - analog stick LED that follows the music.
# Only for handhelds whose sticks are driven by the "mcu_led" controller (RF35H and relatives):
# one byte per mode on /dev/ttyS2, 9600 8N1. Fixed colors, no brightness control.
import os, re, subprocess, time
try:
    import termios
except ImportError:                                # PC tests
    termios = None

PORTA = "/dev/ttyS2"
GPIO, PINO = "/sys/class/gpio", 65                # power of the controller; the system cuts it when the LED is "off"
CONFIG_ES = "/home/ark/.emulationstation/es_settings.cfg"   # the color picked in the system menu (only read here)
CORES = {"green": 1, "blue": 2, "red": 3, "cyan": 4, "orange": 5, "purple": 6, "white": 7}
PADRAO = {"off": 0x00, "flow": 0x08, "breath": 0x18, **CORES, **{"breath_" + c: 0x10 + n for c, n in CORES.items()}}
PARTIDA = 1.5                                      # seconds the controller needs after getting power
OFF, AZUL, CIANO, BRANCO = 0x00, 0x02, 0x04, 0x07
ARCO = (0x03, 0x05, 0x01, 0x04, 0x02, 0x06)        # red, orange, green, cyan, blue, purple
ESTILOS = {"off": "OFF", "beat": "RGB beat", "blue": "Baby blue"}
DETECTOR = "/usr/local/bin/console_detect"
PAUSA = 0.12                                       # at most ~8 changes per second

def tipo():
    """LED type as told by the system itself; '' when unknown."""
    try:
        r = subprocess.run([DETECTOR, "--led"], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           errors="replace", timeout=5)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    for p in ("/proc/device-tree/compatible", "/proc/device-tree/model"):
        try:
            with open(p, "rb") as f:
                if b"rf35h" in f.read().lower():
                    return "mcu_led"
        except OSError:
            pass
    return ""

def escolha():
    """Color the person picked in the system menu; None when there is none."""
    try:
        with open(CONFIG_ES, encoding="utf-8", errors="replace") as f:
            for tag in re.findall(r"<string\b[^>]*>", f.read()):
                if re.search(r'\bname="JoyLedColor"', tag):
                    v = re.search(r'\bvalue="([^"]*)"', tag)
                    if v and v.group(1) in PADRAO:
                        return v.group(1)
    except OSError:
        pass
    return None

def _ler(p):
    try:
        with open(p) as f:
            return f.read().strip()
    except OSError:
        return None

def _escrever(p, v):
    try:
        with open(p, "w") as f:
            f.write(v)
        return True
    except OSError:
        return False

class Led:
    """Beat of the music, for the stick LED (when there is one) and the colors of the bars."""
    def __init__(self):
        self.tipo = tipo()
        self.ok = "mcu_led" in self.tipo.split() and os.path.exists(PORTA)
        self.estilos = list(ESTILOS)
        self.estilo = "off"                        # only a visual of this app: never saved, off at every start
        self.pino = f"{GPIO}/gpio{PINO}"
        self.padrao = escolha()
        if self.padrao is None and _ler(self.pino + "/value") == "0":
            self.padrao = "off"
        self.livre = -9.0                          # when the controller is ready to listen
        self.fd, self.ultimo, self.quando, self.batida_em, self.media = None, None, -9.0, -9.0, 0.0
        self.passo = 0                             # moves on at every beat: LED color and bar colors
        self.erro = ""

    def nome(self):
        return "Sound Neon: " + ESTILOS[self.estilo]

    def _abrir(self):
        fd = os.open(PORTA, os.O_WRONLY | os.O_NOCTTY | os.O_NONBLOCK)
        t = termios.tcgetattr(fd)
        t[0] = t[1] = t[3] = 0                     # raw: 0x11/0x13 must not act as flow control
        t[2] = termios.CS8 | termios.CLOCAL | termios.CREAD
        t[4] = t[5] = termios.B9600
        termios.tcsetattr(fd, termios.TCSANOW, t)
        return fd

    def _enviar(self, b, agora=0.0):
        if b == self.ultimo or not self.ok:
            return
        try:
            if self.fd is None:
                self.fd = self._abrir()
            os.write(self.fd, bytes([b]))
            self.ultimo, self.quando = b, agora
        except (OSError, termios.error) as e:      # never let the light disturb the music
            self.erro, self.ok = repr(e), False

    def pulsar(self, niveis, agora=None):
        """niveis: bar heights 0-1, low notes first."""
        agora = time.monotonic() if agora is None else agora
        grave = 0.7 * max(niveis[:4]) + 0.3 * max(niveis[4:])
        forca = grave - self.media
        self.media += (grave - self.media) * 0.12
        if forca > 0.06 and agora - self.batida_em >= 0.24:          # at most ~4 color changes per second
            self.batida_em = agora
            self.passo += 1
        if self.estilo == "off" or not self.ok or agora < self.livre or agora - self.quando < PAUSA:
            return
        if self.ultimo is None and self._energia(True):
            self.livre, self.ultimo = agora + PARTIDA, -1            # -1: must be put back even if nothing was sent
            return
        if grave < 0.12:
            self._enviar(OFF, agora)
        elif self.estilo == "beat":
            self._enviar(ARCO[self.passo % len(ARCO)], agora)
        else:
            self._enviar(BRANCO if forca > 0.14 else CIANO if forca > 0.02 else AZUL, agora)

    def _energia(self, ligar):
        """True when the power was really switched from off to on."""
        if ligar and _ler(self.pino + "/value") == "1" and _ler(self.pino + "/direction") == "out":
            return False
        if not os.path.exists(self.pino):
            _escrever(GPIO + "/export", str(PINO))
        antes = _ler(self.pino + "/value")
        _escrever(self.pino + "/direction", "high" if ligar else "low")
        return ligar and antes == "0" and _ler(self.pino + "/value") == "1"

    def soltar(self):
        """Music stopped, effect off or leaving the app: back to the color the person uses in the system."""
        if self.ultimo is not None:
            self._enviar(PADRAO.get(self.padrao, AZUL))
            if self.padrao == "off":
                self._drenar()
                self._energia(False)
        self.ultimo, self.media, self.quando, self.batida_em = None, 0.0, -9.0, -9.0

    def trocar(self, lado=1):
        self.estilo = self.estilos[(self.estilos.index(self.estilo) + lado) % len(self.estilos)]
        if self.estilo == "off":
            self.soltar()

    def _drenar(self):
        if self.fd is not None:
            time.sleep(0.03)                       # one byte takes 1 ms; tcdrain and close may wait forever on a stuck port
            try:
                termios.tcflush(self.fd, termios.TCOFLUSH)
            except (OSError, termios.error):
                pass

    def fechar(self):
        self.soltar()
        self._drenar()
        if self.fd is not None:
            os.close(self.fd); self.fd = None

    def resumo(self):
        return f"led type '{self.tipo}', usable {self.ok}, style {self.estilo}, system color {self.padrao}, error '{self.erro}'"
