#!/usr/bin/env python3
"""Simulator de referință pentru procesorul de uz general pe 16 biți.

    python simulator.py program.asm [--trace] [--mem 0:16]


Convenții:
  - A, X, Y, PC, SP pe 16 biți; memoria de date are 512 cuvinte (adresă 9 biți)
  - flagurile Z N C V se modifică doar la instrucțiunile aritmetice și logice
  - C la adunare = transport, C la scădere = împrumut (A < operand, fără semn)
  - V = depășire cu semn la adunare/scădere; la celelalte operații C = V = 0
  - DIV/MOD cu semn: câtul se trunchiază spre zero, restul are semnul
    deîmpărțitului; împărțirea la 0 dă câtul A și restul 0
  - ciclii se numără până la HALT (HALT nu se numără)
  - stiva crește în jos de la adresa 511; JMP pune PC+1 pe stivă, RET îl scoate
"""
import argparse
import sys

import assembler as asm

MASK = 0xFFFF
DATA_WORDS = 1 << asm.IMM_BITS          # 512


def sext9(v):
    v &= 0x1FF
    return v - 0x200 if v & 0x100 else v


def signed(v):
    v &= MASK
    return v - 0x10000 if v & 0x8000 else v


class SimError(Exception):
    pass


class CPU:
    def __init__(self, program, data=()):
        self.rom = list(program)
        self.mem = [0] * DATA_WORDS
        for i, w in enumerate(data):
            self.mem[i] = w & MASK
        self.A = self.X = self.Y = 0
        self.PC = 0
        self.SP = 0
        self.Z = self.N = self.C = self.V = 0
        self.cycles = 0
        self.halted = False

    def reg(self, r):
        return self.Y if r else self.X

    def set_reg(self, r, v):
        if r:
            self.Y = v & MASK
        else:
            self.X = v & MASK

    @property
    def flags(self):
        """Registrul de flaguri: bit0 Z, bit1 N, bit2 C, bit3 V."""
        return self.Z | self.N << 1 | self.C << 2 | self.V << 3

    #ALU
    def alu(self, op, a, b):
        """Întoarce (rezultat, C, V) pentru operația ALU dată prin numele ei."""
        c = v = 0
        if op == "ADD":
            full = a + b
            r = full & MASK
            c = int(full > MASK)
            v = int(bool((a ^ r) & (b ^ r) & 0x8000))
        elif op == "SUB":
            r = (a - b) & MASK
            c = int(a < b)
            v = int(bool((a ^ b) & (a ^ r) & 0x8000))
        elif op == "MUL":
            r = (a * b) & MASK
        elif op in ("DIV", "MOD"):
            sa, sb = signed(a), signed(b)
            if sb == 0:
                q, m = sa, 0
            else:
                q = abs(sa) // abs(sb)
                if (sa < 0) != (sb < 0):
                    q = -q
                m = sa - q * sb
            r = (q if op == "DIV" else m) & MASK
        elif op == "AND":
            r = a & b
        elif op == "OR":
            r = a | b
        elif op == "XOR":
            r = a ^ b
        elif op == "NOT":
            r = ~a & MASK
        elif op == "LSL":
            r = (a << (b & 15)) & MASK
        elif op == "LSR":
            r = a >> (b & 15)
        elif op == "RSL":
            n = b & 15
            r = ((a << n) | (a >> (16 - n))) & MASK
        elif op == "RSR":
            n = b & 15
            r = ((a >> n) | (a << (16 - n))) & MASK
        else:
            raise SimError(f"operație ALU necunoscută {op}")
        return r, c, v

    def push(self, v):
        self.SP = (self.SP - 1) & MASK
        self.mem[self.SP & (DATA_WORDS - 1)] = v & MASK

    def pop(self):
        v = self.mem[self.SP & (DATA_WORDS - 1)]
        self.SP = (self.SP + 1) & MASK
        return v

    def set_flags(self, r, c, v):
        self.Z = int(r == 0)
        self.N = (r >> 15) & 1
        self.C, self.V = c, v

    def step(self):
        if self.halted:
            return
        if not 0 <= self.PC < len(self.rom):
            raise SimError(f"PC = {self.PC} iese din program (lipsește HALT?)")
        word = self.rom[self.PC]
        op = word >> asm.OPCODE_SHIFT
        r = (word >> asm.REG_SHIFT) & 1
        imm = sext9(word)
        adr9 = word & 0x1FF
        name = OPCODES.get(op)
        if name is None:
            raise SimError(f"opcode necunoscut {op:06b} la adresa {self.PC}")

        next_pc = (self.PC + 1) & MASK

        if name == "HALT":
            self.halted = True
            return
        self.cycles += 1

        if name == "NOP":
            pass
        elif name == "LOAD":
            self.set_reg(r, self.mem[adr9])
        elif name == "STORE":
            self.mem[adr9] = self.reg(r)
        elif name == "LDI":
            self.set_reg(r, imm)
        elif name == "MOV A,r":
            self.A = self.reg(r)
        elif name == "MOV r,A":
            self.set_reg(r, self.A)
        elif name == "PUSH":
            self.push(self.reg(r))
        elif name == "POP":
            self.set_reg(r, self.pop())
        elif name in BRANCH_FLAG:
            flag = BRANCH_FLAG[name]
            if flag is None or getattr(self, flag):
                next_pc = word & 0x3FF
        elif name == "JMP":
            self.push(next_pc)
            next_pc = word & 0x3FF
        elif name == "RET":
            next_pc = self.pop()
        else:
            self.exec_alu(name, word, r, imm)
        self.PC = next_pc

    def exec_alu(self, name, word, r, imm):
        imm_form = (word >> asm.OPCODE_SHIFT) & 0b010000 and name not in (
            "NOT", "INC", "DEC")
        if name in ("INC", "DEC"):
            b, op = 1, ("ADD" if name == "INC" else "SUB")
        elif name == "NOT":
            b, op = 0, "NOT"
        else:
            b = (imm & MASK) if imm_form else self.reg(r)
            op = {"CMP": "SUB", "TST": "AND"}.get(name, name)
        res, c, v = self.alu(op, self.A, b)
        self.set_flags(res, c, v)
        if name not in ("CMP", "TST"):
            self.A = res

    def run(self, max_cycles=100_000):
        while not self.halted:
            if self.cycles >= max_cycles:
                raise SimError(f"programul nu s-a oprit după {max_cycles} cicli")
            self.step()
        return self

    def state(self):
        return (f"A={self.A:04X} X={self.X:04X} Y={self.Y:04X} "
                f"PC={self.PC:04X} SP={self.SP:04X} "
                f"Z={self.Z} N={self.N} C={self.C} V={self.V} cicli={self.cycles}")


# opcode
OPCODES = {}
for _name, _e in asm.ISA.items():
    OPCODES[_e["op"]] = _name
    if "imm_op" in _e:
        OPCODES[_e["imm_op"]] = _name

# salt -> flagul testat (None = mereu)
BRANCH_FLAG = {"BRZ": "Z", "BRN": "N", "BRC": "C", "BRO": "V", "BRA": None}


def run_source(source, max_cycles=100_000):
    res = asm.assemble(source)
    return CPU(res.program_words, res.data).run(max_cycles)


def run_file(path, max_cycles=100_000):
    with open(path, encoding="utf-8") as f:
        return run_source(f.read(), max_cycles)


def parse_range(text):
    lo, _, hi = text.partition(":")
    lo = int(lo, 0)
    hi = int(hi, 0) if hi else lo + 1
    return lo, hi


def main(argv=None):
    ap = argparse.ArgumentParser(description="Simulator pentru procesorul de 16 biți")
    ap.add_argument("source", help="fișier .asm")
    ap.add_argument("--trace", action="store_true", help="afișează starea după fiecare ciclu")
    ap.add_argument("--mem", action="append", default=[], metavar="DE:PANA",
                    help="afișează memoria de date între adrese (ex. 0:16)")
    ap.add_argument("--max-cycles", type=int, default=100_000)
    args = ap.parse_args(argv)

    with open(args.source, encoding="utf-8") as f:
        try:
            res = asm.assemble(f.read())
        except asm.AsmErrors as e:
            for err in e.errors:
                print(f"{args.source}:{err.line}: eroare: {err.msg}", file=sys.stderr)
            return 1

    cpu = CPU(res.program_words, res.data)
    lines = {i.addr: i.text for i in res.code}
    try:
        while not cpu.halted:
            if cpu.cycles >= args.max_cycles:
                raise SimError(f"programul nu s-a oprit după {args.max_cycles} cicli")
            pc = cpu.PC
            cpu.step()
            if args.trace:
                print(f"{pc:04d}  {lines.get(pc, ''):<24} {cpu.state()}")
    except SimError as e:
        print(f"eroare: {e}", file=sys.stderr)
        return 1

    print(cpu.state())
    for text in args.mem:
        lo, hi = parse_range(text)
        for a in range(lo, hi):
            print(f"  Mem[{a}] = {cpu.mem[a]:04X} ({signed(cpu.mem[a])})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
