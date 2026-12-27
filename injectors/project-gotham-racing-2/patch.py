"""Puts guide-achievements.json into the PGR2 PC port's PGR2.exe, in place of its built-in achievement set.
   python patch.py <original PGR2.exe> <patched PGR2.exe>
The set is built by one function in the exe. It is found by the text it uses, so later versions may work too; when
anything looks different from what is expected, nothing is written."""
import json, os, re, struct, sys
u16 = lambda b, o: struct.unpack_from('<H', b, o)[0]
u32 = lambda b, o: struct.unpack_from('<I', b, o)[0]
s32 = lambda b, o: struct.unpack_from('<i', b, o)[0]
up = lambda v, a: (v + a - 1) // a * a
def stop(why): sys.exit('Not patched: ' + why)

src, dst = sys.argv[1:3]
d = bytearray(open(src, 'rb').read())
defs = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'guide-achievements.json'), encoding='utf8'))
pe = u32(d, 0x3C); opt = pe + 24
if d[pe:pe+4] != b'PE\0\0' or u16(d, pe+4) != 0x8664 or u16(d, opt) != 0x20B: stop('not a 64-bit Windows program')
nsec = u16(d, pe+6); table = opt + u16(d, pe+20)
secs = [(bytes(d[o:o+8]).rstrip(b'\0'),) + struct.unpack_from('<IIII', d, o+8) for o in range(table, table+nsec*40, 40)]
if any(s[0] == b'.guide' for s in secs): stop('this exe already has the guide achievements')
def off(rva):
    for n, vs, va, rs, ro in secs:
        if va <= rva < va + rs: return ro + rva - va
    stop('address outside the file')
def rva(o):
    for n, vs, va, rs, ro in secs:
        if ro <= o < ro + rs: return va + o - ro
_, tvs, tva, trs, tro = next(s for s in secs if s[0] == b'.text')
text = bytes(d[tro:tro+trs])

# the function: the one whose code loads the text "kws_steel", from the exception table's list of functions
at = [m.start() + 1 for m in re.finditer(rb'\0kws_steel\0', d)]
if len(at) != 1: stop('the achievement set was not found')
use = [m.start() for m in re.finditer(rb'\x48\x8D[\x05\x0D\x15\x1D\x25\x2D\x35\x3D]', text) if m.start()+7 <= len(text)
       and tva + m.start() + 7 + s32(text, m.start()+3) == rva(at[0])]
if len(use) != 1: stop('the achievement set is used in an unexpected way')
pdata, psize = struct.unpack_from('<II', d, opt + 112 + 3*8)
entry = [o for o in range(off(pdata), off(pdata) + psize, 12) if u32(d, o) <= tva + use[0] < u32(d, o+4)]
if len(entry) != 1: stop('the function was not found')
entry = entry[0]; func, end = u32(d, entry), u32(d, entry+4)
# operator new: its first use there, for the first 12 achievements (mov ecx, 12*40; call)
body = bytes(d[off(func):off(func)+end-func])
new = [m.end() for m in re.finditer(rb'\xB9\xE0\x01\x00\x00\xE8....\x49\x89\x04\x24', body, re.S)]
if len(new) != 1: stop('the memory allocation was not found')
new = func + new[0] - 4 + s32(body, new[0]-8)
if not any(u32(d, o) == new for o in range(off(pdata), off(pdata) + psize, 12)): stop('the memory allocation looks different')

# the new section: the table (five numbers for each), the unwind data, then the text
va = up(u32(d, opt+56), u32(d, opt+32)); N = len(defs)
if N * 40 < 4096: stop('too few achievements')
blob = bytearray(N * 20); seen = {}
unwind = len(blob); blob += bytes([1, 7, 4, 0, 7, 0x32, 3, 0x70, 2, 0x60, 1, 0x30])
def put(s):
    b = s.encode('utf8') + b'\0'
    if b not in seen: seen[b] = va + len(blob); blob.extend(b)
    return seen[b]
for i, a in enumerate(defs):
    struct.pack_into('<IIIII', blob, i*20, put(a['id']), put(a['title']), put(a['desc']), a['points'], put(a['condition']))

# the function's new code: a std::vector of the set, allocated as the C++ library does for one this size
code = bytearray()
def rel(op, target): code.extend(op); code.extend(struct.pack('<i', target - (func + len(code) + 4)))
code += bytes.fromhex('53 56 57 4883EC20 4889CB')                       # push rbx, rsi, rdi; sub rsp,32; mov rbx,rcx
code += b'\xB9' + struct.pack('<I', N*40 + 39); rel(b'\xE8', new)        # mov ecx,size; call operator new
code += bytes.fromhex('488D5027 4883E2E0 488942F8 488913')              # align to 32, keep the block before it; begin
rel(b'\x4C\x8D\x05', va); rel(b'\x4C\x8D\x0D', 0)                        # r8 = table, r9 = image base
code += b'\x41\xBA' + struct.pack('<I', N)                              # r10d = count
loop = len(code)
for a, b in ((0, 0), (4, 8), (8, 16), (16, 32)):
    code += bytes([0x41, 0x8B, 0x40, a, 0x4C, 0x01, 0xC8, 0x48, 0x89, 0x42, b])  # text address
code += bytes.fromhex('418B400C 48894218 4983C014 4883C228 41FFCA')     # points; next
code += bytes([0x75, (loop - (len(code) + 2)) & 0xFF])
code += bytes.fromhex('48895308 48895310 4889D8 4883C420 5F 5E 5B C3')  # end, capacity; return
if len(code) > end - func: stop('no room for the new code')
d[off(func):off(func)+len(code)] = code
struct.pack_into('<II', d, entry+4, func + len(code), va + unwind)

fa = u32(d, opt+36); head = table + nsec*40
if head + 40 > u32(d, opt+60) or any(d[head:head+40]): stop('no room for another section')
raw = up(len(d), fa); size = up(len(blob), fa)
d += bytes(raw - len(d)) + blob + bytes(size - len(blob))
struct.pack_into('<8sIIIIIIHHI', d, head, b'.guide', len(blob), va, size, raw, 0, 0, 0, 0, 0x40000040)
struct.pack_into('<H', d, pe+6, nsec+1)
struct.pack_into('<I', d, opt+8, u32(d, opt+8) + size)
struct.pack_into('<I', d, opt+56, up(va + len(blob), u32(d, opt+32)))
struct.pack_into('<I', d, opt+64, 0)                                     # checksum: unused for programs
open(dst, 'wb').write(d)
print('Patched: %d achievements, %d points' % (N, sum(a['points'] for a in defs)))
