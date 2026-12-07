"""Teste pentru assembler.py. Rulare: python -m unittest -v   (sau pytest)."""
import glob
import os
import tempfile
import unittest

import assembler as asm
from assembler import AsmErrors, assemble

HERE = os.path.dirname(os.path.abspath(__file__))


def w(src):
    """Asamblează o singură instrucțiune și întoarce cuvântul."""
    return assemble(src).program_words[0]


def first_error(src):
    with_ctx = None
    try:
        assemble(src)
    except AsmErrors as e:
        with_ctx = e.errors[0]
    assert with_ctx is not None, "nu s-a produs nicio eroare"
    return with_ctx


class TestEncoding(unittest.TestCase):
    """Valori calculate de mână din formatul opcode|r|imm9 și opcode|adr10."""

    def test_enunt(self):
        self.assertEqual(w("ADD Y"), 0x8200)      # 100000 1 000000000
        self.assertEqual(w("ADDI 5"), 0xC005)     # 110000 0 000000101
        self.assertEqual(w("LDI X, -1"), 0x11FF)  # 000100 0 111111111
        self.assertEqual(w("JMP 50"), 0x5432)     # 010101 0000110010
        self.assertEqual(w("RET"), 0x5800)        # 010110 0000000000

    def test_fara_operanzi(self):
        self.assertEqual(w("NOP"), 0x0000)
        self.assertEqual(w("HALT"), 0x0400)       # 000001 -> 0000 0100 ...
        self.assertEqual(w("NOT"), 0xA800)        # 101010
        self.assertEqual(w("INC"), 0xAC00)        # 101011
        self.assertEqual(w("DEC"), 0xB000)        # 101100

    def test_alu_registru(self):
        self.assertEqual(w("ADD X"), 0x8000)
        self.assertEqual(w("SUB Y"), 0x8600)      # 100001 1
        self.assertEqual(w("CMP X"), 0xA000)      # 101000
        self.assertEqual(w("TST Y"), 0xA600)      # 101001 1

    def test_alu_imediat(self):
        self.assertEqual(w("ADD #5"), w("ADDI 5"))
        self.assertEqual(w("ADDI #5"), 0xC005)
        self.assertEqual(w("SUBI -1"), 0xC5FF)    # 110001 0 111111111
        self.assertEqual(w("CMPI 255"), 0xE0FF)   # 111000 0 011111111
        self.assertEqual(w("ANDI -256"), 0xD500)  # 110101 0 100000000
        self.assertEqual(w("TSTI 0x10"), 0xE410)

    def test_numere(self):
        self.assertEqual(w("ADDI 0x1F"), 0xC01F)
        self.assertEqual(w("ADDI 0b101"), 0xC005)
        self.assertEqual(w("ADDI -0x10"), 0xC1F0)

    def test_memorie(self):
        self.assertEqual(w("LOAD X, 5"), 0x0805)      # 000010 0 000000101
        self.assertEqual(w("STORE Y, 511"), 0x0E00 | 0x1FF)  # 000011 1 111111111
        self.assertEqual(w("LDI Y, 255"), 0x12FF)

    def test_mov_si_stiva(self):
        self.assertEqual(w("MOV A, X"), 0x1400)   # 000101 0
        self.assertEqual(w("MOV A, Y"), 0x1600)   # 000101 1
        self.assertEqual(w("MOV X, A"), 0x1800)   # 000110 0
        self.assertEqual(w("MOV Y, A"), 0x1A00)
        self.assertEqual(w("PUSH X"), 0x1C00)     # 000111
        self.assertEqual(w("POP Y"), 0x2200)      # 001000 1

    def test_salturi(self):
        self.assertEqual(w("BRZ 0"), 0x4000)
        self.assertEqual(w("BRN 1"), 0x4401)
        self.assertEqual(w("BRC 2"), 0x4802)
        self.assertEqual(w("BRO 3"), 0x4C03)
        self.assertEqual(w("BRA 1023"), 0x53FF)

    def test_deplasari(self):
        self.assertEqual(w("LSL 3"), 0xE803)      # 111010
        self.assertEqual(w("LSR 4"), 0xEC04)
        self.assertEqual(w("RSL 1"), 0xF001)
        self.assertEqual(w("RSR 15"), 0xF40F)

    def test_case_insensitive(self):
        self.assertEqual(w("add y"), 0x8200)
        self.assertEqual(w("mov a, x"), 0x1400)


class TestSyntax(unittest.TestCase):
    def test_comentarii_si_linii_goale(self):
        r = assemble("; titlu\n\nADD X ; adună\n   \nHALT\n")
        self.assertEqual(r.program_words, [0x8000, 0x0400])

    def test_etichete_inainte_si_inapoi(self):
        r = assemble("start: NOP\n  BRA end\n  BRA start\nend:\n  HALT\n")
        self.assertEqual(r.program_words,
                         [0x0000, 0x5000 | 3, 0x5000 | 0, 0x0400])
        self.assertEqual(r.symbols["end"][:2], ("text", 3))

    def test_eticheta_singura_pe_linie(self):
        r = assemble("p:\nq:\nNOP\nBRA p\nBRA q")
        self.assertEqual(r.program_words[1:], [0x5000, 0x5000])

    def test_date_si_etichete_de_date(self):
        src = """
        .data
        va: .word 10
        vb: .word -3, 0x1234
        .text
        LOAD X, va
        LOAD Y, vb
        STORE X, 100
        """
        r = assemble(src)
        self.assertEqual(r.data, [10, 0xFFFD, 0x1234])
        self.assertEqual(r.program_words, [0x0800 | 0, 0x0A00 | 1, 0x0C00 | 100])

    def test_sectiuni_alternate(self):
        r = assemble(".data\nu: .word 1\n.text\nNOP\n.data\nv: .word 2\n")
        self.assertEqual(r.data, [1, 2])
        self.assertEqual(r.symbols["v"][:2], ("data", 1))
        self.assertEqual(len(r.code), 1)


class TestErrors(unittest.TestCase):
    def check(self, src, line, fragment):
        e = first_error(src)
        self.assertEqual(e.line, line, e)
        self.assertIn(fragment, e.msg)

    def test_instructiune_necunoscuta(self):
        self.check("NOP\nFOO X", 2, "instrucțiune necunoscută")

    def test_registru_gresit(self):
        self.check("ADD Z", 1, "registru greșit")
        self.check("NOP\nLDI W, 1", 2, "registru greșit")
        self.check("LDI A, 1", 1, "registrul A")
        self.check("MOV X, Y", 1, "MOV")
        self.check("MOV A, A", 1, "MOV")

    def test_imediat_in_afara_intervalului(self):
        self.check("ADDI 256", 1, "în afara intervalului -256…255")
        self.check("\nADD #-257", 2, "în afara intervalului")
        self.check("LDI X, 300", 1, "în afara intervalului")
        asm.assemble("ADDI 255\nADDI -256")      # limitele sunt valide

    def test_adresa_in_afara_intervalului(self):
        self.check("LOAD X, 512", 1, "0…511")
        self.check("STORE X, -1", 1, "0…511")
        self.check("BRA 1024", 1, "0…1023")
        asm.assemble("LOAD X, 511\nBRA 1023")

    def test_deplasare_in_afara_intervalului(self):
        self.check("LSL 16", 1, "0…15")

    def test_eticheta_nedefinita(self):
        self.check("NOP\nBRA nicaieri", 2, "etichetă nedefinită 'nicaieri'")
        self.check("LOAD X, lipsa", 1, "etichetă nedefinită")

    def test_eticheta_duplicata(self):
        self.check("p: NOP\nq: NOP\np: NOP", 3, "etichetă duplicată 'p'")

    def test_eticheta_din_sectiunea_gresita(self):
        self.check("cod: NOP\nLOAD X, cod", 2, "secțiunea .text")
        self.check(".data\ndat: .word 1\n.text\nBRA dat", 4, "secțiunea .data")

    def test_operanzi(self):
        self.check("ADD", 1, "cere 1 operand")
        self.check("HALT X", 1, "cere 0 operand")
        self.check("ADD 5", 1, "ADD #5")          # imediat fără #
        self.check("LDI X, abc", 1, "imediat invalid")

    def test_eticheta_nume_de_registru(self):
        self.check("X: NOP", 1, "nume de registru")
        self.check("a: NOP", 1, "nume de registru")

    def test_directive(self):
        self.check(".foo", 1, "directivă necunoscută")
        self.check(".word 1", 1, "doar în secțiunea .data")
        self.check(".data\nADD X", 2, "secțiunea .text")
        self.check(".data\n.word 70000", 2, "în afara intervalului")

    def test_toate_erorile_cu_linii(self):
        with self.assertRaises(AsmErrors) as c:
            assemble("FOO\nADD Z\nBRA x")
        self.assertEqual([e.line for e in c.exception.errors], [1, 2, 3])


class TestTableConsistency(unittest.TestCase):
    """Prinde greșeli de tabel (ex. coliziunea NOT/LSL de la bitul 14)."""

    def test_opcode_unic(self):
        ops = []
        for e in asm.ISA.values():
            ops.append(e["op"])
            if "imm_op" in e:
                ops.append(e["imm_op"])
        self.assertEqual(len(ops), len(set(ops)), "opcode duplicat în ISA")

    def test_imediat_are_bitul_14(self):
        for name, e in asm.ISA.items():
            if "imm_op" in e:
                self.assertEqual(e["imm_op"], e["op"] | 0b010000, name)


class TestCli(unittest.TestCase):
    def test_fisiere_generate(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "p.asm")
            with open(src, "w") as f:
                f.write(".data\nv: .word 7\n.text\nLOAD X, v\nHALT\n")
            out = os.path.join(d, "program.mem")
            self.assertEqual(asm.main([src, "-o", out, "--listing", "--pad", "4"]), 0)
            with open(out) as f:
                self.assertEqual(f.read(), "0800\n0400\n0000\n0000\n")
            with open(os.path.join(d, "data.mem")) as f:
                self.assertEqual(f.read(), "0007\n")
            with open(os.path.join(d, "program.lst")) as f:
                lst = f.read()
            self.assertIn("000010 0 000000000", lst)
            self.assertIn("LOAD X, v", lst)

    def test_imagini_logisim(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "p.asm")
            with open(src, "w") as f:
                f.write(".data\nv: .word 7, -1\n.text\nLOAD X, v\nHALT\n")
            out = os.path.join(d, "program.img")
            self.assertEqual(asm.main([src, "-o", out, "--logisim"]), 0)
            with open(out) as f:
                self.assertEqual(f.read(), "v3.0 hex words plain\n0800 0400\n")
            with open(os.path.join(d, "data.img")) as f:
                self.assertEqual(f.read(), "v3.0 hex words plain\n0007 ffff\n")

    def test_format_logisim_8_pe_linie(self):
        text = asm.format_logisim(range(10))
        self.assertEqual(text.splitlines()[1:], ["0000 0001 0002 0003 0004 0005 0006 0007",
                                                 "0008 0009"])

    def test_eroare_cod_de_iesire(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "bad.asm")
            with open(src, "w") as f:
                f.write("FOO\n")
            self.assertEqual(asm.main([src, "-o", os.path.join(d, "x.mem")]), 1)
            self.assertFalse(os.path.exists(os.path.join(d, "x.mem")))


class TestPrograms(unittest.TestCase):
    def test_programele_se_asambleaza_si_se_termina_cu_halt(self):
        files = sorted(glob.glob(os.path.join(HERE, "programs", "*.asm")))
        self.assertGreaterEqual(len(files), 6)
        halt = asm.ISA["HALT"]["op"] << asm.OPCODE_SHIFT
        for path in files:
            with self.subTest(os.path.basename(path)):
                with open(path, encoding="utf-8") as f:
                    r = assemble(f.read())
                self.assertEqual(r.program_words[-1], halt)


if __name__ == "__main__":
    unittest.main()
