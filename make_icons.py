"""웹앱 아이콘(초록 원 + 흰 번개) PNG 를 표준 라이브러리만으로 그린다.

android/app/src/main/res/drawable/ic_launcher.xml 과 같은 모양 (108 x 108 좌표).
"""
import struct
import zlib
from pathlib import Path

OUT = Path(__file__).parent / "web" / "icons"
GREEN, WHITE = (0x16, 0xA3, 0x4A), (0xFF, 0xFF, 0xFF)
BOLT = [(60, 18), (32, 60), (50, 60), (44, 90), (76, 44), (57, 44)]
SS = 3  # 픽셀당 3x3 샘플로 가장자리를 부드럽게


def inside(poly, x, y):
    hit = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            hit = not hit
    return hit


def color_at(u, v, maskable):
    """u, v: 0~108 좌표. maskable 아이콘은 배경을 꽉 채운다."""
    in_circle = (u - 54) ** 2 + (v - 54) ** 2 <= 50 ** 2
    if inside(BOLT, u, v):
        return WHITE + (255,)
    if maskable or in_circle:
        return GREEN + (255,)
    return (0, 0, 0, 0)


def draw(size, maskable=False):
    rows = []
    for py in range(size):
        row = bytearray([0])  # PNG 필터: 없음
        for px in range(size):
            acc = [0, 0, 0, 0]
            for sy in range(SS):
                for sx in range(SS):
                    u = (px + (sx + 0.5) / SS) * 108 / size
                    v = (py + (sy + 0.5) / SS) * 108 / size
                    c = color_at(u, v, maskable)
                    for i in range(3):
                        acc[i] += c[i] * c[3]
                    acc[3] += c[3]
            a = acc[3] / (SS * SS)
            rgb = [round(acc[i] / acc[3]) if acc[3] else 0 for i in range(3)]
            row += bytes(rgb + [round(a)])
        rows.append(bytes(row))
    return png(size, b"".join(rows))


def png(size, raw):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    header = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)  # 8bit RGBA
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, size, maskable in [("icon-192.png", 192, False), ("icon-512.png", 512, False),
                                 ("maskable-512.png", 512, True), ("apple-touch-icon.png", 180, True)]:
        (OUT / name).write_bytes(draw(size, maskable))
        print(name)
