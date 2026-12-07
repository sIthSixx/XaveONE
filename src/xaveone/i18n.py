# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""Interface texts in Spanish and English.

Every text shown to the user lives here under a stable key, so adding a
language means adding one dictionary. ``tr("key", n=3)`` formats with
``str.format``.
"""

from __future__ import annotations

import locale

LANGUAGES = {"es": "Español", "en": "English"}

STRINGS: dict[str, dict[str, str]] = {
    "es": {
        "app.subtitle": "PS1 Save Bridge Tool",
        # top bar
        "device.none": "Conecta tu memory card por USB (con la consola apagada)",
        "device.found": "{name} conectada · {cards} tarjetas",
        "device.open_folder": "Abrir carpeta…",
        "device.open_folder.tip": "Elige a mano la carpeta raíz de una memory card con archivos 0.MCR, 1.MCR…",
        "device.eject": "Expulsar con seguridad",
        "device.eject.tip": "Termina de escribir y desconecta la tarjeta para llevarla a la consola.",
        "device.ejected": "Ya puedes desconectar la tarjeta y llevarla a la consola.",
        "device.eject_failed": "Windows no pudo expulsarla. Todo está guardado: ciérrala desde la bandeja del sistema.",
        "device.first_time": "¿Es esta tu memory card?\n\n{path}\n\nDale un nombre para reconocerla siempre.",
        "device.default_name": "Memory Card USB",
        "device.warning_both": "Recuerda: nunca la conectes al PC y a la consola a la vez.",
        "backups": "Copias de seguridad",
        "backups.tip": "Cada vez que XaveONE escribe, guarda antes una copia de lo que había.",
        "backups.empty": "Todavía no hay copias de seguridad.",
        "backups.open": "Abrir carpeta de copias",
        "language": "Idioma",
        # source panel
        "source.title": "ORIGEN",
        "source.emulators": "Emuladores",
        "source.emulators.tip": "Partidas de los emuladores instalados en este PC, encontradas automáticamente.",
        "source.file": "Archivo",
        "source.file.tip": "Arrastra aquí cualquier tarjeta o partida: XaveONE la reconoce por su contenido.",
        "source.collection": "Colección",
        "source.collection.tip": "Todas las partidas que has pasado alguna vez, guardadas en este PC.",
        "source.add_folder": "Añadir carpeta de emulador…",
        "source.refresh": "Buscar de nuevo",
        "source.no_emulators": "No encontré emuladores. Usa «Añadir carpeta de emulador…».",
        "source.drop_here": "Suelta aquí una tarjeta o partida\n(.mcr .mcd .srm .gme .mcs .psx …)\no pulsa para elegir archivos",
        "source.open_files": "Elegir archivos…",
        "source.collection_empty": "Tu colección está vacía. Cada partida que pases se guardará aquí.",
        "emulator.running": "{name} está abierto. Ciérralo antes: al cerrarse podría sobrescribir su tarjeta.",
        # card panel
        "card.title": "MI MEMORY CARD",
        "card.shelf": "Tarjetas",
        "card.label": "Tarjeta {n}",
        "card.free": "{free} de 15 bloques libres",
        "card.new": "+ Nueva tarjeta",
        "card.new.tip": "Crea la siguiente tarjeta vacía (como START+SELECT+△ en la consola).",
        "card.rename": "Renombrar",
        "card.rename.prompt": "Nombre para la tarjeta {n} (solo en XaveONE; el archivo sigue siendo {file}):",
        "card.empty": "Esta tarjeta está vacía. Arrastra partidas aquí desde la izquierda.",
        "card.show_deleted": "Papelera",
        "card.show_deleted.tip": "Muestra partidas borradas que todavía se pueden recuperar.",
        "card.no_device": "Conecta tu memory card o abre una carpeta para ver tus tarjetas.",
        # actions
        "action.to_console": "→  Pasar a la consola",
        "action.to_console.tip": "Copia las partidas seleccionadas a tu memory card.",
        "action.to_emulator": "←  Pasar al emulador",
        "action.to_emulator.tip": "Copia las partidas seleccionadas de tu memory card a la tarjeta del emulador elegida.",
        "action.export": "Exportar para…",
        "action.delete": "Borrar",
        "action.restore": "Recuperar",
        "action.cancel": "Cancelar",
        "action.confirm": "Pasar",
        # detail
        "detail.empty": "Elige una partida para ver sus detalles.",
        "detail.region": "Región",
        "detail.code": "Código",
        "detail.blocks": "Bloques",
        "detail.file": "Nombre en la tarjeta",
        "detail.deleted": "Borrada (se puede recuperar)",
        "detail.problem": "Aviso",
        "region.US": "EE. UU.",
        "region.EU": "Europa",
        "region.JP": "Japón",
        "region.unknown": "Desconocida",
        # transfer dialog
        "plan.title": "Confirmar",
        "plan.summary": "Vas a pasar {count} partida(s) a {target}. Antes se hará una copia de seguridad.",
        "plan.to_card": "{save}  →  tarjeta {n}",
        "plan.replaces": "{save}  →  reemplaza en tarjeta {n}",
        "plan.skipped": "{save}  ya está en la tarjeta {n} (se omite)",
        "plan.new_card": "Se creará la tarjeta nueva {n}.MCR",
        "plan.reuses_deleted": "Atención: se usarán huecos de partidas borradas en la tarjeta {n}; esas ya no se podrán recuperar.",
        "plan.regions": "Regiones: {regions}. Tu disco debe ser de la misma región que la partida.",
        "plan.nothing": "No hay nada que pasar: esas partidas ya están en tu tarjeta.",
        "plan.replace_question": "Algunas partidas ya existen con el mismo nombre. ¿Reemplazarlas por las nuevas?",
        "done.console": "Listo. {count} partida(s) guardadas y verificadas. Expulsa la tarjeta y llévala a la consola.",
        "done.emulator": "Listo. {count} partida(s) guardadas en {file}.",
        "export.title": "Exportar para…",
        "export.duckstation": "DuckStation / ePSXe / RetroArch (tarjeta .mcd)",
        "export.mcs": "Partida suelta universal (.mcs)",
        "export.psx": "Action Replay / GameShark (.psx)",
        "export.gme": "DexDrive (.gme)",
        "select.first": "Selecciona primero una o más partidas.",
        "select.emulator_card": "Elige en la izquierda la tarjeta del emulador de destino.",
        "confirm.delete": "¿Borrar «{title}»? Irá a la papelera y se podrá recuperar mientras su hueco no se reutilice.",
        # errors (by code)
        "device.no_cards": "Esa carpeta no tiene tarjetas N.MCR. ¿Crear aquí la tarjeta 0 vacía?",
        "device.choose": "Elige la carpeta raíz de tu memory card",
        "detail.multi": "{count} partidas seleccionadas",
        "export.save_as": "Guardar como",
        "export.pick_folder": "Elige la carpeta donde guardar las partidas",
        "done.export": "Exportado: {path}",
        "done.deleted": "{count} partida(s) enviadas a la papelera.",
        "done.restored": "{count} partida(s) recuperadas.",
        "file.unknown": "No reconocí estos archivos: {names}",
        "emulator.running_ask": "{name} está abierto. Al cerrarse podría sobrescribir su tarjeta y borrar lo que pases ahora.\n\n¿Continuar igualmente?",
        "app.crash": "XaveONE encontró un error inesperado. Se guardó el detalle en:\n{path}\n\nEnvíaselo al desarrollador.",
        "app.test_build": "Build de prueba",
        "files.cards": "Tarjetas y partidas de PS1",
        "files.all": "Todos los archivos",
        "error.title": "No se pudo completar",
        "error.unknown_format": "Ese archivo no es una tarjeta ni una partida que XaveONE conozca.",
        "error.bad_card": "La tarjeta parece dañada o incompleta.",
        "error.bad_save": "La partida parece dañada o incompleta.",
        "error.card_full": "No cabe: la tarjeta no tiene bloques libres suficientes.",
        "error.bad_slot": "No se pudo hacer con esa partida: {detail}",
        "error.not_supported_yet": "Ese formato llegará más adelante en la versión 1.0.",
        "error.write_verify_failed": "Se escribió pero la verificación falló. Tu copia de seguridad está a salvo.",
        "error.error": "Algo salió mal: {detail}",
    },
    "en": {
        "app.subtitle": "PS1 Save Bridge Tool",
        "device.none": "Plug in your memory card over USB (with the console off)",
        "device.found": "{name} connected · {cards} cards",
        "device.open_folder": "Open folder…",
        "device.open_folder.tip": "Pick the root folder of a memory card that has 0.MCR, 1.MCR… files.",
        "device.eject": "Safely eject",
        "device.eject.tip": "Finish writing and unplug the card to take it to the console.",
        "device.ejected": "You can unplug the card now and take it to the console.",
        "device.eject_failed": "Windows could not eject it. Everything is saved: eject it from the system tray.",
        "device.first_time": "Is this your memory card?\n\n{path}\n\nGive it a name so XaveONE always recognises it.",
        "device.default_name": "USB Memory Card",
        "device.warning_both": "Remember: never plug it into the PC and the console at the same time.",
        "backups": "Backups",
        "backups.tip": "Every time XaveONE writes, it first keeps a copy of what was there.",
        "backups.empty": "No backups yet.",
        "backups.open": "Open backups folder",
        "language": "Language",
        "source.title": "SOURCE",
        "source.emulators": "Emulators",
        "source.emulators.tip": "Saves from the emulators installed on this PC, found automatically.",
        "source.file": "File",
        "source.file.tip": "Drop any card or save here: XaveONE recognises it by its content.",
        "source.collection": "Collection",
        "source.collection.tip": "Every save you have ever transferred, kept on this PC.",
        "source.add_folder": "Add emulator folder…",
        "source.refresh": "Search again",
        "source.no_emulators": "No emulators found. Use “Add emulator folder…”.",
        "source.drop_here": "Drop a card or save here\n(.mcr .mcd .srm .gme .mcs .psx …)\nor click to choose files",
        "source.open_files": "Choose files…",
        "source.collection_empty": "Your collection is empty. Every save you transfer will be kept here.",
        "emulator.running": "{name} is open. Close it first: on exit it could overwrite its card.",
        "card.title": "MY MEMORY CARD",
        "card.shelf": "Cards",
        "card.label": "Card {n}",
        "card.free": "{free} of 15 blocks free",
        "card.new": "+ New card",
        "card.new.tip": "Create the next empty card (like START+SELECT+△ on the console).",
        "card.rename": "Rename",
        "card.rename.prompt": "Name for card {n} (only inside XaveONE; the file stays {file}):",
        "card.empty": "This card is empty. Drag saves here from the left.",
        "card.show_deleted": "Trash",
        "card.show_deleted.tip": "Show deleted saves that can still be recovered.",
        "card.no_device": "Plug in your memory card or open a folder to see your cards.",
        "action.to_console": "→  Send to console",
        "action.to_console.tip": "Copy the selected saves to your memory card.",
        "action.to_emulator": "←  Send to emulator",
        "action.to_emulator.tip": "Copy the selected saves from your memory card to the chosen emulator card.",
        "action.export": "Export for…",
        "action.delete": "Delete",
        "action.restore": "Recover",
        "action.cancel": "Cancel",
        "action.confirm": "Send",
        "detail.empty": "Pick a save to see its details.",
        "detail.region": "Region",
        "detail.code": "Code",
        "detail.blocks": "Blocks",
        "detail.file": "Name on the card",
        "detail.deleted": "Deleted (can be recovered)",
        "detail.problem": "Warning",
        "region.US": "USA",
        "region.EU": "Europe",
        "region.JP": "Japan",
        "region.unknown": "Unknown",
        "plan.title": "Confirm",
        "plan.summary": "You are about to send {count} save(s) to {target}. A backup is made first.",
        "plan.to_card": "{save}  →  card {n}",
        "plan.replaces": "{save}  →  replaces on card {n}",
        "plan.skipped": "{save}  is already on card {n} (skipped)",
        "plan.new_card": "New card {n}.MCR will be created",
        "plan.reuses_deleted": "Note: deleted saves on card {n} will be overwritten and can no longer be recovered.",
        "plan.regions": "Regions: {regions}. Your disc must be the same region as the save.",
        "plan.nothing": "Nothing to send: those saves are already on your card.",
        "plan.replace_question": "Some saves already exist with the same name. Replace them with the new ones?",
        "done.console": "Done. {count} save(s) written and verified. Eject the card and take it to the console.",
        "done.emulator": "Done. {count} save(s) written to {file}.",
        "export.title": "Export for…",
        "export.duckstation": "DuckStation / ePSXe / RetroArch (.mcd card)",
        "export.mcs": "Universal single save (.mcs)",
        "export.psx": "Action Replay / GameShark (.psx)",
        "export.gme": "DexDrive (.gme)",
        "select.first": "Select one or more saves first.",
        "select.emulator_card": "Pick the destination emulator card on the left.",
        "confirm.delete": "Delete “{title}”? It goes to the trash and can be recovered while its space is not reused.",
        "device.no_cards": "That folder has no N.MCR cards. Create an empty card 0 here?",
        "device.choose": "Pick the root folder of your memory card",
        "detail.multi": "{count} saves selected",
        "export.save_as": "Save as",
        "export.pick_folder": "Pick the folder for the saves",
        "done.export": "Exported: {path}",
        "done.deleted": "{count} save(s) moved to the trash.",
        "done.restored": "{count} save(s) recovered.",
        "file.unknown": "I did not recognise these files: {names}",
        "emulator.running_ask": "{name} is open. On exit it could overwrite its card and erase what you send now.\n\nContinue anyway?",
        "app.crash": "XaveONE hit an unexpected error. The details were saved to:\n{path}\n\nPlease send them to the developer.",
        "app.test_build": "Test build",
        "files.cards": "PS1 cards and saves",
        "files.all": "All files",
        "error.title": "Could not finish",
        "error.unknown_format": "That file is not a card or save XaveONE knows.",
        "error.bad_card": "The card looks damaged or incomplete.",
        "error.bad_save": "The save looks damaged or incomplete.",
        "error.card_full": "It does not fit: the card does not have enough free blocks.",
        "error.bad_slot": "Could not do that with this save: {detail}",
        "error.not_supported_yet": "That format arrives later in version 1.0.",
        "error.write_verify_failed": "It was written but verification failed. Your backup is safe.",
        "error.error": "Something went wrong: {detail}",
    },
}

_current = "es"


def system_language() -> str:
    try:
        code = (locale.getlocale()[0] or "").lower()
    except ValueError:
        code = ""
    return "es" if code.startswith("es") or "spanish" in code else "en"


def set_language(lang: str) -> None:
    global _current
    _current = lang if lang in STRINGS else "en"


def current_language() -> str:
    return _current


def tr(key: str, **values: object) -> str:
    text = STRINGS[_current].get(key) or STRINGS["en"].get(key) or key
    try:
        return text.format(**values)
    except (KeyError, IndexError):
        return text


def error_text(error: Exception) -> str:
    code = getattr(error, "code", "error")
    key = f"error.{code}"
    if key not in STRINGS[_current]:
        key = "error.error"
    return tr(key, detail=str(error))
