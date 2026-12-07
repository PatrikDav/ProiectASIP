"""Teste pentru simulator.py. Rulare: python -m unittest -v   (sau pytest).
"""
import os
import unittest

import simulator as sim
from simulator import run_source

HERE = os.path.dirname(os.path.abspath(__file__))


def prog(name):
    return sim.run_file(os.path.join(HERE, "programs", name))


def run(src):
    return run_source(src + "\nHALT\n")


class TestAlu(unittest.TestCase):
    def test_add_carry_overflow(self):
        c = run("LDI X, -1\nMOV A, X\nADDI 1")          # 0xFFFF + 1
        self.assertEqual((c.A, c.Z, c.N, c.C, c.V), (0, 1, 0, 1, 0))
        c = run("LDI X, 127\nMOV A, X\nLSL 8\nORI 255\nADDI 1")   # 0x7FFF + 1
        self.assertEqual((c.A, c.N, c.C, c.V), (0x8000, 1, 0, 1))

    def test_sub_borrow(self):
        c = run("LDI X, 3\nMOV A, X\nSUBI 5")
        self.assertEqual((c.A, c.N, c.C, c.V), (0xFFFE, 1, 1, 0))
        c = run("LDI X, 5\nMOV A, X\nSUBI 3")
        self.assertEqual((c.A, c.C), (2, 0))

    def test_cmp_tst_nu_modifica_a(self):
        c = run("LDI X, 10\nMOV A, X\nCMPI 10")
        self.assertEqual((c.A, c.Z), (10, 1))
        c = run("LDI X, 12\nMOV A, X\nTSTI 3")
        self.assertEqual((c.A, c.Z), (12, 1))

    def test_inc_dec_not(self):
        c = run("LDI X, -1\nMOV A, X\nINC")
        self.assertEqual((c.A, c.Z, c.C), (0, 1, 1))
        c = run("DEC")
        self.assertEqual((c.A, c.N, c.C), (0xFFFF, 1, 1))
        c = run("NOT")
        self.assertEqual(c.A, 0xFFFF)

    def test_div_mod_cu_semn(self):
        c = run("LDI X, -42\nMOV A, X\nDIVI 5")
        self.assertEqual(c.A, (-8) & 0xFFFF)
        c = run("LDI X, -42\nMOV A, X\nMODI 5")
        self.assertEqual(c.A, (-2) & 0xFFFF)

    def test_impartire_la_zero(self):
        c = run("LDI X, 7\nMOV A, X\nDIVI 0")
        self.assertEqual(c.A, 7)
        c = run("LDI X, 7\nMOV A, X\nMODI 0")
        self.assertEqual(c.A, 0)

    def test_rotiri(self):
        c = run("LDI X, 1\nMOV A, X\nRSR 1")
        self.assertEqual(c.A, 0x8000)
        c = run("RSL 4")
        self.assertEqual(c.A, 0)

    def test_mov_si_ldi_nu_modifica_flagurile(self):
        c = run("LDI X, 0\nMOV A, X\nADDI 0\nLDI Y, -5\nMOV A, Y")
        self.assertEqual((c.A, c.Z, c.N), (0xFFFB, 1, 0))


class TestMemorie(unittest.TestCase):
    def test_load_store(self):
        c = run(".data\nv: .word 9\nr: .word 0\n.text\nLOAD Y, v\nSTORE Y, r\nSTORE Y, 511")
        self.assertEqual((c.Y, c.mem[1], c.mem[511]), (9, 9, 9))


class TestSalturi(unittest.TestCase):
    def test_conditii(self):
        src = """
            LDI X, 0
            MOV A, X
            ADDI 0
            BRZ z
            LDI Y, 1
        z:  SUBI 1
            BRN n
            LDI Y, 1
        n:  BRC c
            LDI Y, 1
        c:  LDI X, 127
            MOV A, X
            LSL 8
            ORI 255
            ADDI 1
            BRO v
            LDI Y, 1
        v:  BRA gata
            LDI Y, 1
        gata:"""
        self.assertEqual(run(src).Y, 0)

    def test_salt_neluat(self):
        c = run("LDI X, 1\nMOV A, X\nCMPI 0\nBRZ sari\nLDI Y, 9\nsari:")
        self.assertEqual(c.Y, 9)

    def test_bucla(self):
        c = run("LDI X, 5\nMOV A, X\nb: DEC\nBRZ gata\nBRA b\ngata:")
        self.assertEqual((c.A, c.cycles), (0, 2 + 5 * 2 + 4))


class TestStiva(unittest.TestCase):
    def test_push_pop(self):
        c = run("LDI X, 1\nLDI Y, 2\nPUSH X\nPUSH Y\nPOP X\nPOP Y")
        self.assertEqual((c.X, c.Y, c.SP), (2, 1, 0))
        self.assertEqual(c.mem[511], 1)
        self.assertEqual(c.mem[510], 2)

    def test_sp_scade_la_push(self):
        c = run("PUSH X\nPUSH X\nPUSH X")
        self.assertEqual(c.SP, 0xFFFD)

    def test_jmp_ret(self):
        src = """
            JMP sub
            LDI Y, 5
            HALT
        sub: LDI X, 3
            RET"""
        c = run_source(src)
        self.assertEqual((c.X, c.Y, c.SP, c.cycles), (3, 5, 0, 4))
        self.assertEqual(c.mem[511], 1)

    def test_apeluri_imbricate(self):
        src = """
            JMP f
            HALT
        f:  JMP g
            RET
        g:  LDI X, 8
            RET"""
        c = run_source(src)
        self.assertEqual((c.X, c.SP, c.PC), (8, 0, 1))


class TestCicli(unittest.TestCase):
    def test_o_instructiune_un_ciclu(self):
        c = run("NOP\nNOP\nLDI X, 1")
        self.assertEqual(c.cycles, 3)
        self.assertEqual(c.PC, 3)          # PC rămâne pe HALT

    def test_fara_halt(self):
        with self.assertRaises(sim.SimError):
            run_source("NOP")


class TestPrograme(unittest.TestCase):
    """Starea finală din comentariul fiecărui program."""

    def test_01_add_sub(self):
        c = prog("01_add_sub.asm")
        self.assertEqual((c.A, c.X, c.Y, c.Z, c.N), (0xFFFE, 3, 0x3FC0, 0, 1))

    def test_02_mul_div_mod(self):
        c = prog("02_mul_div_mod.asm")
        self.assertEqual((c.A, c.X, c.Y), (2, 42, 0xFFFB))

    def test_03_logic(self):
        c = prog("03_logic.asm")
        self.assertEqual((c.A, c.X, c.Y, c.Z, c.N), (0xFF3F, 0xC0, 1, 0, 0))

    def test_04_shift_rotate(self):
        c = prog("04_shift_rotate.asm")
        self.assertEqual((c.A, c.X), (2, 3))

    def test_05_cmp(self):
        c = prog("05_cmp.asm")
        self.assertEqual((c.A, c.X, c.Y, c.Z, c.N), (10, 10, 30, 0, 1))

    def test_06_load_store(self):
        c = prog("06_load_store.asm")
        self.assertEqual((c.A, c.X, c.Y), (0xFFEB, 0xFFEB, 0x1234))
        self.assertEqual(c.mem[:5], [0x000A, 0xFFFD, 0x1234, 0x0007, 0xFFEB])
        self.assertEqual(c.mem[100], 0x1234)

    def test_07_expresie_x(self):
        c = prog("07_expresie_x.asm")
        self.assertEqual((c.A, c.X, c.Y), (3, 3, 66))
        self.assertEqual(c.mem[7], 3)
        self.assertEqual(c.cycles, 22)

    def test_08_salturi(self):
        c = prog("08_salturi.asm")
        self.assertEqual((c.A, c.X, c.Y), (0x8000, 7, 55))
        self.assertEqual(c.mem[1], 55)

    def test_09_stiva(self):
        c = prog("09_stiva.asm")
        self.assertEqual((c.A, c.X, c.Y, c.SP), (122, 122, 11, 0))
        self.assertEqual(c.mem[510:512], [22, 122])

    def test_10_expresie_x_subrutina(self):
        c = prog("10_expresie_x_subrutina.asm")
        self.assertEqual((c.A, c.X, c.SP), (3, 3, 0))
        self.assertEqual(c.mem[7], 3)
        self.assertEqual(c.mem[7], prog("07_expresie_x.asm").mem[7])

    def test_11_strat_retea(self):
        c = prog("11_strat_retea.asm")
        self.assertEqual(c.mem[11:13], [15, 0])
        self.assertEqual(c.cycles, 47)


if __name__ == "__main__":
    unittest.main()
