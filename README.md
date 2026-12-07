# XaveONE — PS1 Save Bridge Tool

**ES** · Pasa tus partidas de PlayStation 1 del emulador a tu consola real, y al revés, en pocos clics y sin saber nada de formatos.

**EN** · Move your PlayStation 1 saves from emulators to your real console, and back, in a few clicks and without knowing anything about file formats.

> Estado / Status: **0.7.0** (en desarrollo / in development). La 1.0 llegará con más funciones. / 1.0 will come with more features.

### Descargar / Download
En [Releases](https://github.com/sIthSixx/XaveONE/releases), cada versión trae / every version comes with:
- `XaveONE_vX.Y.Z_Installer.exe` — instalador (sin permisos de administrador / no admin rights needed).
- `XaveONE_vX.Y.Z_Portable.zip` — versión portable: descomprime y abre `XaveONE.exe`; tus datos quedan en `XaveONE-data` junto al programa. / unzip and open `XaveONE.exe`; your data stays in `XaveONE-data` next to it.

---

## Español

### Qué hace
- Entiende las memory cards modernas con microSD (BitFunx PSxMemCard, PicoMemcard+ y similares) que guardan varias tarjetas `0.MCR`, `1.MCR`, `2.MCR`… en la raíz, y las muestra como una estantería.
- Mete partidas en la tarjeta que elijas, llena una tarjeta antes de crear otra y crea la siguiente sola cuando hace falta.
- Reconoce cada archivo por su contenido, no por su extensión: `.MCR`, `.mcd`, `.srm`… son lo mismo.
- Convierte entre formatos de tarjeta completa y de partida suelta.
- Nunca pierde una partida: copia de seguridad antes de cada escritura y verificación después.
- Expulsa la memory card con seguridad desde el propio programa.
- Se actualiza solo: cuando hay una versión nueva aparece un aviso con el botón **Actualizar** (en la versión instalada descarga e instala; en la portable abre la página de la versión). Se puede desactivar en el menú **⋯**.

### Formatos
| Tipo | Formato | Leer | Escribir |
|---|---|---|---|
| Tarjeta completa | Crudo (.mcr .mcd .bin .mc .srm .vm1 .vmc .ddf .mci .ps .psm) | ✓ | ✓ |
| Tarjeta completa | DexDrive (.gme) | ✓ | ✓ |
| Tarjeta completa | VGS / Bleem (.vgs .mem) | ✓ | ✓ |
| Tarjeta completa | PSP / Vita (.vmp) | ✓ | más adelante en 1.0 |
| Partida suelta | MCS (.mcs .ps1) | ✓ | ✓ |
| Partida suelta | Action Replay / GameShark (.psx .mcb .mcx .pda) | ✓ | ✓ |
| Partida suelta | Cruda (nombre tipo `BASLUS-00594…`) | ✓ | ✓ |
| Partida suelta | PS3 (.psv) | ✓ | más adelante en 1.0 |

### Abrir la interfaz desde el código
```
pip install -e ".[gui]"
python -m xaveone.gui
```

### Línea de comandos
Requiere Python 3.11 o superior.
```
pip install -e .
xaveone-cli info shared_card_1.mcd          # qué contiene un archivo
xaveone-cli shelf E:\                       # tus tarjetas N.MCR
xaveone-cli send shared_card_1.mcd E:\ --dry-run   # ver el plan sin escribir
xaveone-cli send shared_card_1.mcd E:\      # pasar a la consola
```
Las copias de seguridad quedan en `%APPDATA%\XaveONE\backups` (en la portable, en `XaveONE-data\backups`).

**Importante:** nunca conectes la memory card al PC y a la consola a la vez. Hazlo todo con la consola apagada.

---

## English

### What it does
- Understands modern microSD memory cards (BitFunx PSxMemCard, PicoMemcard+ and similar) that keep many `0.MCR`, `1.MCR`, `2.MCR`… cards in their root, and shows them as a shelf.
- Puts saves on the card you choose, fills a card before starting another, and creates the next one when needed.
- Recognises every file by its content, not its extension.
- Converts between full-card and single-save formats.
- Never loses a save: backup before every write, verification after.
- Safely ejects the memory card from inside the program.
- Updates itself: when a new version is out, a banner with an **Update** button appears (the installed copy downloads and installs it; the portable copy opens the release page). It can be turned off in the **⋯** menu.

### Try it now (command line)
Requires Python 3.11+. See the Spanish section for commands; they are the same.

**Important:** never plug the memory card into the PC and the console at the same time.

---

## Desarrollo / Development
```
pip install -e ".[dev]"
pytest
```
Compilar / build (Windows): `.\packaging\build.ps1` → `dist\XaveONE\XaveONE.exe`; con / with `-Installer` (Inno Setup) también el instalador y el zip portable en `Output\`.
Estructura / layout: `src/xaveone/core` (tarjeta y formatos, sin interfaz), `devices` (conectores), `services` (copias, transferencias), `cli.py`. La especificación de formatos está en [docs/FORMATS.md](docs/FORMATS.md).

## Autor / Author
**César Neftalí Ureña** — © 2026.

## Licencia / License
GNU GPL v3 o posterior / or later. Ver / see [LICENSE](LICENSE).

XaveONE no está afiliado a Sony Interactive Entertainment. "PlayStation" es una marca de Sony. / XaveONE is not affiliated with Sony Interactive Entertainment.
