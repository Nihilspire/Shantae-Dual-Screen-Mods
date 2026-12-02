"""Auto dance as the app plays it since 0.54: DanceBeat.java, line for line, for the filming rig (a Python copy, checked against the Java
class by duo_auto.py). Select in play starts the game's beat; while it runs, a dance from the page drops its own Select and waits for
the beat's next start (frame 20 + 64n after the player's press)."""


class Beat:
    def __init__(self): self.on = False; self.at = 0; self.where = None
    def select(self, n, where, cel):
        if not self.on or cel not in (0x42, 0x43): self.on, self.at, self.where = True, n, where
    def check(self, held, where):
        if held & ~4 or where != self.where: self.on = False
    def join(self, steps, n, cel):
        if self.on and cel in (0x42, 0x43) and len(steps) > 2 and steps[0][0] == 4 and steps[1][0] == 0:
            wait = (20 - (n - self.at) % 64 + 64) % 64
            if wait < 6: wait += 64
            steps = [[0, wait]] + [list(s) for s in steps[2:]]
        self.on = False
        return steps


def where(c): return (c.peek(0xCBFD), c.w(0xCB43), c.w(0xCB45))
