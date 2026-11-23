; 05_cmp.asm - CMP/CMPI: A nu se modifica, se seteaza doar flagurile
; Conventie presupusa: Z = (A-op == 0), N = bitul 15 al lui A-op.

        LDI X, 10
        MOV A, X        ; A = 10
        CMPI 10         ; 10-10 = 0            Z=1 N=0
        LDI Y, 10
        CMP Y           ; 10-10 = 0            Z=1 N=0 (varianta cu registru)
        CMPI 3          ; 10-3  = 7            Z=0 N=0
        CMPI 20         ; 10-20 = -10          Z=0 N=1
        LDI Y, 30
        CMP Y           ; 10-30 = -20          Z=0 N=1
        CMPI 10         ; inapoi la Z=1
        CMPI 20         ; final: N=1

; STARE FINALA: A = 10 (neschimbat), X = 10, Y = 30, flaguri Z=0 N=1
        HALT
