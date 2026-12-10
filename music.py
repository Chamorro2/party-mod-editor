"""The board's music: another song of the game instead of the island's own (Build tab).

project.json:
    "music": {"board": "STRM_WP_45", "cave": "STRM_WP_12A"}     a missing one keeps the game's song

The songs are the game's own streams (/sound/stream/*.brstm of your disc): the mod only says which one to
play. To choose them by ear, this makes a .wav preview of the first seconds of each one (DSP ADPCM).

In the game, IslandMap::playBgm puts the board's song (STRM_WP_32) or the cave's (STRM_WP_60) and keeps
its id in mCurBgm. Every frame (the Camera_pose hook) the mod looks at it: when it becomes one of those,
the mod plays the chosen song instead.

    python music.py STRM_WP_45      makes that preview and prints where it is
"""
import struct
import sys
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE = HERE / "cache" / "music"
CODE = HERE / "generated_music.cpp"
ORIGINAL = {"board": "STRM_WP_32", "cave": "STRM_WP_60"}
PREVIEW_SECONDS = 25
SKIP = ("_INTO", "_END", "_SPEAKER")  # pieces of a song (its start or end), not songs


def _ids():
    """{label: id} of the game's music streams (STRM_WP_*), from the SDK's SoundId.hpp."""
    import build_mod
    out = {}
    for line in (build_mod.SDK / "include" / "wp" / "SoundId.hpp").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("STRM_WP_") and "=" in line:
            name, value = line.rstrip(",").split("=")
            out[name.strip()] = int(value, 0)
    return out


def songs():
    """The songs the editor offers: [{"id": "STRM_WP_45", "n": "45"}]."""
    return [{"id": k, "n": k[8:].replace("_", " ")} for k in _ids() if not any(s in k for s in SKIP)]


def _stream_path(label):
    """Path on the disc of a song's .brstm (from the sound archive's file table)."""
    import sounds
    a = sounds.archive()
    sid = _ids()[label]
    s = a.sounds[sid]
    f = a.files[a.u32(s + 4)]
    ref = a._ref(f + 12)
    if ref is None:
        raise ValueError(f"the game has no music {label}")
    name = a.d[ref:a.d.index(b"\0", ref)].decode()
    return "sound/" + name


def _decode_brstm(d, seconds):
    """(mono samples of the first channel, sample rate) of the first seconds of a BRSTM (DSP ADPCM)."""
    u8 = lambda o: d[o]
    u16 = lambda o: struct.unpack(">H", d[o:o + 2])[0]
    u32 = lambda o: struct.unpack(">I", d[o:o + 4])[0]
    s16 = lambda o: struct.unpack(">h", d[o:o + 2])[0]
    if d[:4] != b"RSTM":
        raise ValueError("that isn't a music file of the game")
    head = u32(0x10)
    base = head + 8
    info = base + u32(base + 4)
    codec, channels, rate = u8(info), u8(info + 2), u16(info + 4)
    if codec != 2:
        raise ValueError("unknown music format")
    blocks, block_size, block_samples = u32(info + 20), u32(info + 24), u32(info + 28)
    last_padded = u32(info + 40)
    table = base + u32(base + 20)
    ch_info = base + u32(table + 4 + 4)  # first channel
    adpcm = base + u32(ch_info + 4)
    coef = [s16(adpcm + 2 * i) for i in range(16)]
    data = u32(0x20)
    start = data + 8 + u32(data + 8)
    want = int(seconds * rate)
    out, h1, h2 = [], 0, 0
    for b in range(blocks):
        size = last_padded if b == blocks - 1 else block_size
        o = start + b * block_size * channels  # channel 0's piece of this block
        end = o + size
        while o < end and len(out) < want:
            ps = d[o]
            scale, c1, c2 = 1 << (ps & 0xF), coef[(ps >> 4 & 7) * 2], coef[(ps >> 4 & 7) * 2 + 1]
            for i in range(14):
                byte = d[o + 1 + i // 2]
                nib = (byte >> 4) if i % 2 == 0 else (byte & 0xF)
                if nib >= 8:
                    nib -= 16
                s = ((nib * scale) << 11) + 1024 + c1 * h1 + c2 * h2 >> 11
                s = -32768 if s < -32768 else 32767 if s > 32767 else s
                h2, h1 = h1, s
                out.append(s)
            o += 8
        if len(out) >= want or block_samples == 0:
            break
    return out[:want], rate


def preview(label):
    """Path of the .wav preview of a song (made the first time)."""
    if label not in _ids():
        raise ValueError(f"the game has no music {label}")
    target = CACHE / f"{label}.wav"
    if not target.exists():
        import anims
        path = _stream_path(label)
        cached = anims._disc_file(path)
        try:
            samples, rate = _decode_brstm(cached.read_bytes(), PREVIEW_SECONDS)
        finally:
            cached.unlink(missing_ok=True)  # (the whole song isn't needed any more)
        CACHE.mkdir(parents=True, exist_ok=True)
        with wave.open(str(target), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    return target


def check(project):
    ids = _ids()
    for where, label in (project.get("music") or {}).items():
        if where not in ORIGINAL:
            raise ValueError(f"unknown music place {where}")
        if label and label not in ids:
            raise ValueError(f"the game has no music {label}")


def generate(project, log=print):
    """The wpmod.json "code" part (None if the music isn't changed), after writing generated_music.cpp."""
    music = {k: v for k, v in (project.get("music") or {}).items() if v and v != ORIGINAL.get(k)}
    if not music:
        CODE.unlink(missing_ok=True)
        return None
    check(project)
    rows = ",\n".join(f"    {{{ORIGINAL[k]}, {v}}}" for k, v in music.items())
    CODE.write_text(TEMPLATE.replace("@ROWS@", rows).replace("@N@", str(len(music))), encoding="utf-8")
    for k, v in music.items():
        log(f"music: {k} -> {v}")
    return {"mr001": {"sources": [CODE.name], "hooks": {"Camera_pose": "PartyMod_music"}}}


TEMPLATE = r'''// Generated by Party Mod Editor (music.py): the board's music chosen in the Build tab.
#include "types.h"
#include "wp/mod/mod.h"
#include "wp/mod/log.h"
#include "wp/mod/hooks_mr001.h"
#include "wp/mr001/IslandMap.hpp"
#include "wp/SoundManager.hpp"
#include "wp/SoundId.hpp"

// The game's song -> the one to play instead
static const int kMusic[][2] = {
@ROWS@
};
static IslandMap* sMap = 0;  // the board map whose song was looked at (a new one after each minigame)
static int sLast = -1;

// Every frame of the board's camera: when the game has just put one of its songs, play ours instead
WP_EXPORT void PartyMod_music(Camera* cam, CameraPose* pose) {
    IslandMap* map = IslandMap::getInstance();
    if (map == 0) {
        sMap = 0;
        return;
    }
    if (map != sMap) {
        sMap = map;
        sLast = -1;
    }
    int song = map->mCurBgm;
    if (song == sLast) {
        return;
    }
    sLast = song;
    for (int i = 0; i < @N@; i++) {
        if (song == kMusic[i][0]) {
            SoundManager::stopBgm(SoundManager::STREAM_BGM, 0);
            SoundManager::playBgm(SoundManager::STREAM_BGM, kMusic[i][1], 0);
            WP_LOG("music: %d -> %d", song, kMusic[i][1]);
            return;
        }
    }
    WP_LOG("music: the game plays %d", song);
}

WP_CHECK(Camera_pose, PartyMod_music);
'''

if __name__ == "__main__":
    print(preview(sys.argv[1] if len(sys.argv) > 1 else "STRM_WP_32"))
