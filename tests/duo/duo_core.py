"""Dual's own core, headless, for the showcase reel (build_core.sh makes the library). WSL python3."""
import base64, ctypes, os
ROOT = '/home/claude/shantae-dual'; WORK = '/home/claude/work/duo'; ROMF = '/home/claude/work/shantae.gbc'; ST = '/home/claude/work/st'
BITS = {'B': 0, 'E': 2, 'T': 3, 'U': 4, 'D': 5, 'L': 6, 'R': 7, 'A': 8}     # E Select, T Start (drive.c's letters)
L = None


def lib():
    global L
    if L is None:
        L = ctypes.CDLL(WORK + '/libduocore.so')
        L.gb_load.argtypes = [ctypes.c_char_p]; L.gb_init.argtypes = [ctypes.c_char_p, ctypes.c_char_p]; L.gb_set_option.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
        L.duo_save.argtypes = [ctypes.c_char_p]; L.duo_load.argtypes = [ctypes.c_char_p]; L.gb_sram_load.argtypes = [ctypes.c_char_p]
        for f in ('duo_pic', 'duo_dump', 'gb_snapshot'): getattr(L, f).argtypes = [ctypes.c_char_p]
        L.duo_mark.argtypes = [ctypes.c_char_p, ctypes.c_int]; L.duo_back.argtypes = [ctypes.c_char_p, ctypes.c_int]
    return L


class Core:
    """One game. The app's defaults: GBA MODE, NO SLOWDOWN, ALL SPRITES, COLOURS GBC LCD, WIDE VIEW (256 wide = a 16:9 screen)."""
    _one = None

    def __init__(self, state=None, wide=256, hw='GBA'):
        l = lib()
        if Core._one is None:                              # one game a process: later Cores are the same one, with another state
            l.gb_init(b'.', b'/tmp'); l.gb_set_option(b'gambatte_gb_hwmode', hw.encode()); l.gb_set_option(b'dual_sprite_limit', b'off')
            assert l.gb_load(ROMF.encode()) == 0
            l.gb_set_overclock(1); Core._one = True; Core._wide = 0
        self.view(wide); self.n = 0
        self._pic = ctypes.create_string_buffer(288 * 144 * 3 + 65536); self._dump = ctypes.create_string_buffer(0x18000)
        self._snap = ctypes.create_string_buffer(l.duo_snaplen()); self._mk = ctypes.create_string_buffer(1 << 20)
        if state: self.load(state)

    def view(self, w):
        if w != Core._wide: lib().gb_view(w, 144); Core._wide = w
    def run(self, n=1, keys=''):
        bits = 0
        for k in keys or '':
            if k in BITS: bits |= 1 << BITS[k]
        lib().duo_run(bits, n); self.n += n
    def peek(self, a, n=1):
        if n == 1: return lib().gb_peek(a)
        return [lib().gb_peek(a + i) for i in range(n)]
    def w(self, a): return lib().gb_peek(a) | lib().gb_peek(a + 1) << 8
    def poke(self, a, *v):
        for i, x in enumerate(v): lib().gb_poke(a + i, x & 255)
    def wram(self, bank, a, n=1):
        r = [lib().gb_wram(bank, (a + i) & 0xFFF) for i in range(n)]
        return r[0] if n == 1 else r
    def w3(self, a): return self.wram(3, a) | self.wram(3, a + 1) << 8
    def warp(self, m): return lib().gb_warp(m)
    def save(self, f): assert lib().duo_save(f.encode()) == 0, f
    def load(self, f): assert lib().duo_load(f.encode()) == 0, f
    def mark(self):
        n = lib().duo_mark(self._mk, 1 << 20); return bytes(self._mk.raw[:n])
    def back(self, b): lib().duo_back(b, len(b))
    def pic(self):
        """PIL image, 256x144 in WIDE VIEW or 160x144"""
        from PIL import Image
        w = lib().duo_pic(self._pic)
        return Image.frombytes('RGB', (w, 144), self._pic.raw[:w * 144 * 3])
    def dump(self): lib().duo_dump(self._dump); return self._dump.raw[:0x18000]
    def snap(self): lib().gb_snapshot(self._snap); return self._snap.raw[:lib().duo_snaplen()]
    # ---- what's often asked
    def state(self): return self.peek(0xC39D)
    def cam(self): return self.w(0xC9FB), self.w(0xC9FD)
    def xy(self): return self.w(0xCB43), self.w(0xCB45)
    def room(self): return (self.peek(0xC9FA), self.peek(0xC9F9), self.w(0xC9E9), self.w(0xC9EC))
    def nodes(self):
        """live objects: (slot, state, script bank, script pc, x, y)"""
        out = []
        for i in range(32):
            b = self.wram(3, 0xD000 + i * 0x7E, 0x39)
            if b[0] == 0xFF: continue
            out.append((i, b[0], b[4], b[2] | b[3] << 8, b[0x34] | b[0x35] << 8, b[0x37] | b[0x38] << 8))
        return out
    def place(self, x, y):
        """Shantae somewhere else in this room (between clips, never during one)"""
        self.poke(0xD034, x & 255, x >> 8); self.poke(0xD037, y & 255, y >> 8)
