"""A QR code as a small SVG. Byte mode, error correction M, versions 1 to 10, which is far more than an address needs."""

_EXP, _LOG = [0] * 512, [0] * 256
_x = 1
for _i in range(255):
    _EXP[_i] = _x; _LOG[_x] = _i; _x = (_x << 1) ^ (0x11d if _x & 128 else 0)
for _i in range(255, 512): _EXP[_i] = _EXP[_i - 255]

# version: (error words per block, [data words in each block])
_BLOCKS = {1: (10, [16]), 2: (16, [28]), 3: (26, [44]), 4: (18, [32] * 2), 5: (24, [43] * 2), 6: (16, [27] * 4), 7: (18, [31] * 4),
           8: (22, [38] * 2 + [39] * 2), 9: (22, [36] * 3 + [37] * 2), 10: (26, [43] * 4 + [44])}
_ALIGN = {1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34], 7: [6, 22, 38], 8: [6, 24, 42], 9: [6, 26, 46], 10: [6, 28, 50]}
_MASKS = (lambda r, c: (r + c) % 2, lambda r, c: r % 2, lambda r, c: c % 3, lambda r, c: (r + c) % 3, lambda r, c: (r // 2 + c // 3) % 2,
          lambda r, c: r * c % 2 + r * c % 3, lambda r, c: (r * c % 2 + r * c % 3) % 2, lambda r, c: ((r + c) % 2 + r * c % 3) % 2)


def _correction(data, count):
    poly = [1]
    for i in range(count):
        poly = [a ^ (_EXP[_LOG[b] + i] if b else 0) for a, b in zip(poly + [0], [0] + poly)]
    rest = list(data) + [0] * count
    for i in range(len(data)):
        lead = rest[i]
        if lead:
            for j, p in enumerate(poly): rest[i + j] ^= _EXP[_LOG[p] + _LOG[lead]] if p else 0
    return rest[len(data):]


def _check(value, poly, bits):
    rest = value << bits
    while rest.bit_length() > bits: rest ^= poly << (rest.bit_length() - bits - 1)
    return value << bits | rest


def _words(data, version):
    correct, blocks = _BLOCKS[version]; room = sum(blocks)
    bits = '0100' + format(len(data), '016b' if version == 10 else '08b') + ''.join(format(b, '08b') for b in data)
    bits += '0' * min(4, room * 8 - len(bits)); bits += '0' * (-len(bits) % 8)
    words = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]
    words += [(0xec, 0x11)[i % 2] for i in range(room - len(words))]
    parts = []; at = 0
    for size in blocks: parts.append(words[at:at + size]); at += size
    checks = [_correction(p, correct) for p in parts]
    return [p[i] for i in range(max(blocks)) for p in parts if i < len(p)] + [c[i] for i in range(correct) for c in checks]


def matrix(text):
    """Rows of True for dark."""
    data = text.encode()
    version = next((v for v, (_, blocks) in _BLOCKS.items() if len(data) + (3 if v == 10 else 2) <= sum(blocks)), None)
    if not version: raise ValueError('Too long for a QR code')
    size = 17 + 4 * version; grid = [[None] * size for _ in range(size)]

    def finder(top, left):
        for r in range(-1, 8):
            for c in range(-1, 8):
                if 0 <= top + r < size and 0 <= left + c < size:
                    grid[top + r][left + c] = 0 <= r <= 6 and 0 <= c <= 6 and (r in (0, 6) or c in (0, 6) or 2 <= r <= 4 and 2 <= c <= 4)
    finder(0, 0); finder(0, size - 7); finder(size - 7, 0)
    for i in range(8, size - 8): grid[6][i] = grid[i][6] = i % 2 == 0
    for row in _ALIGN[version]:
        for col in _ALIGN[version]:
            if grid[row][col] is not None and (row, col) in ((6, 6), (6, size - 7), (size - 7, 6)): continue
            for r in range(-2, 3):
                for c in range(-2, 3): grid[row + r][col + c] = max(abs(r), abs(c)) != 1

    def notes(mask, put):  # the mask, and for larger codes the version, written twice
        code = _check(0 << 3 | mask, 0x537, 10) ^ 0x5412; bit = lambda i: bool(code >> i & 1)
        spots = [(i, 8) for i in range(6)] + [(7, 8), (8, 8), (8, 7)] + [(8, 5 - i) for i in range(6)]
        for i, (r, c) in enumerate(spots): put(r, c, bit(i))
        for i in range(8): put(8, size - 1 - i, bit(i))
        for i in range(7): put(size - 7 + i, 8, bit(8 + i))
        put(size - 8, 8, True)
        if version >= 7:
            code = _check(version, 0x1f25, 12)
            for i in range(18):
                put(size - 11 + i % 3, i // 3, bool(code >> i & 1)); put(i // 3, size - 11 + i % 3, bool(code >> i & 1))
    notes(0, lambda r, c, v: grid[r].__setitem__(c, v))

    bits = ''.join(format(w, '08b') for w in _words(data, version)); at = 0; free = []
    col = size - 1; up = True
    while col > 0:
        if col == 6: col -= 1
        for r in (range(size - 1, -1, -1) if up else range(size)):
            for c in (col, col - 1):
                if grid[r][c] is None: free.append((r, c))
        col -= 2; up = not up
    for r, c in free: grid[r][c] = at < len(bits) and bits[at] == '1'; at += 1

    best = None
    for number, mask in enumerate(_MASKS):
        tried = [row[:] for row in grid]
        for r, c in free: tried[r][c] ^= not mask(r, c)
        notes(number, lambda r, c, v: tried[r].__setitem__(c, v))
        cost = _cost(tried)
        if best is None or cost < best[0]: best = cost, tried
    return best[1]


def _cost(grid):
    size = len(grid); cost = 0
    for lines in (grid, list(zip(*grid))):
        for line in lines:
            text = ''.join('1' if v else '0' for v in line); run = 1
            for a, b in zip(text, text[1:] + '2'):
                if a == b: run += 1
                else: cost += run - 2 if run >= 5 else 0; run = 1
            cost += 40 * sum(text.startswith(p, i) for i in range(size) for p in ('10111010000', '00001011101'))
    cost += 3 * sum(grid[r][c] == grid[r][c + 1] == grid[r + 1][c] == grid[r + 1][c + 1] for r in range(size - 1) for c in range(size - 1))
    return cost + 10 * int(abs(sum(map(sum, grid)) * 20 / size ** 2 - 10))


def svg(text, label='QR code'):
    """Always dark on white with a wide edge, whatever the colours around it: phones need that."""
    rows = matrix(text); side = len(rows) + 8; path = ''
    for r, row in enumerate(rows):
        c = 0
        while c < len(row):
            if row[c]:
                end = c
                while end < len(row) and row[end]: end += 1
                path += f'M{c + 4} {r + 4}h{end - c}v1h{c - end}z'; c = end
            else: c += 1
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {side} {side}" role="img" aria-label="{label}" shape-rendering="crispEdges">'
            f'<rect width="{side}" height="{side}" fill="#fff"/><path d="{path}" fill="#000"/></svg>')
