#!/usr/bin/env python3
"""Assembler pentru procesorul pe 16 biți (proiect FIC, ASIP).

    python assembler.py program.asm -o program.mem [--listing [program.lst]]

Generează program.mem (memoria de instrucțiuni) și, dacă sursa are .data,
data.mem (memoria de date), ambele pentru $readmemh: un cuvânt de 16 biți
în hex pe fiecare linie.
"""
import argparse
import os
import re
import sys
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# Formatul instrucțiunii și limitele (singurul loc unde apar aceste numere)
# ---------------------------------------------------------------------------
OPCODE_SHIFT = 10            # opcode[15:10]
REG_SHIFT = 9                # r[9] (tip A)
IMM_BITS = 9                 # imm[8:0] (tip A)
ADDR_BITS = 10               # adresă[9:0] (tip B)

IMM_MIN, IMM_MAX = -(1 << (IMM_BITS - 1)), (1 << (IMM_BITS - 1)) - 1   # -256..255
DATA_ADDR_MAX = (1 << IMM_BITS) - 1                                    # 0..511
CODE_ADDR_MAX = (1 << ADDR_BITS) - 1                                   # 0..1023
SHIFT_MAX = 15               # n la LSL/LSR/RSL/RSR (de confirmat cu hardware-ul)
WORD_MIN, WORD_MAX = -(1 << 15), (1 << 16) - 1                         # .word

REGS = {"X": 0, "Y": 1}      # valoarea bitului r
ACC = "A"

# ---------------------------------------------------------------------------
# Tabelul de opcode-uri. Singura sursă de adevăr: se modifică doar aici.
#   fmt  : "A" = opcode|r|imm9   "B" = opcode|adr10
#   args : forma operanzilor
#     none   fără operanzi        r      un registru (X/Y)
#     r_adr  registru, adresă     r_imm  registru, imediat
#     a_r    A, registru          r_a    registru, A
#     adr    adresă de salt       shift  număr de poziții
#     alu    registru SAU #imediat; imm_op = opcode-ul variantei cu imediat
# ---------------------------------------------------------------------------
ISA = {
    "NOP":   dict(op=0b000000, fmt="A", args="none"),
    "HALT":  dict(op=0b000001, fmt="A", args="none"),
    "LOAD":  dict(op=0b000010, fmt="A", args="r_adr"),
    "STORE": dict(op=0b000011, fmt="A", args="r_adr"),
    "LDI":   dict(op=0b000100, fmt="A", args="r_imm"),
    "MOV A,r": dict(op=0b000101, fmt="A", args="a_r"),
    "MOV r,A": dict(op=0b000110, fmt="A", args="r_a"),
    "PUSH":  dict(op=0b000111, fmt="A", args="r"),
    "POP":   dict(op=0b001000, fmt="A", args="r"),

    "BRZ":   dict(op=0b010000, fmt="B", args="adr"),
    "BRN":   dict(op=0b010001, fmt="B", args="adr"),
    "BRC":   dict(op=0b010010, fmt="B", args="adr"),
    "BRO":   dict(op=0b010011, fmt="B", args="adr"),
    "BRA":   dict(op=0b010100, fmt="B", args="adr"),
    "JMP":   dict(op=0b010101, fmt="B", args="adr"),
    "RET":   dict(op=0b010110, fmt="B", args="none"),

    "ADD":   dict(op=0b100000, imm_op=0b110000, fmt="A", args="alu"),
    "SUB":   dict(op=0b100001, imm_op=0b110001, fmt="A", args="alu"),
    "MUL":   dict(op=0b100010, imm_op=0b110010, fmt="A", args="alu"),
    "DIV":   dict(op=0b100011, imm_op=0b110011, fmt="A", args="alu"),
    "MOD":   dict(op=0b100100, imm_op=0b110100, fmt="A", args="alu"),
    "AND":   dict(op=0b100101, imm_op=0b110101, fmt="A", args="alu"),
    "OR":    dict(op=0b100110, imm_op=0b110110, fmt="A", args="alu"),
    "XOR":   dict(op=0b100111, imm_op=0b110111, fmt="A", args="alu"),
    "CMP":   dict(op=0b101000, imm_op=0b111000, fmt="A", args="alu"),
    "TST":   dict(op=0b101001, imm_op=0b111001, fmt="A", args="alu"),
    "NOT":   dict(op=0b101010, fmt="A", args="none"),
    "INC":   dict(op=0b101011, fmt="A", args="none"),
    "DEC":   dict(op=0b101100, fmt="A", args="none"),
    "LSL":   dict(op=0b111010, fmt="A", args="shift"),
    "LSR":   dict(op=0b111011, fmt="A", args="shift"),
    "RSL":   dict(op=0b111100, fmt="A", args="shift"),
    "RSR":   dict(op=0b111101, fmt="A", args="shift"),
}

# Din tabel derivăm: mnemonic -> intrări (MOV are două) și ADDI -> ADD etc.
FORMS = {}
for _key in ISA:
    FORMS.setdefault(_key.split()[0], []).append(_key)
IMM_ALIASES = {name + "I": name for name, e in ISA.items() if "imm_op" in e}
MNEMONICS = set(FORMS) | set(IMM_ALIASES)

LABEL_RE = re.compile(r"^([A-Za-z_]\w*)\s*:\s*(.*)$")
IDENT_RE = re.compile(r"^[A-Za-z_]\w*$")


class AsmError(Exception):
    def __init__(self, line, msg):
        super().__init__(f"linia {line}: {msg}")
        self.line, self.msg = line, msg


class AsmErrors(Exception):
    """Toate erorile găsite într-o sursă (nu doar prima)."""
    def __init__(self, errors):
        super().__init__("\n".join(str(e) for e in errors))
        self.errors = errors


@dataclass
class Instr:
    addr: int
    word: int
    line: int
    text: str
    fmt: str


@dataclass
class Result:
    code: list = field(default_factory=list)      # [Instr]
    data: list = field(default_factory=list)      # [int] cuvinte de 16 biți
    symbols: dict = field(default_factory=dict)   # nume -> (secțiune, adresă, linie)

    @property
    def program_words(self):
        return [i.word for i in self.code]


# ---------------------------------------------------------------------------
# Parsare
# ---------------------------------------------------------------------------
def parse_number(tok):
    """'12', '-3', '0x1F', '0b101' -> int, sau None dacă nu e număr."""
    t = tok.strip()
    sign = 1
    if t[:1] in "+-":
        sign = -1 if t[0] == "-" else 1
        t = t[1:]
    try:
        if t[:2].lower() == "0x":
            v = int(t[2:], 16)
        elif t[:2].lower() == "0b":
            v = int(t[2:], 2)
        elif t.isdigit():
            v = int(t, 10)
        else:
            return None
    except ValueError:
        return None
    if "_" in t:
        return None
    return sign * v


def split_operands(rest):
    rest = rest.strip()
    return [o.strip() for o in rest.split(",")] if rest else []


# ---------------------------------------------------------------------------
# Verificări de operanzi
# ---------------------------------------------------------------------------
def want_count(ln, mn, ops, n):
    if len(ops) != n:
        raise AsmError(ln, f"{mn} cere {n} operand(ți), primit {len(ops)}")


def parse_reg(ln, tok):
    u = tok.upper()
    if u in REGS:
        return REGS[u]
    if u == ACC:
        raise AsmError(ln, "registrul A nu e permis aici (doar X sau Y)")
    raise AsmError(ln, f"registru greșit '{tok}' (se acceptă X sau Y)")


def parse_imm(ln, tok, lo, hi, what):
    v = parse_number(tok)
    if v is None:
        raise AsmError(ln, f"{what} invalid '{tok}' (se aștepta un număr)")
    if not lo <= v <= hi:
        raise AsmError(ln, f"{what} {v} în afara intervalului {lo}…{hi}")
    return v


def resolve_addr(ln, tok, kind, hi, symbols, what):
    """Adresă dată ca număr sau ca etichetă. kind = secțiunea ('text' | 'data')."""
    v = parse_number(tok)
    if v is not None:
        if not 0 <= v <= hi:
            raise AsmError(ln, f"{what} {v} în afara intervalului 0…{hi}")
        return v
    if not IDENT_RE.match(tok):
        raise AsmError(ln, f"{what} invalid '{tok}'")
    if tok not in symbols:
        raise AsmError(ln, f"etichetă nedefinită '{tok}'")
    sec, addr, _ = symbols[tok]
    if sec != kind:
        raise AsmError(ln, f"eticheta '{tok}' e din secțiunea .{sec}, dar aici "
                           f"se cere o etichetă din .{kind}")
    if addr > hi:
        raise AsmError(ln, f"{what} {addr} (eticheta '{tok}') în afara "
                           f"intervalului 0…{hi}")
    return addr


def word_a(op, r, imm):
    return (op << OPCODE_SHIFT) | (r << REG_SHIFT) | (imm & ((1 << IMM_BITS) - 1))


def word_b(op, addr):
    return (op << OPCODE_SHIFT) | addr


# ---------------------------------------------------------------------------
# Codificare
# ---------------------------------------------------------------------------
def encode(ln, mn, ops, symbols):
    """(mnemonic MAJUSCULE, operanzi) -> (cuvânt de 16 biți, format)."""
    imm_form = mn in IMM_ALIASES          # ADDI, SUBI, ...
    if imm_form:
        mn = IMM_ALIASES[mn]

    if mn == "MOV":
        want_count(ln, mn, ops, 2)
        if ops[0].upper() == ACC and ops[1].upper() != ACC:
            entry = ISA["MOV A,r"]
        elif ops[1].upper() == ACC and ops[0].upper() != ACC:
            entry = ISA["MOV r,A"]
        else:
            raise AsmError(ln, "MOV cere 'A, X|Y' sau 'X|Y, A'")
    else:
        entry = ISA[FORMS[mn][0]]

    op, fmt, args = entry["op"], entry["fmt"], entry["args"]

    if args == "none":
        want_count(ln, mn, ops, 0)
        word = word_a(op, 0, 0) if fmt == "A" else word_b(op, 0)
    elif args == "r":
        want_count(ln, mn, ops, 1)
        word = word_a(op, parse_reg(ln, ops[0]), 0)
    elif args == "a_r":
        word = word_a(op, parse_reg(ln, ops[1]), 0)
    elif args == "r_a":
        word = word_a(op, parse_reg(ln, ops[0]), 0)
    elif args == "r_imm":
        want_count(ln, mn, ops, 2)
        r = parse_reg(ln, ops[0])
        imm = parse_imm(ln, ops[1].lstrip("#"), IMM_MIN, IMM_MAX, "imediat")
        word = word_a(op, r, imm)
    elif args == "r_adr":
        want_count(ln, mn, ops, 2)
        r = parse_reg(ln, ops[0])
        word = word_a(op, r, resolve_addr(ln, ops[1], "data", DATA_ADDR_MAX,
                                          symbols, "adresă"))
    elif args == "adr":
        want_count(ln, mn, ops, 1)
        word = word_b(op, resolve_addr(ln, ops[0], "text", CODE_ADDR_MAX,
                                       symbols, "adresă de salt"))
    elif args == "shift":
        want_count(ln, mn, ops, 1)
        n = parse_imm(ln, ops[0].lstrip("#"), 0, SHIFT_MAX, "număr de poziții")
        word = word_a(op, 0, n)
    elif args == "alu":
        want_count(ln, mn, ops, 1)
        tok = ops[0]
        if imm_form:                       # ADDI 5 / ADDI #5
            imm = parse_imm(ln, tok.lstrip("#"), IMM_MIN, IMM_MAX, "imediat")
            word = word_a(entry["imm_op"], 0, imm)
        elif tok.startswith("#"):          # ADD #5 -> ADDI
            imm = parse_imm(ln, tok[1:], IMM_MIN, IMM_MAX, "imediat")
            word = word_a(entry["imm_op"], 0, imm)
        elif parse_number(tok) is not None:
            raise AsmError(ln, f"{mn} {tok}: pentru imediat folosește "
                               f"'{mn} #{tok}' sau '{mn}I {tok}'")
        else:
            word = word_a(op, parse_reg(ln, tok), 0)
    else:  # tabel inconsistent
        raise AssertionError(f"args necunoscut în ISA: {args}")
    return word, fmt


# ---------------------------------------------------------------------------
# Cele două treceri
# ---------------------------------------------------------------------------
def assemble(source):
    lines = source.splitlines()
    errors = []
    res = Result()
    items = []                  # (nr. linie, text, mnemonic, operanzi) din .text
    section = "text"

    # --- trecerea 1: etichete, date, instrucțiuni de codificat ---
    for ln, raw in enumerate(lines, 1):
        try:
            text = raw.split(";", 1)[0].strip()
            if not text:
                continue
            m = LABEL_RE.match(text)
            label, text = (m.group(1), m.group(2).strip()) if m else (None, text)
            if label is None and ":" in text.split()[0]:
                raise AsmError(ln, f"etichetă invalidă '{text.split(':')[0]}:'")

            if label is not None:
                if label.upper() in REGS or label.upper() == ACC:
                    raise AsmError(ln, f"'{label}' e nume de registru, nu poate fi etichetă")
                if label in res.symbols:
                    raise AsmError(ln, f"etichetă duplicată '{label}' "
                                       f"(prima dată la linia {res.symbols[label][2]})")
                addr = len(items) if section == "text" else len(res.data)
                res.symbols[label] = (section, addr, ln)

            if not text:
                continue
            parts = text.split(None, 1)
            head, rest = parts[0], (parts[1] if len(parts) > 1 else "")

            if head.startswith("."):
                d = head.lower()
                if d in (".text", ".data"):
                    if rest.strip():
                        raise AsmError(ln, f"{d} nu primește operanzi")
                    section = d[1:]
                elif d == ".word":
                    if section != "data":
                        raise AsmError(ln, ".word e permis doar în secțiunea .data")
                    vals = split_operands(rest)
                    if not vals:
                        raise AsmError(ln, ".word cere cel puțin o valoare")
                    for v in vals:
                        res.data.append(parse_imm(ln, v, WORD_MIN, WORD_MAX, "valoare") & 0xFFFF)
                    if len(res.data) > DATA_ADDR_MAX + 1:
                        raise AsmError(ln, f"prea multe date (maxim {DATA_ADDR_MAX + 1} cuvinte)")
                else:
                    raise AsmError(ln, f"directivă necunoscută '{head}'")
                continue

            mn = head.upper()
            if mn not in MNEMONICS:
                raise AsmError(ln, f"instrucțiune necunoscută '{head}'")
            if section != "text":
                raise AsmError(ln, "instrucțiunile se scriu în secțiunea .text")
            if len(items) > CODE_ADDR_MAX:
                raise AsmError(ln, f"program prea lung (maxim {CODE_ADDR_MAX + 1} instrucțiuni)")
            items.append((ln, text, mn, split_operands(rest)))
        except AsmError as e:
            errors.append(e)

    # --- trecerea 2: codificare cu toate etichetele cunoscute ---
    for addr, (ln, text, mn, ops) in enumerate(items):
        try:
            word, fmt = encode(ln, mn, ops, res.symbols)
            res.code.append(Instr(addr, word, ln, text, fmt))
        except AsmError as e:
            errors.append(e)

    if errors:
        raise AsmErrors(sorted(errors, key=lambda e: e.line))
    return res


# ---------------------------------------------------------------------------
# Ieșiri
# ---------------------------------------------------------------------------
def format_mem(words, pad=0, fill=0):
    words = list(words) + [fill] * max(0, pad - len(words))
    return "".join(f"{w:04X}\n" for w in words)


def split_bits(instr):
    b = f"{instr.word:016b}"
    if instr.fmt == "A":
        return f"{b[:6]} {b[6]} {b[7:]}"
    return f"{b[:6]} {b[6:]}"


def format_listing(res):
    out = ["adr   hex   opcode r imm9 / opcode adr10   sursă"]
    for i in res.code:
        out.append(f"{i.addr:04d}  {i.word:04X}  {split_bits(i):<22}  {i.text}")
    if res.data:
        out.append("")
        out.append("date (data.mem):")
        for a, w in enumerate(res.data):
            out.append(f"{a:04d}  {w:04X}  {w:016b}")
    if res.symbols:
        out.append("")
        out.append("etichete:")
        for name, (sec, addr, _) in res.symbols.items():
            out.append(f"  {name:<16} {sec:<4} {addr}")
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Assembler pentru procesorul de 16 biți")
    ap.add_argument("source", help="fișier .asm")
    ap.add_argument("-o", "--output", help="program.mem (implicit: <sursă>.mem)")
    ap.add_argument("--data-out", help="data.mem (implicit: data.mem lângă output)")
    ap.add_argument("--listing", nargs="?", const="", metavar="FIȘIER",
                    help="scrie listing (implicit: <output>.lst)")
    ap.add_argument("--pad", type=int, default=0, metavar="N",
                    help="completează program.mem cu NOP până la N cuvinte")
    args = ap.parse_args(argv)

    with open(args.source, encoding="utf-8") as f:
        source = f.read()
    try:
        res = assemble(source)
    except AsmErrors as e:
        for err in e.errors:
            print(f"{args.source}:{err.line}: eroare: {err.msg}", file=sys.stderr)
        return 1

    out = args.output or os.path.splitext(args.source)[0] + ".mem"
    nop = ISA["NOP"]["op"] << OPCODE_SHIFT
    with open(out, "w") as f:
        f.write(format_mem(res.program_words, args.pad, nop))
    msg = f"{out}: {len(res.code)} instrucțiuni"

    if res.data:
        dout = args.data_out or os.path.join(os.path.dirname(out), "data.mem")
        with open(dout, "w") as f:
            f.write(format_mem(res.data))
        msg += f", {dout}: {len(res.data)} cuvinte de date"

    if args.listing is not None:
        lst = args.listing or os.path.splitext(out)[0] + ".lst"
        with open(lst, "w", encoding="utf-8") as f:
            f.write(format_listing(res))
        msg += f", listing: {lst}"
    print(msg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
