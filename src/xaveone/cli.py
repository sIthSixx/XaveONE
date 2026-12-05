# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""Command line for XaveONE (tests and advanced users).

Examples::

    xaveone-cli info shared_card_1.mcd
    xaveone-cli shelf E:\\
    xaveone-cli send shared_card_1.mcd E:\\          # emulator -> console
    xaveone-cli convert 0.MCR my_card.gme
    xaveone-cli export 0.MCR 0 --to mcs
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .core import (
    FORMATS,
    CardFormat,
    Kind,
    MemoryCard,
    SaveFormat,
    XaveError,
    open_file,
    suggested_filename,
    write_card,
    write_save,
)
from .devices.multicard import MultiCardDevice
from .services.storage import BackupStore, safe_write
from .services.transfer import Duplicate, apply_transfer, plan_transfer


def _print_card(card: MemoryCard, show_deleted: bool = True) -> None:
    print(f"  Bloques usados / used: {card.used_blocks}/15   libres / free: {card.free_blocks}")
    for item in card.saves(include_deleted=show_deleted):
        s = item.save
        mark = "  [borrada / deleted]" if item.deleted else ""
        slots = ",".join(str(x) for x in item.slots)
        print(f"  slot {item.first_slot:>2}  {s.filename:<20} {s.region or '??'}  "
              f"{s.block_count} bl  [{slots}]  {s.title}{mark}")
        if item.problem:
            print(f"           ! {item.problem}")
    for problem in card.problems():
        print(f"  ! {problem}")


def cmd_info(args: argparse.Namespace) -> int:
    opened = open_file(args.file)
    if opened.kind is Kind.CARD:
        print(f"{opened.path.name}: tarjeta completa / full card ({opened.format.value})")
        _print_card(opened.card)
    else:
        s = opened.save
        print(f"{opened.path.name}: partida suelta / single save ({opened.format.value})")
        print(f"  {s.filename}  {s.region or '??'}  {s.block_count} bl  {s.title}")
    return 0


def cmd_shelf(args: argparse.Namespace) -> int:
    device = MultiCardDevice(args.folder)
    cards = device.cards()
    if not cards:
        print("No hay tarjetas N.MCR aquí / no N.MCR cards here")
        return 1
    for shelf in cards:
        print(f"Tarjeta / card {shelf.number}  ({shelf.path.name})")
        if not shelf.size_ok:
            print(f"  ! tamaño incorrecto / wrong size: {shelf.size} bytes")
            continue
        _print_card(device.load(shelf.number), show_deleted=False)
    return 0


def _saves_from(path: Path):
    opened = open_file(path)
    if opened.kind is Kind.CARD:
        return [item.save for item in opened.card.saves()]
    return [opened.save]


def cmd_send(args: argparse.Namespace) -> int:
    device = MultiCardDevice(args.device)
    saves = []
    for source in args.sources:
        saves.extend(_saves_from(Path(source)))
    if args.only:
        saves = [s for s in saves if s.filename in set(args.only)]
    plan = plan_transfer(device, saves, preferred=args.card,
                         duplicate=Duplicate.REPLACE if args.replace else Duplicate.SKIP)
    for p in plan.placements:
        verb = "reemplaza / replaces" if p.replaces else "->"
        print(f"  {p.save.filename:<20} {verb} tarjeta / card {p.card_number}")
    for save, number in plan.skipped:
        print(f"  {save.filename:<20} ya está en / already on card {number} (omitida / skipped)")
    for number in plan.new_cards:
        print(f"  + nueva tarjeta / new card {number}.MCR")
    if not plan.placements:
        print("Nada que pasar / nothing to send")
        return 0
    if args.dry_run:
        print("(simulación, no se escribió nada / dry run, nothing written)")
        return 0
    for result in apply_transfer(device, plan, BackupStore()):
        backup = f"  copia / backup: {result.backup.copy}" if result.backup else ""
        print(f"  OK {result.path.name} verificado / verified{backup}")
    print("Listo. Expulsa la tarjeta con seguridad / Done. Safely eject the card.")
    return 0


def cmd_convert(args: argparse.Namespace) -> int:
    opened = open_file(args.source)
    if opened.kind is not Kind.CARD:
        print("Solo se convierten tarjetas completas; usa 'export' para partidas.")
        return 1
    fmt = CardFormat(args.to) if args.to else _card_format_for(Path(args.dest))
    safe_write(Path(args.dest), write_card(opened.card, fmt), BackupStore())
    print(f"OK {args.dest} ({fmt.value})")
    return 0


def _card_format_for(path: Path) -> CardFormat:
    suffix = path.suffix.lower()
    for fmt, info in FORMATS.items():
        if isinstance(fmt, CardFormat) and suffix in info.extensions:
            return fmt
    return CardFormat.RAW


def cmd_export(args: argparse.Namespace) -> int:
    opened = open_file(args.card)
    if opened.kind is not Kind.CARD:
        print("El origen debe ser una tarjeta / source must be a card")
        return 1
    item = opened.card.save_at(args.slot)
    fmt = SaveFormat(args.to)
    out = Path(args.out) if args.out else Path(suggested_filename(item.save, fmt))
    safe_write(out, write_save(item.save, fmt), BackupStore())
    print(f"OK {out}")
    return 0


def cmd_new_card(args: argparse.Namespace) -> int:
    shelf = MultiCardDevice(args.device).create_card(BackupStore())
    print(f"OK {shelf.path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="xaveone-cli",
        description="XaveONE — PS1 Save Bridge Tool",
    )
    parser.add_argument("--version", action="version", version=f"XaveONE {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("info", help="qué es un archivo y qué contiene / what a file is")
    p.add_argument("file")
    p.set_defaults(func=cmd_info)

    p = sub.add_parser("shelf", help="lista las tarjetas N.MCR / list N.MCR cards")
    p.add_argument("folder")
    p.set_defaults(func=cmd_shelf)

    p = sub.add_parser("send", help="pasa partidas a la memory card / send saves to the card")
    p.add_argument("sources", nargs="+", help="tarjetas o partidas de origen")
    p.add_argument("device", help="raíz de la memory card (ej. E:\\)")
    p.add_argument("--card", type=int, help="tarjeta preferida / preferred card number")
    p.add_argument("--only", nargs="*", help="solo estos nombres de partida")
    p.add_argument("--replace", action="store_true", help="reemplaza partidas repetidas")
    p.add_argument("--dry-run", action="store_true", help="solo muestra el plan")
    p.set_defaults(func=cmd_send)

    p = sub.add_parser("convert", help="convierte una tarjeta completa / convert a full card")
    p.add_argument("source")
    p.add_argument("dest")
    p.add_argument("--to", choices=[f.value for f in CardFormat])
    p.set_defaults(func=cmd_convert)

    p = sub.add_parser("export", help="exporta una partida / export one save")
    p.add_argument("card")
    p.add_argument("slot", type=int)
    p.add_argument("--to", choices=[f.value for f in SaveFormat], default="mcs")
    p.add_argument("--out")
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("new-card", help="crea la siguiente tarjeta vacía / create next empty card")
    p.add_argument("device")
    p.set_defaults(func=cmd_new_card)
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except XaveError as error:
        print(f"Error ({error.code}): {error}", file=sys.stderr)
        return 2
