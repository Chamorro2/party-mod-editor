"""The game's board sounds, to choose them by ear in the Events tab.

The sounds of the island (SEQ_SEBD001_xx) and of every board (SEQ_SEBD000_xx) have only numbers as names.
To let you hear them, this reads the game's sound archive (/sound/wp_sound.brsar of your own disc) and
makes a .wav preview of each one: the first notes of the sound's sequence, played with the waves of its
bank (DSP ADPCM). It is a preview: the game also applies envelopes and effects, so the real sound can be
a little different.

    python sounds.py            makes every preview in cache/sounds/ and prints how many
"""
import struct
import sys
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE = HERE / "cache" / "sounds"
GROUPS = ("SEBD001", "SEBD000")  # the island's sounds first, then those of every board
RATE = 32000


def _label_list():
    """[(label, id)] of the board sounds, from the SDK's SoundId.hpp (the ids are the archive's indices)."""
    import build_mod
    out = []
    for line in (build_mod.SDK / "include" / "wp" / "SoundId.hpp").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        for g in GROUPS:
            if line.startswith(f"SEQ_{g}_") and "=" in line:
                name, value = line.rstrip(",").split("=")
                out.append((name.strip(), int(value, 0)))
    return out


def labels():
    """The board sounds the editor offers: [{"id": "SEQ_SEBD001_03", "group": "island"|"board", "n": 3}]."""
    out = []
    for name, _ in _label_list():
        out.append({"id": name, "group": "island" if "SEBD001" in name else "board", "n": int(name.rsplit("_", 1)[1])})
    return out


class Archive:
    """The parts of a BRSAR we need: sounds, banks, files and groups (INFO), and the data they point to."""

    def __init__(self, data):
        self.d = data
        info = struct.unpack(">I", data[0x18:0x1C])[0]
        self.info = info + 8  # references are relative to the INFO block's data
        refs = [self._ref(self.info + 8 * i) for i in range(5)]
        self.sounds = self._table(refs[0])
        self.banks = self._table(refs[1])
        self.files = self._table(refs[3])
        self.groups = self._table(refs[4])

    def u8(self, o): return self.d[o]
    def u16(self, o): return struct.unpack(">H", self.d[o:o + 2])[0]
    def u32(self, o): return struct.unpack(">I", self.d[o:o + 4])[0]
    def s16(self, o): return struct.unpack(">h", self.d[o:o + 2])[0]

    def _ref(self, o):
        return self.info + self.u32(o + 4) if self.u8(o) else None

    def _table(self, o):
        n = self.u32(o)
        return [self._ref(o + 4 + 8 * i) for i in range(n)]

    def file_data(self, file_id):
        """(main data offset, wave data offset or None) of a file, from the first group holding it."""
        f = self.files[file_id]
        positions = self._ref(f + 20)
        for p in (self._table(positions) if positions else []):
            group, index = self.u32(p), self.u32(p + 4)
            g = self.groups[group]
            group_off, wave_off = self.u32(g + 16), self.u32(g + 24)
            items = self._table(self._ref(g + 32))
            it = items[index]
            return group_off + self.u32(it + 4), wave_off + self.u32(it + 12) if self.u32(it + 16) else None
        return None, None

    def sound(self, sid):
        """(seq file offset, label offset, bank file offset, bank wave archive offset) of a SEQ sound."""
        s = self.sounds[sid]
        file_id = self.u32(s + 4)
        if self.u8(s + 22) != 1:  # not a sequence
            return None
        detail = self._ref(s + 24)
        offset, bank = self.u32(detail), self.u32(detail + 4)
        seq, _ = self.file_data(file_id)
        bank_file, rwar = self.file_data(self.u32(self.banks[bank] + 4))
        return seq, offset, bank_file, rwar


def _varlen(d, o):
    v = 0
    while True:
        b = d[o]
        o += 1
        v = (v << 7) | (b & 0x7F)
        if not b & 0x80:
            return v, o


def notes(a, seq, label, limit=8):
    """The first notes of a sequence from its label: [(tick, track, program, key, velocity, length)]."""
    d = a.d
    data = seq + a.u32(seq + 0x10)  # DATA block
    base = data + a.u32(data + 8)
    out, todo, done = [], [(label, 0, 0)], set()
    while todo and len(out) < limit:
        pos, track, tick = todo.pop(0)
        if (pos, track) in done:
            continue
        done.add((pos, track))
        o, prg, calls = base + pos, 0, []
        for _ in range(400):
            c = d[o]
            o += 1
            if c < 0x80:  # note: key, velocity, length
                vel = d[o]
                length, o = _varlen(d, o + 1)
                out.append((tick, track, prg, c, vel, length))
                if len(out) >= limit:
                    break
            elif c == 0x80:
                w, o = _varlen(d, o)
                tick += w
            elif c == 0x81:
                prg, o = _varlen(d, o)
            elif c == 0x88:  # open a track
                t, at = d[o], (d[o + 1] << 16) | (d[o + 2] << 8) | d[o + 3]
                todo.append((at, t, tick))
                o += 4
            elif c == 0x89:  # jump
                o = base + ((d[o] << 16) | (d[o + 1] << 8) | d[o + 2])
            elif c == 0x8A:  # call
                calls.append(o + 3)
                o = base + ((d[o] << 16) | (d[o + 1] << 8) | d[o + 2])
            elif 0xA0 <= c <= 0xA5:  # prefixes (random, variable, if…): skip the command that follows
                o += {0xA0: 4, 0xA1: 1, 0xA2: 0, 0xA3: 1, 0xA4: 2, 0xA5: 2}[c]
            elif 0xB0 <= c <= 0xDF:
                o += 1
            elif 0xE0 <= c <= 0xE3:
                o += 2
            elif c == 0xFD:
                if not calls:
                    break
                o = calls.pop()
            elif c == 0xFE:
                o += 2
            elif c == 0xFF:
                break
            else:
                o += 1  # unknown: keep going
    return sorted(out)


def _instrument(a, bank, prg, key):
    """(wave index, original key) of a program and key in a RBNK."""
    d = a.d
    data = bank + a.u32(bank + 0x10)
    rel = data + 8
    count = a.u32(rel)
    if prg >= count:
        return None
    o = rel + 4 + 8 * prg
    for _ in range(4):
        kind, off = d[o + 1], a.u32(o + 4)
        p = rel + off
        if kind == 1:  # the instrument itself
            return a.u32(p), d[p + 12]
        if kind == 2:  # by key ranges
            n = d[p]
            keys = d[p + 1:p + 1 + n]
            i = next((k for k, top in enumerate(keys) if key <= top), n - 1)
            o = p + ((1 + n + 3) & ~3) + 8 * i
        elif kind == 3:  # by key, from min to max
            lo, hi = d[p], d[p + 1]
            o = p + 4 + 8 * max(0, min(hi, key) - lo)
        else:
            return None
    return None


def _decode_rwav(a, rwav):
    """Mono samples (list of ints) and sample rate of a RWAV."""
    d = a.d
    info = rwav + a.u32(rwav + 0x10) + 8
    fmt, channels, rate = d[info], d[info + 2], a.u16(info + 4)
    end = a.u32(info + 12)
    table = info + a.u32(info + 16)
    data = rwav + a.u32(rwav + 0x18) + 8
    ch = info + a.u32(table)
    start = data + a.u32(ch)
    if fmt == 1:
        return [a.s16(start + 2 * i) for i in range(end)], rate
    if fmt == 0:
        return [struct.unpack("b", d[start + i:start + i + 1])[0] * 256 for i in range(end)], rate
    adpcm = info + a.u32(ch + 4)
    coef = [a.s16(adpcm + 2 * i) for i in range(16)]
    h1 = h2 = 0
    out, o = [], start
    while len(out) < end:
        ps = d[o]
        scale, idx = 1 << (ps & 0xF), (ps >> 4) & 7
        c1, c2 = coef[idx * 2], coef[idx * 2 + 1]
        for i in range(14):
            byte = d[o + 1 + i // 2]
            nib = (byte >> 4) if i % 2 == 0 else (byte & 0xF)
            if nib >= 8:
                nib -= 16
            s = ((nib * scale) << 11) + 1024 + c1 * h1 + c2 * h2 >> 11
            s = max(-32768, min(32767, s))
            h2, h1 = h1, s
            out.append(s)
            if len(out) >= end:
                break
        o += 8
    return out, rate


def _wave(a, rwar, index):
    d = a.d
    tabl = rwar + a.u32(rwar + 0x10)
    data = rwar + a.u32(rwar + 0x18)
    n = a.u32(tabl + 8)
    if index >= n:
        return None
    e = tabl + 12 + 12 * index
    return _decode_rwav(a, data + a.u32(e + 4))


def render(a, sid):
    """The sound as mono 16-bit samples at RATE (the first notes, pitched like the game)."""
    found = a.sound(sid)
    if not found or found[3] is None:
        return []
    seq, label, bank, rwar = found
    mix = []
    for tick, _, prg, key, vel, length in notes(a, seq, label):
        inst = _instrument(a, bank, prg, key)
        if not inst:
            continue
        w = _wave(a, rwar, inst[0])
        if not w:
            continue
        samples, rate = w
        step = rate / RATE * 2 ** ((key - inst[1]) / 12)
        at = int(tick * RATE / 96 * 60 / 120)  # 96 ticks per beat at 120 bpm (the defaults)
        gain = vel / 127
        n = int(len(samples) / step) if step > 0 else 0
        n = min(n, RATE * 4)
        if len(mix) < at + n:
            mix += [0.0] * (at + n - len(mix))
        for i in range(n):
            mix[at + i] += samples[int(i * step)] * gain
    peak = max((abs(v) for v in mix), default=0)
    k = 30000 / peak if peak > 30000 else 1
    return [int(v * k) for v in mix]


_archive = None


def archive():
    global _archive
    if _archive is None:
        import anims
        _archive = Archive(anims._disc_file("sound/wp_sound.brsar").read_bytes())
    return _archive


def preview(label):
    """Path of the .wav preview of a board sound (made the first time)."""
    ids = dict(_label_list())
    if label not in ids:
        raise ValueError(f"unknown sound {label}")
    target = CACHE / f"{label}.wav"
    if not target.exists():
        samples = render(archive(), ids[label])
        CACHE.mkdir(parents=True, exist_ok=True)
        with wave.open(str(target), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(struct.pack(f"<{len(samples)}h", *samples) if samples else b"")
    return target


if __name__ == "__main__":
    ok = 0
    for name, _ in _label_list():
        p = preview(name)
        size = p.stat().st_size
        ok += size > 1000
        print(f"{name}: {size} bytes")
    print(f"{ok} previews with sound")
    sys.exit(0)
