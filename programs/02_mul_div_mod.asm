; 02_mul_div_mod.asm - MUL, DIV, MOD cu numere pozitive si negative
; Conventie presupusa (de confirmat cu Olivia): DIV trunchiaza spre zero,
; MOD are semnul dividendului (-42 / 5 = -8, -42 mod 5 = -2). Flagurile nu sunt verificate.

; --- pozitive, cu imediat ---
        LDI X, 7
        MOV A, X
        MULI 6          ; A = 42 = 0x002A
        DIVI 5          ; A = 8
        LDI X, 42
        MOV A, X
        MODI 5          ; A = 2

; --- negative, cu registre ---
        LDI X, -7
        MOV A, X
        MULI 6          ; A = -42 = 0xFFD6
        MOV X, A        ; X = -42
        LDI Y, 5
        DIV Y           ; A = -8 = 0xFFF8
        MOV A, X
        MOD Y           ; A = -2 = 0xFFFE

; --- negativ * negativ ---
        LDI X, -3
        LDI Y, -4
        MOV A, X
        MUL Y           ; A = 12 = 0x000C

; --- pozitiv / negativ ---
        LDI X, 42
        MOV A, X
        LDI Y, -5
        DIV Y           ; A = -8 = 0xFFF8
        MOV A, X
        MOD Y           ; A = 2

; STARE FINALA: A = 2, X = 42, Y = -5 (0xFFFB)
        HALT
