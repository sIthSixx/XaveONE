# Formatos de memory card de PS1 / PS1 memory card formats

Descripción escrita para XaveONE a partir de documentación pública
(principalmente *psx-spx* de Martin Korth). Los valores numéricos son
hexadecimales cuando llevan `0x`.

## Tarjeta cruda (128 KB)
- 131072 bytes = 16 bloques de 8 KB. Cada bloque = 64 "frames" de 128 bytes.
- Bloque 0 = directorio:
  - Frame 0: cabecera. Bytes `0-1` = `"MC"`, resto ceros, byte `0x7F` = checksum.
  - Frames 1-15: una entrada por bloque de datos (slot 0-14 en XaveONE).
  - Frames 16-35: lista de sectores dañados (`FFFFFFFF` = ninguno).
  - Frames 36-62: sin uso (normalmente `FF`).
  - Frame 63: copia de la cabecera (prueba de escritura).
- Checksum de cada frame del directorio: XOR de los bytes `0x00-0x7E`, guardado en `0x7F`.

### Entrada de directorio (128 bytes)
| Offset | Tamaño | Contenido |
|---|---|---|
| 0x00 | 4 | Estado del bloque (ver abajo) |
| 0x04 | 4 | Tamaño de la partida en bytes (solo en el primer bloque; 0 en los demás) |
| 0x08 | 2 | Siguiente slot de la cadena, `FFFF` = ninguno |
| 0x0A | 21 | Nombre de archivo ASCII (20 caracteres + 0), solo en el primer bloque |
| 0x7F | 1 | Checksum |

Estados: `51` primero · `52` intermedio · `53` último · `A0` libre ·
`A1/A2/A3` = primero/intermedio/último **borrados**. Una partida de un solo
bloque es `51` con siguiente = `FFFF`.

Borrar solo cambia `5x` por `Ax`: los datos siguen ahí y se pueden
recuperar mientras ningún bloque de la cadena se haya reutilizado.

### Nombre de archivo
`BA` = EE. UU., `BE` = Europa, `BI` = Japón, seguido del código del juego
(10 caracteres, p. ej. `SLUS-00594`) y un identificador elegido por el juego.

### Primer bloque de una partida
| Offset | Contenido |
|---|---|
| 0x00 | `"SC"` |
| 0x02 | Icono: `11`/`12`/`13` = 1/2/3 cuadros de animación |
| 0x03 | Número de bloques |
| 0x04 | Título, 64 bytes Shift-JIS |
| 0x60 | Paleta: 16 colores de 15 bits (R en bits 0-4, G 5-9, B 10-14; `0000` = transparente) |
| 0x80 | Cuadros del icono: 16×16 px, 4 bits por píxel, 128 bytes cada uno (nibble bajo = píxel izquierdo) |

## Contenedores de tarjeta completa
| Formato | Cómo se reconoce | Dónde empieza la tarjeta |
|---|---|---|
| Crudo | 131072 bytes y empieza con `MC` | 0 |
| DexDrive `.gme` | empieza con `123-456-STD` | `0xF40`. Comentarios de 256 bytes por slot desde `0x40`. Bytes 21-36 y 37-52: primer byte y byte 8 de los 16 frames del directorio |
| VGS `.vgs .mem` | empieza con `VgsM` | `0x40` |
| PSP/Vita `.vmp` | bytes 1-3 = `PMV` | `0x80` (lleva firma; escribirlo queda para más adelante) |

## Partidas sueltas
| Formato | Cómo se reconoce | Nombre | Datos |
|---|---|---|---|
| MCS `.mcs .ps1` | byte 0 = `0x51`, tamaño = 128 + n × 8 KB | en `0x0A` (entrada de directorio) | desde `0x80` |
| Action Replay `.psx` | `SC` en `0x36` | en `0x00` (20 bytes) | desde `0x36` |
| Cruda | empieza con `SC`, tamaño = n × 8 KB | el nombre del archivo | desde 0 |
| PS3 `.psv` | bytes 1-3 = `VSP`, byte `0x3C` = 1 | en `0x64` | desde `0x84` (lleva firma) |

## Tarjetas con microSD (BitFunx / PicoMemcard+)
- Tarjetas `N.MCR` en la raíz (0, 1, 2…), cada una cruda de 128 KB.
- Al encender carga el número más bajo. Con el mando del mismo puerto:
  `START+SELECT+↑/↓` cambia de tarjeta, `START+SELECT+△` crea una vacía.
- `index.txt` (opcional) asigna una tarjeta a cada juego.
- XaveONE solo toca los `N.MCR`.
