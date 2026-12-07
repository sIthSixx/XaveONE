<p align="center">
  <img src="docs/img/logo.png" width="160" alt="XaveONE">
</p>

<h1 align="center">XaveONE — PS1 Save Bridge Tool</h1>

<p align="center">
  <b>ES</b> · Pasa tus partidas de PlayStation 1 del emulador a tu consola real, y al revés, en pocos clics y sin saber nada de formatos.<br>
  <b>EN</b> · Move your PlayStation 1 saves from emulators to your real console, and back, in a few clicks and without knowing anything about file formats.
</p>

<p align="center">
  <a href="https://github.com/sIthSixx/XaveONE/releases/latest"><b>⬇ Descargar / Download</b></a> ·
  <a href="CHANGELOG.md">Historial de versiones / Changelog</a> ·
  <a href="#español">Español</a> ·
  <a href="#english">English</a>
</p>

![XaveONE](docs/img/xaveone_es.png)

---

## Español

### Qué es
XaveONE es el puente entre tus partidas de emulador y tu PlayStation 1 de verdad. Está pensado para las **memory cards modernas con microSD** (BitFunx PSxMemCard, PicoMemcard+ y similares), que guardan muchas tarjetas `0.MCR`, `1.MCR`, `2.MCR`… dentro de una sola: XaveONE las muestra como una estantería y te deja mover partidas sueltas entre el PC y la consola sin copiar tarjetas enteras.

### Qué hace
- **Detecta tu memory card** al conectarla por USB (reconoce la BitFunx como *PicoMemcard+*) y la **expulsa con seguridad** desde el propio programa.
- **Encuentra tus emuladores** (DuckStation, ePSXe, RetroArch, PCSX-Redux) y sus tarjetas, o abre cualquier archivo que tengas.
- **Pasa partidas a la tarjeta que tú elijas**: la misma partida puede estar en varias tarjetas; solo se omite si ya está en la elegida. Si no cabe, te dice adónde irá.
- **Y al revés**: saca partidas de tu memory card a la tarjeta de tu emulador, conservando su formato.
- **Reconoce cada archivo por su contenido**, no por su extensión: `.MCR`, `.mcd`, `.srm`… da igual cómo se llamen.
- **Exporta** a los formatos de partida suelta y de tarjeta completa más usados.
- **Nunca pierde una partida**: copia de seguridad antes de cada escritura, escritura segura y verificación después. Papelera para recuperar partidas borradas.
- **Tarjeta 3D**: tu memory card gira en el panel de detalle con el icono animado del juego en su etiqueta, dibujada como lo hacía la PS1.
- **Se actualiza sola**: cuando sale una versión nueva aparece un aviso con el botón **Actualizar**.
- En **español e inglés**.

### Descargar e instalar
En [Releases](https://github.com/sIthSixx/XaveONE/releases) cada versión trae:
- **`XaveONE_vX.Y.Z_Installer.exe`** — instalador. No pide permisos de administrador y se actualiza solo.
- **`XaveONE_vX.Y.Z_Portable.zip`** — versión portable: descomprime y abre `XaveONE.exe`. Tus datos quedan en `XaveONE-data`, junto al programa.

Windows 10 u 11 de 64 bits.

### Cómo se usa
1. **Apaga la consola**, saca la memory card y conéctala al PC por USB. XaveONE la detecta sola.
2. A la izquierda, en **Origen**, elige partidas: de tus emuladores, de un archivo (también puedes arrastrarlo a la ventana) o de tu colección.
3. A la derecha, en la estantería, **elige la tarjeta** (`0.MCR`, `1.MCR`…) donde quieres ponerlas.
4. Pulsa **Pasar a la consola**. Revisa el plan (puedes cambiar la tarjeta en «Pasar a:») y confirma.
5. Pulsa **Expulsar con seguridad**, desconéctala y métela en la consola.

Para el camino inverso, elige partidas en tu tarjeta y una tarjeta de emulador a la izquierda, y pulsa **Pasar al emulador**.

> **Importante:** nunca conectes la memory card al PC y a la consola a la vez.

En la BitFunx se cambia de tarjeta desde el mando con **START + SELECT + ↑ / ↓**.

### Formatos
| Tipo | Formato | Leer | Escribir |
|---|---|---|---|
| Tarjeta completa | Crudo (.mcr .mcd .bin .mc .srm .vm1 .vmc .ddf .mci .ps .psm) | ✓ | ✓ |
| Tarjeta completa | DexDrive (.gme) | ✓ | ✓ |
| Tarjeta completa | VGS / Bleem (.vgs .mem) | ✓ | ✓ |
| Tarjeta completa | PSP / Vita (.vmp) | ✓ | más adelante |
| Partida suelta | MCS (.mcs .ps1) | ✓ | ✓ |
| Partida suelta | Action Replay / GameShark (.psx .mcb .mcx .pda) | ✓ | ✓ |
| Partida suelta | Cruda (nombre tipo `BASLUS-00594…`) | ✓ | ✓ |
| Partida suelta | PS3 (.psv) | ✓ | más adelante |

### Dónde guarda tus cosas
- Ajustes, colección y copias de seguridad: `%APPDATA%\XaveONE` (en la portable, `XaveONE-data`).
- Desinstalar XaveONE **no borra** tus copias de seguridad ni tu colección.

### Línea de comandos
Para quien la prefiera (requiere Python 3.11 o superior):
```
pip install -e .
xaveone-cli info shared_card_1.mcd                  # qué contiene un archivo
xaveone-cli shelf E:\                               # tus tarjetas N.MCR
xaveone-cli send shared_card_1.mcd E:\ --card 1 --dry-run   # ver el plan sin escribir
xaveone-cli send shared_card_1.mcd E:\ --card 1     # pasar a la tarjeta 1
```

---

## English

### What it is
XaveONE is the bridge between your emulator saves and your real PlayStation 1. It is made for **modern microSD memory cards** (BitFunx PSxMemCard, PicoMemcard+ and similar), which keep many `0.MCR`, `1.MCR`, `2.MCR`… cards inside one: XaveONE shows them as a shelf and lets you move single saves between the PC and the console without copying whole cards.

![XaveONE](docs/img/xaveone_en.png)

### What it does
- **Detects your memory card** when you plug it in over USB (the BitFunx shows as *PicoMemcard+*) and **safely ejects** it from inside the program.
- **Finds your emulators** (DuckStation, ePSXe, RetroArch, PCSX-Redux) and their cards, or opens any file you have.
- **Sends saves to the card you choose**: the same save can be on several cards; it is only skipped if the chosen card already has it. If it does not fit, it tells you where it will go.
- **And back**: takes saves from your memory card to your emulator's card, keeping its format.
- **Recognises every file by its content**, not its extension.
- **Exports** to the most common single-save and full-card formats.
- **Never loses a save**: backup before every write, safe writing and verification afterwards. A trash bin to recover deleted saves.
- **3D card**: your memory card turns in the detail panel with the game's animated icon on its label, drawn the way the PS1 drew.
- **Updates itself**: when a new version is out, a banner with an **Update** button appears.
- In **Spanish and English**.

### Download and install
Every version in [Releases](https://github.com/sIthSixx/XaveONE/releases) comes with:
- **`XaveONE_vX.Y.Z_Installer.exe`** — installer. No admin rights needed, updates itself.
- **`XaveONE_vX.Y.Z_Portable.zip`** — portable version: unzip and open `XaveONE.exe`. Your data stays in `XaveONE-data`, next to it.

Windows 10 or 11, 64-bit.

### How to use it
1. **Turn the console off**, take the memory card out and plug it into the PC over USB. XaveONE finds it.
2. On the left, in **Source**, pick saves: from your emulators, from a file (you can also drop it on the window) or from your collection.
3. On the right, on the shelf, **pick the card** (`0.MCR`, `1.MCR`…) you want them on.
4. Press **Send to console**. Check the plan (you can change the card in "Send to:") and confirm.
5. Press **Safely eject**, unplug it and put it in the console.

To go the other way, pick saves on your card and an emulator card on the left, and press **Send to emulator**.

> **Important:** never plug the memory card into the PC and the console at the same time.

On the BitFunx, switch cards from the controller with **START + SELECT + ↑ / ↓**.

The format table and the command line are the same as in the Spanish section.

---

## Desarrollo / Development
```
pip install -e ".[dev,gui]"
pytest
python -m xaveone.gui
```
- Compilar / build (Windows): `.\packaging\build.ps1` → `dist\XaveONE\XaveONE.exe`; con / with `-Installer` (Inno Setup) también el instalador y el zip portable en `Output\`.
- Estructura / layout: `src/xaveone/core` (tarjeta y formatos, sin interfaz / card and formats, no UI), `devices` (conectores / connectors), `services` (copias, transferencias / backups, transfers), `gui`, `cli.py`.
- Especificación de formatos / format spec: [docs/FORMATS.md](docs/FORMATS.md).
- Código escrito desde cero / code written from scratch.

## Autor / Author
**César Neftalí Ureña** — © 2026. Icono y modelo 3D de la memory card: César Neftalí Ureña. / Icon and 3D memory card model: César Neftalí Ureña.

## Licencia / License
GNU GPL v3 o posterior / or later. Ver / see [LICENSE](LICENSE).

XaveONE no está afiliado a Sony Interactive Entertainment. "PlayStation" es una marca de Sony. / XaveONE is not affiliated with Sony Interactive Entertainment. "PlayStation" is a trademark of Sony.
