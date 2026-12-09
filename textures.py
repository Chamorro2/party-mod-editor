"""Board textures (TEX0 in mr001/map.brres).

  python textures.py        exports every original texture to textures/original/
                            and a sheet with all of them to textures/index.png

To change one: copy its PNG to textures/edited/ (same name and same size),
edit it and run  python build_mod.py
"""
import struct
from pathlib import Path

import legacy  # noqa: F401  (renames files and keys from the old Spanish names)
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ORIGINAL = HERE / "textures" / "original"
EDITED = HERE / "textures" / "edited"

# format -> (block width, block height, bytes per block)
BLOCKS = {1: (8, 4, 32), 2: (8, 4, 32), 3: (4, 4, 32), 5: (4, 4, 32), 6: (4, 4, 64), 14: (8, 8, 32)}


def table(d):
    """name -> (start of the data, width, height, format, number of mipmaps)"""
    res = {}
    i = d.find(b"TEX0")
    while i >= 0:
        if struct.unpack_from(">I", d, i + 8)[0] in (1, 3):
            data, name = struct.unpack_from(">ii", d, i + 0x10)
            width, height, fmt, mips = struct.unpack_from(">HHII", d, i + 0x1C)
            length = struct.unpack_from(">I", d, i + name - 4)[0]
            res[bytes(d[i + name:i + name + length]).decode()] = (i + data, width, height, fmt, mips)
        i = d.find(b"TEX0", i + 4)
    return res


def size(width, height, fmt):
    bw, bh, n = BLOCKS[fmt]
    return ((width + bw - 1) // bw) * ((height + bh - 1) // bh) * n


def rgb565(v):
    r, g, b = v >> 11, v >> 5 & 63, v & 31
    return (r << 3 | r >> 2, g << 2 | g >> 4, b << 3 | b >> 2)


def to565(c):
    return (c[0] * 31 + 127) // 255 << 11 | (c[1] * 63 + 127) // 255 << 5 | (c[2] * 31 + 127) // 255


def palette(c0, c1):
    a, b = rgb565(c0), rgb565(c1)
    if c0 > c1:
        return [a + (255,), b + (255,),
                tuple((2 * x + y) // 3 for x, y in zip(a, b)) + (255,),
                tuple((x + 2 * y) // 3 for x, y in zip(a, b)) + (255,)]
    middle = tuple((x + y) // 2 for x, y in zip(a, b))
    return [a + (255,), b + (255,), middle + (255,), middle + (0,)]


def read_block(b, fmt):
    """The RGBA pixels of a block, row by row."""
    if fmt == 1:
        return [(v, v, v, 255) for v in b]
    if fmt == 2:
        return [((v & 15) * 17,) * 3 + ((v >> 4) * 17,) for v in b]
    if fmt == 3:
        return [(b[i + 1],) * 3 + (b[i],) for i in range(0, 32, 2)]
    if fmt == 5:
        res = []
        for (v,) in struct.iter_unpack(">H", b):
            if v & 0x8000:
                r, g, bl = v >> 10 & 31, v >> 5 & 31, v & 31
                res.append((r << 3 | r >> 2, g << 3 | g >> 2, bl << 3 | bl >> 2, 255))
            else:
                a = v >> 12 & 7
                res.append(((v >> 8 & 15) * 17, (v >> 4 & 15) * 17, (v & 15) * 17, a << 5 | a << 2 | a >> 1))
        return res
    if fmt == 6:
        return [(b[i + 1], b[i + 32], b[i + 33], b[i]) for i in range(0, 32, 2)]
    res = [None] * 64  # CMPR: four 4x4 DXT1 blocks
    for n in range(4):
        c0, c1, bits = struct.unpack_from(">HHI", b, n * 8)
        colours = palette(c0, c1)
        for k in range(16):
            x, y = (n % 2) * 4 + k % 4, (n // 2) * 4 + k // 4
            res[y * 8 + x] = colours[bits >> (30 - 2 * k) & 3]
    return res


def cmpr4(px):
    solid = [p[:3] for p in px if p[3] >= 128]
    has_holes = len(solid) < 16
    if not solid:
        return struct.pack(">HHI", 0, 0, 0xFFFFFFFF)
    # endpoints: the two colours furthest apart along the channel that varies the most
    channel = max(range(3), key=lambda i: max(c[i] for c in solid) - min(c[i] for c in solid))
    c0 = to565(max(solid, key=lambda c: c[channel]))
    c1 = to565(min(solid, key=lambda c: c[channel]))
    if (c0 > c1) == has_holes and c0 != c1:
        c0, c1 = c1, c0
    colours = palette(c0, c1)
    usable = 3 if c0 <= c1 else 4
    bits = 0
    for p in px:
        if p[3] < 128:
            index = 3
        else:
            index = min(range(usable), key=lambda i: sum((p[k] - colours[i][k]) ** 2 for k in range(3)))
        bits = bits << 2 | index
    return struct.pack(">HHI", c0, c1, bits)


def write_block(px, fmt):
    grey = lambda p: (p[0] * 299 + p[1] * 587 + p[2] * 114 + 500) // 1000
    if fmt == 1:
        return bytes(grey(p) for p in px)
    if fmt == 2:
        return bytes(((p[3] + 8) // 17) << 4 | (grey(p) + 8) // 17 for p in px)
    if fmt == 3:
        return bytes(v for p in px for v in (p[3], grey(p)))
    if fmt == 5:
        res = bytearray()
        for r, g, b, a in px:
            if a >= 224:
                v = 0x8000 | (r >> 3) << 10 | (g >> 3) << 5 | b >> 3
            else:
                v = (a >> 5) << 12 | (r >> 4) << 8 | (g >> 4) << 4 | b >> 4
            res += struct.pack(">H", v)
        return bytes(res)
    if fmt == 6:
        return bytes(v for p in px for v in (p[3], p[0])) + bytes(v for p in px for v in (p[1], p[2]))
    return b"".join(cmpr4([px[((n // 2) * 4 + y) * 8 + (n % 2) * 4 + x] for y in range(4) for x in range(4)])
                    for n in range(4))


def decode(data, width, height, fmt):
    bw, bh, n = BLOCKS[fmt]
    img = Image.new("RGBA", (width, height))
    px, pos = img.load(), 0
    for by in range(0, height, bh):
        for bx in range(0, width, bw):
            for k, colour in enumerate(read_block(data[pos:pos + n], fmt)):
                x, y = bx + k % bw, by + k // bw
                if x < width and y < height:
                    px[x, y] = colour
            pos += n
    return img


def encode(img, fmt):
    bw, bh, _ = BLOCKS[fmt]
    width, height = img.size
    px, res = img.load(), bytearray()
    for by in range(0, height, bh):
        for bx in range(0, width, bw):
            res += write_block([px[min(bx + x, width - 1), min(by + y, height - 1)]
                                for y in range(bh) for x in range(bw)], fmt)
    return bytes(res)


def apply(raw):
    """Puts the PNGs from textures/edited/ into the model (bytearray). Returns how many it changes."""
    textures = table(raw)
    changed = 0
    for png in sorted(EDITED.glob("*.png")):
        if png.stem not in textures:
            raise SystemExit(f"{png.name}: there is no texture with that name on the board")
        pos, width, height, fmt, mips = textures[png.stem]
        img = Image.open(png).convert("RGBA")
        if img.size != (width, height):
            raise SystemExit(f"{png.name}: it is {img.size[0]}x{img.size[1]} and it must be {width}x{height}")
        before = decode(raw[pos:pos + size(width, height, fmt)], width, height, fmt)
        if img.tobytes() == before.tobytes():
            print(f"{png.stem}: same as the original, left alone")
            continue
        for level in range(mips):
            w, h = max(1, width >> level), max(1, height >> level)
            data = encode(img if level == 0 else img.resize((w, h), Image.LANCZOS), fmt)
            raw[pos:pos + len(data)] = data
            pos += len(data)
        changed += 1
        print(f"texture changed: {png.stem} ({width}x{height})")
    return changed


def export(raw):
    ORIGINAL.mkdir(parents=True, exist_ok=True)
    EDITED.mkdir(parents=True, exist_ok=True)
    textures = table(raw)
    columns, cell = 9, 150
    sheet = Image.new("RGB", (columns * cell, -(-len(textures) // columns) * (cell + 16)), (40, 40, 48))
    pen = ImageDraw.Draw(sheet)
    for i, (name, (pos, width, height, fmt, _)) in enumerate(sorted(textures.items())):
        img = decode(raw[pos:pos + size(width, height, fmt)], width, height, fmt)
        img.save(ORIGINAL / f"{name}.png")
        thumb = img.copy()
        scale = min((cell - 6) / width, (cell - 6) / height)
        thumb = thumb.resize((max(1, int(width * scale)), max(1, int(height * scale))))
        x, y = i % columns * cell, i // columns * (cell + 16)
        sheet.paste(thumb, (x + 3, y + 3), thumb)
        pen.text((x + 4, y + cell), f"{name} {width}x{height}", fill=(255, 255, 255))
    sheet.save(HERE / "textures" / "index.png")
    print(f"{len(textures)} textures in {ORIGINAL}")


if __name__ == "__main__":
    import build_mod

    export(build_mod.base_map()[0])
