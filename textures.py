"""Texturas del tablero (TEX0 de mr001/map.brres).

  python textures.py        saca todas las texturas originales a textures/original/
                            y una hoja con todas en textures/index.png

Para cambiar una: copia su PNG a textures/edited/ (mismo nombre y mismo tamano),
editala y ejecuta  python build_mod.py
"""
import struct
from pathlib import Path

import legacy  # noqa: F401  (pasa los nombres de archivo antiguos a los nuevos)
from PIL import Image, ImageDraw

AQUI = Path(__file__).resolve().parent
ORIGINALES = AQUI / "textures" / "original"
EDITADAS = AQUI / "textures" / "edited"

# formato -> (ancho de bloque, alto de bloque, bytes por bloque)
BLOQUES = {1: (8, 4, 32), 2: (8, 4, 32), 3: (4, 4, 32), 5: (4, 4, 32), 6: (4, 4, 64), 14: (8, 8, 32)}


def lista(d):
    """nombre -> (inicio de los datos, ancho, alto, formato, numero de mipmaps)"""
    res = {}
    i = d.find(b"TEX0")
    while i >= 0:
        if struct.unpack_from(">I", d, i + 8)[0] in (1, 3):
            datos, nombre = struct.unpack_from(">ii", d, i + 0x10)
            ancho, alto, formato, mips = struct.unpack_from(">HHII", d, i + 0x1C)
            largo = struct.unpack_from(">I", d, i + nombre - 4)[0]
            res[bytes(d[i + nombre:i + nombre + largo]).decode()] = (i + datos, ancho, alto, formato, mips)
        i = d.find(b"TEX0", i + 4)
    return res


def tamano(ancho, alto, formato):
    bw, bh, n = BLOQUES[formato]
    return ((ancho + bw - 1) // bw) * ((alto + bh - 1) // bh) * n


def rgb565(v):
    r, g, b = v >> 11, v >> 5 & 63, v & 31
    return (r << 3 | r >> 2, g << 2 | g >> 4, b << 3 | b >> 2)


def a565(c):
    return (c[0] * 31 + 127) // 255 << 11 | (c[1] * 63 + 127) // 255 << 5 | (c[2] * 31 + 127) // 255


def paleta(c0, c1):
    a, b = rgb565(c0), rgb565(c1)
    if c0 > c1:
        return [a + (255,), b + (255,),
                tuple((2 * x + y) // 3 for x, y in zip(a, b)) + (255,),
                tuple((x + 2 * y) // 3 for x, y in zip(a, b)) + (255,)]
    medio = tuple((x + y) // 2 for x, y in zip(a, b))
    return [a + (255,), b + (255,), medio + (255,), medio + (0,)]


def leer_bloque(b, formato):
    """Los pixeles RGBA de un bloque, por filas."""
    if formato == 1:
        return [(v, v, v, 255) for v in b]
    if formato == 2:
        return [((v & 15) * 17,) * 3 + ((v >> 4) * 17,) for v in b]
    if formato == 3:
        return [(b[i + 1],) * 3 + (b[i],) for i in range(0, 32, 2)]
    if formato == 5:
        res = []
        for (v,) in struct.iter_unpack(">H", b):
            if v & 0x8000:
                r, g, bl = v >> 10 & 31, v >> 5 & 31, v & 31
                res.append((r << 3 | r >> 2, g << 3 | g >> 2, bl << 3 | bl >> 2, 255))
            else:
                a = v >> 12 & 7
                res.append(((v >> 8 & 15) * 17, (v >> 4 & 15) * 17, (v & 15) * 17, a << 5 | a << 2 | a >> 1))
        return res
    if formato == 6:
        return [(b[i + 1], b[i + 32], b[i + 33], b[i]) for i in range(0, 32, 2)]
    res = [None] * 64  # CMPR: cuatro bloques 4x4 de tipo DXT1
    for n in range(4):
        c0, c1, bits = struct.unpack_from(">HHI", b, n * 8)
        colores = paleta(c0, c1)
        for k in range(16):
            x, y = (n % 2) * 4 + k % 4, (n // 2) * 4 + k // 4
            res[y * 8 + x] = colores[bits >> (30 - 2 * k) & 3]
    return res


def cmpr4(px):
    solidos = [p[:3] for p in px if p[3] >= 128]
    hueco = len(solidos) < 16
    if not solidos:
        return struct.pack(">HHI", 0, 0, 0xFFFFFFFF)
    # extremos: los dos colores mas separados a lo largo del canal que mas varia
    canal = max(range(3), key=lambda i: max(c[i] for c in solidos) - min(c[i] for c in solidos))
    c0 = a565(max(solidos, key=lambda c: c[canal]))
    c1 = a565(min(solidos, key=lambda c: c[canal]))
    if (c0 > c1) == hueco and c0 != c1:
        c0, c1 = c1, c0
    colores = paleta(c0, c1)
    usables = 3 if c0 <= c1 else 4
    bits = 0
    for p in px:
        if p[3] < 128:
            indice = 3
        else:
            indice = min(range(usables), key=lambda i: sum((p[k] - colores[i][k]) ** 2 for k in range(3)))
        bits = bits << 2 | indice
    return struct.pack(">HHI", c0, c1, bits)


def escribir_bloque(px, formato):
    gris = lambda p: (p[0] * 299 + p[1] * 587 + p[2] * 114 + 500) // 1000
    if formato == 1:
        return bytes(gris(p) for p in px)
    if formato == 2:
        return bytes(((p[3] + 8) // 17) << 4 | (gris(p) + 8) // 17 for p in px)
    if formato == 3:
        return bytes(v for p in px for v in (p[3], gris(p)))
    if formato == 5:
        res = bytearray()
        for r, g, b, a in px:
            if a >= 224:
                v = 0x8000 | (r >> 3) << 10 | (g >> 3) << 5 | b >> 3
            else:
                v = (a >> 5) << 12 | (r >> 4) << 8 | (g >> 4) << 4 | b >> 4
            res += struct.pack(">H", v)
        return bytes(res)
    if formato == 6:
        return bytes(v for p in px for v in (p[3], p[0])) + bytes(v for p in px for v in (p[1], p[2]))
    return b"".join(cmpr4([px[((n // 2) * 4 + y) * 8 + (n % 2) * 4 + x] for y in range(4) for x in range(4)])
                    for n in range(4))


def decodificar(datos, ancho, alto, formato):
    bw, bh, n = BLOQUES[formato]
    img = Image.new("RGBA", (ancho, alto))
    px, pos = img.load(), 0
    for by in range(0, alto, bh):
        for bx in range(0, ancho, bw):
            for k, color in enumerate(leer_bloque(datos[pos:pos + n], formato)):
                x, y = bx + k % bw, by + k // bw
                if x < ancho and y < alto:
                    px[x, y] = color
            pos += n
    return img


def codificar(img, formato):
    bw, bh, _ = BLOQUES[formato]
    ancho, alto = img.size
    px, res = img.load(), bytearray()
    for by in range(0, alto, bh):
        for bx in range(0, ancho, bw):
            res += escribir_bloque([px[min(bx + x, ancho - 1), min(by + y, alto - 1)]
                                    for y in range(bh) for x in range(bw)], formato)
    return bytes(res)


def aplicar(raw):
    """Mete en el modelo (bytearray) los PNG de textures/edited/. Devuelve cuantas cambia."""
    tabla = lista(raw)
    cambiadas = 0
    for png in sorted(EDITADAS.glob("*.png")):
        if png.stem not in tabla:
            raise SystemExit(f"{png.name}: no hay ninguna textura con ese nombre en el tablero")
        pos, ancho, alto, formato, mips = tabla[png.stem]
        img = Image.open(png).convert("RGBA")
        if img.size != (ancho, alto):
            raise SystemExit(f"{png.name}: mide {img.size[0]}x{img.size[1]} y tiene que medir {ancho}x{alto}")
        antes = decodificar(raw[pos:pos + tamano(ancho, alto, formato)], ancho, alto, formato)
        if img.tobytes() == antes.tobytes():
            print(f"{png.stem}: igual que la original, no se toca")
            continue
        for nivel in range(mips):
            w, h = max(1, ancho >> nivel), max(1, alto >> nivel)
            datos = codificar(img if nivel == 0 else img.resize((w, h), Image.LANCZOS), formato)
            raw[pos:pos + len(datos)] = datos
            pos += len(datos)
        cambiadas += 1
        print(f"textura cambiada: {png.stem} ({ancho}x{alto})")
    return cambiadas


def exportar(raw):
    ORIGINALES.mkdir(parents=True, exist_ok=True)
    EDITADAS.mkdir(parents=True, exist_ok=True)
    tabla = lista(raw)
    columnas, celda = 9, 150
    hoja = Image.new("RGB", (columnas * celda, -(-len(tabla) // columnas) * (celda + 16)), (40, 40, 48))
    lapiz = ImageDraw.Draw(hoja)
    for i, (nombre, (pos, ancho, alto, formato, _)) in enumerate(sorted(tabla.items())):
        img = decodificar(raw[pos:pos + tamano(ancho, alto, formato)], ancho, alto, formato)
        img.save(ORIGINALES / f"{nombre}.png")
        mini = img.copy()
        escala = min((celda - 6) / ancho, (celda - 6) / alto)
        mini = mini.resize((max(1, int(ancho * escala)), max(1, int(alto * escala))))
        x, y = i % columnas * celda, i // columnas * (celda + 16)
        hoja.paste(mini, (x + 3, y + 3), mini)
        lapiz.text((x + 4, y + celda), f"{nombre} {ancho}x{alto}", fill=(255, 255, 255))
    hoja.save(AQUI / "textures" / "index.png")
    print(f"{len(tabla)} texturas en {ORIGINALES}")


if __name__ == "__main__":
    import build_mod

    exportar(build_mod.mapa_base()[0])
