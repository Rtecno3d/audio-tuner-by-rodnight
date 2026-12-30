# Audio Tuner by Rodnight

![Audio Tuner by Rodnight](capa-github.jpg)

Equalizador gratuito para o som do **R36S** e do **RF35H** com **dArkOS**: grave, médio, agudo e volume / ganho.
Ajuda a amenizar som chiado, estourado ou baixo demais.

**Versão atual: v0.9.5 (BETA)** · [⬇️ BAIXAR](../../releases/latest) · [English below](#english)

> ## ⚠️ AVISO SÉRIO
> **Volume / ganho alto demais pode QUEIMAR o alto-falante do seu aparelho. Grave muito forte também.**
> Suba aos poucos. Se estalar, pare e diminua.
> Programa BETA, sem garantia. Use por sua conta e risco.

## O que ele faz

- Ajusta grave, médio e agudo ouvindo a mudança na hora
- Diminui o volume / ganho (até -12 dB), útil para som estourado
- Aumenta o volume / ganho (até +6 dB), com trava de segurança
- Traz som de teste 8-bit, 16-bit e música
- **Sound Neon:** o LED do analógico reage à música do app em aparelhos compatíveis, como o RF35H. As luzes piscam: cuidado se você for sensível

Ele **não conserta** alto-falante queimado.

## Como instalar

1. Baixe o arquivo `Audio-Tuner-by-Rodnight-v0.9.5.zip` em [Releases](../../releases/latest) e extraia.
2. Copie tudo para a pasta `ports` do cartão SD:

```
ports/
├── Audio Tuner by Rodnight.sh
├── audiotuner/
└── images/
```

3. No aparelho, abra **Ports** e escolha **Audio Tuner by Rodnight**.

Já tinha uma versão antiga? Copie por cima e aceite substituir.

Use sempre o zip de Releases: a música de teste (`music.wav`) é grande e só vem nele, não na lista de arquivos desta página.

## Como usar

| Botão | Função |
|---|---|
| Cima / baixo | Escolhe a opção |
| Esquerda / direita | Muda o valor |
| A | Confirma |
| SELECT | Sai sem salvar |

- **Som estourado:** diminua o grave e o Volume / Gain
- **Som chiado:** diminua o agudo
- **Som baixo:** aperte A 5 vezes em cima de Volume / Gain para liberar o aumento, e suba com cuidado
- Gostou? Escolha **OK - Save**, ou **Save and Exit** para salvar e já voltar ao menu do aparelho

Ajuste ouvindo no próprio aparelho: o som do fone é diferente do som do alto-falante.

## Como voltar ao som original

Escolha **Remove / Original sound** no app. Faça isso **antes** de apagar o app do cartão.

## Deu problema?

Abra uma [Issue](../../issues) contando qual é o seu aparelho e o que aconteceu. Se puder, anexe `audiotuner/report.txt` (e `audiotuner/error.log`, se existir).

## Apoie

- [LivePix (Pix, Brasil)](https://livepix.gg/remixeddreams)
- [Buy Me a Coffee](https://buymeacoffee.com/rtecno3d)

---

## English

Free equalizer for the system sound of **R36S** and **RF35H** handhelds running **dArkOS**: bass, mid, treble and volume / gain.

> ### ⚠️ SERIOUS WARNING
> **Too much volume / gain can BURN your speaker. So can very strong bass.**
> Raise it slowly. If you hear crackling, stop and lower it.
> BETA software, no warranty. Use it at your own risk.

**Install:** download the zip from [Releases](../../releases/latest), extract it and copy everything into the `ports` folder of the SD card. Then open **Ports** on the handheld.

**Controls:** Up/Down choose, Left/Right change, A confirm, SELECT exit without saving.

- **Distorted sound:** lower Bass and Volume / Gain
- **Hissing:** lower Treble
- **Too quiet:** press A 5 times on Volume / Gain to unlock the boost, then go slowly

**Save:** choose **OK - Save**, or **Save and Exit** to save and go back to the console menu.

**Undo:** choose **Remove / Original sound** in the app **before** deleting it from the card.

It does not repair a burned speaker. The LED effect needs a compatible handheld, such as the RF35H (flashing lights).
