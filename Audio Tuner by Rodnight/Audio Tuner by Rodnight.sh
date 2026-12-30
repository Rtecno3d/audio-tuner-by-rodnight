#!/bin/bash
# Audio Tuner by Rodnight - system equalizer with protected volume boost (R36S / RF35H, dArkOS)
DIR="/roms/ports/audiotuner"
TTY=/dev/tty1
LOG="$DIR/error.log"

sudo chmod 666 $TTY
printf "\033c" > $TTY
[ -f /usr/share/consolefonts/Lat7-TerminusBold20x10.psf.gz ] && sudo setfont /usr/share/consolefonts/Lat7-TerminusBold20x10.psf.gz

# gamepad -> keyboard (d-pad = arrows, A = Enter, SELECT = Esc)
GPT=""
for g in /opt/inttools/gptokeyb /usr/local/bin/gptokeyb /roms/ports/PortMaster/gptokeyb; do
  [ -x "$g" ] && GPT="$g" && break
done
[ -n "$GPT" ] && sudo "$GPT" -1 "Audio Tuner by Rodnight.sh" -c "$DIR/keys.gptk" >/dev/null 2>&1 &

sudo /usr/bin/python3 "$DIR/gamelist.py" >/dev/null 2>&1
sudo /usr/bin/python3 "$DIR/menu.py" <$TTY >$TTY 2>/tmp/audiotuner.log
if [ $? -ne 0 ]; then
  sudo cp /tmp/audiotuner.log "$LOG"
  printf "\033c" > $TTY
  echo "Audio Tuner - error (saved in audiotuner/error.log):" > $TTY
  tail -n 12 /tmp/audiotuner.log > $TTY
  sleep 12
fi

stty sane <$TTY 2>/dev/null
sudo pkill -f "audiotuner/keys.gptk" >/dev/null 2>&1
sync
printf "\033]R\033c" > $TTY
exit 0
