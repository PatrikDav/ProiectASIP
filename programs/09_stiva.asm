; 09_stiva.asm - PUSH / POP: interschimbarea lui X cu Y prin stiva
; Stiva creste in jos: SP porneste de la 0, primul PUSH scrie la adresa 511.

        LDI X, 11
        LDI Y, 22
        PUSH X          ; SP = 0xFFFF, Mem[511] = 11
        PUSH Y          ; SP = 0xFFFE, Mem[510] = 22
        POP X           ; X = 22, SP = 0xFFFF
        POP Y           ; Y = 11, SP = 0

; --- A nu se poate pune direct pe stiva: trece prin X ---
        MOV A, X
        ADDI 100        ; A = 122
        MOV X, A
        PUSH X          ; Mem[511] = 122
        LDI X, 0
        POP X           ; X = 122

; STARE FINALA: A = 122 (0x007A), X = 122, Y = 11, SP = 0, Mem[510] = 22, Mem[511] = 122
        HALT
