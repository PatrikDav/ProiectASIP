; 01_add_sub.asm - adunare, scadere, overflow, carry
; Conventii presupuse (de confirmat cu alu.v): Z,N din rezultat;
; la ADD: C = carry unsigned, V = overflow cu semn. C la SUB nu e verificat aici.
; Nota: A nu se poate incarca direct -> LDI X,k apoi MOV A,X.

        LDI X, 10
        MOV A, X
        ADDI 5          ; A = 15
        ADD X           ; A = 25
        SUBI 3          ; A = 22
        LDI Y, 7
        SUB Y           ; A = 15 = 0x000F      Z=0 N=0

; --- A = 0x7FFF construit doar cu ADD: 255 * 2^7 + 127 ---
        LDI X, 255
        MOV A, X
        MOV Y, A        ; Y = 255
        ADD Y           ; dublare, de 7 ori
        MOV Y, A
        ADD Y
        MOV Y, A
        ADD Y
        MOV Y, A
        ADD Y
        MOV Y, A
        ADD Y
        MOV Y, A
        ADD Y
        MOV Y, A
        ADD Y           ; A = 32640 = 0x7F80
        ADDI 127        ; A = 0x7FFF           Z=0 N=0 C=0 V=0

; --- overflow cu semn: 0x7FFF + 1 ---
        ADDI 1          ; A = 0x8000           Z=0 N=1 C=0 V=1
; --- overflow la scadere: 0x8000 - 1 ---
        SUBI 1          ; A = 0x7FFF           Z=0 N=0 V=1

; --- carry: 0xFFFF + 1 ---
        LDI X, -1
        MOV A, X        ; A = 0xFFFF
        ADDI 1          ; A = 0x0000           Z=1 N=0 C=1 V=0

; --- rezultat negativ la scadere: 3 - 5 ---
        LDI X, 3
        MOV A, X
        SUBI 5          ; A = -2 = 0xFFFE      Z=0 N=1

; STARE FINALA: A = 0xFFFE, X = 3, Y = 0x3FC0 (16320, ultimul MOV Y,A din dublare)
;                flaguri: Z=0 N=1
        HALT
