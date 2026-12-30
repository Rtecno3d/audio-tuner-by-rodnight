#!/usr/bin/env python3
# Adds the Audio Tuner logo/description to /roms/ports/gamelist.xml (shown after EmulationStation restarts).
import os, shutil, xml.etree.ElementTree as ET
PORTS = "/roms/ports"
GL = os.path.join(PORTS, "gamelist.xml")
PATH = "./Audio Tuner by Rodnight.sh"
IMG = "./images/Audio Tuner by Rodnight-image.png"
DESC = "System equalizer (bass, mid, treble) with protected volume / gain boost. by Rodnight"

def main():
    if not os.path.exists(os.path.join(PORTS, IMG[2:])):
        return
    if os.path.exists(GL):
        if not os.path.exists(GL + ".bak"):
            shutil.copy2(GL, GL + ".bak")
        try:
            tree = ET.parse(GL); root = tree.getroot()
        except ET.ParseError:
            return  # never touch a list we cannot read
    else:
        root = ET.Element("gameList"); tree = ET.ElementTree(root)
    jogo = next((g for g in root.findall("game") if (g.findtext("path") or "").strip() == PATH), None)
    mudou = False
    if jogo is None:
        jogo = ET.SubElement(root, "game"); mudou = True
    for tag, val in (("path", PATH), ("name", "Audio Tuner by Rodnight"), ("desc", DESC),
                     ("image", IMG), ("developer", "Rodnight")):
        el = jogo.find(tag)
        if el is None:
            el = ET.SubElement(jogo, tag); mudou = True
        if (el.text or "") != val and tag in ("path", "image") or el.text is None:
            el.text = val; mudou = True
    if mudou:
        tmp = GL + ".tmp"
        tree.write(tmp, encoding="utf-8", xml_declaration=True)
        os.replace(tmp, GL)
        os.sync()

if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
