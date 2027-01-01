"""Read the layout of a WAV file: 16, 24 or 32 bit, or 32-bit float. Standard library only.

The module wave of Python can't read float, and it drops everything besides the sound.
"""
import collections
import struct

PCM, FLOAT, EXTENSIBLE = 1, 3, 0xFFFE
# start and size say where the sound lies in the file, in bytes
Layout = collections.namedtuple("Layout", "kind channels rate bits start size")


def layout(path):
    """Layout of a file. Raises ValueError if the scripts can't work with it."""
    with open(path, "rb") as f:
        head = f.read(12)
        if head[:4] != b"RIFF" or head[8:] != b"WAVE":
            raise ValueError(f"{path} is not a WAV file")
        fmt = None
        while len(head := f.read(8)) == 8:
            name, size = struct.unpack("<4sI", head)
            at = f.tell()
            if name == b"fmt ":
                data = f.read(size)
                kind, channels, rate, _, _, bits = struct.unpack("<HHIIHH", data[:16])
                if kind == EXTENSIBLE and len(data) >= 26:
                    kind = struct.unpack("<H", data[24:26])[0]
                fmt = kind, channels, rate, bits
            elif name == b"data":
                if fmt is None or (fmt[0], fmt[3]) not in ((PCM, 16), (PCM, 24), (PCM, 32), (FLOAT, 32)):
                    raise ValueError(f"{path} must be a WAV with 16, 24 or 32 bit, or 32-bit float")
                f.seek(0, 2)
                size = min(size, f.tell() - at)
                return Layout(*fmt, at, size - size % (fmt[1] * fmt[3] // 8))
            # chunks begin at even places
            f.seek(at + size + size % 2)
    raise ValueError(f"{path} holds no sound")


def header(like, size):
    """Start of a new file with the same format and size bytes of sound."""
    frame = like.channels * like.bits // 8
    fmt = struct.pack("<HHIIHH", like.kind, like.channels, like.rate, like.rate * frame, frame, like.bits)
    if like.kind == FLOAT:
        # other formats than PCM need the number of frames as well
        fmt += struct.pack("<H", 0)
        fmt = struct.pack("<4sI", b"fmt ", len(fmt)) + fmt + struct.pack("<4sII", b"fact", 4, size // frame)
    else:
        fmt = struct.pack("<4sI", b"fmt ", len(fmt)) + fmt
    if size > 0xFFFFFFFF - 100:
        raise ValueError("the result would be larger than 4 GB, which a WAV file can't hold")
    return struct.pack("<4sI4s", b"RIFF", 4 + len(fmt) + 8 + size + size % 2, b"WAVE") + fmt + struct.pack("<4sI", b"data", size)
