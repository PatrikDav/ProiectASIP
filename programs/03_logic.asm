; 03_logic.asm - AND / OR / XOR / NOT si TST
; Conventie presupusa: Z,N din rezultat. TST nu modifica A.

        LDI X, 240
        MOV A, X        ; A = 0x00F0
        ANDI 0x3C       ; A = 0x0030
        ORI 0x0F        ; A = 0x003F
        XORI 0xFF       ; A = 0x00C0
        NOT             ; A = 0xFF3F           N=1

; --- cu registre ---
        LDI X, 0x55
        LDI Y, 0x0F
        MOV A, X        ; A = 0x0055
        AND Y           ; A = 0x0005
        OR X            ; A = 0x0055
        XOR Y           ; A = 0x005A

; --- TST: A ramane neschimbat, se modifica doar flagurile ---
        LDI X, 192
        MOV A, X        ; A = 0x00C0
        TSTI 0x30       ; 0xC0 & 0x30 = 0      Z=1 N=0, A = 0x00C0
        TSTI 0x80       ; 0xC0 & 0x80 = 0x80   Z=0 N=0, A = 0x00C0
        NOT             ; A = 0xFF3F
        TSTI -256       ; 0xFF3F & 0xFF00 = 0xFF00  Z=0 N=1, A = 0xFF3F
        LDI Y, 1
        TST Y           ; 0xFF3F & 1 = 1       Z=0 N=0, A = 0xFF3F

; STARE FINALA: A = 0xFF3F, X = 0x00C0, Y = 1, flaguri Z=0 N=0
        HALT
