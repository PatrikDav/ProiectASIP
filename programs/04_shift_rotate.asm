; 04_shift_rotate.asm - deplasari logice si rotiri (n = 0..15)
; Conventie presupusa: LSR logic (intra 0 pe bitul 15). Flagurile nu sunt verificate.

        LDI X, 1
        MOV A, X        ; A = 0x0001
        LSL 4           ; A = 0x0010
        LSL 8           ; A = 0x1000
        LSR 12          ; A = 0x0001

; --- rotiri: 0x8001 ---
        RSR 1           ; A = 0x8000
        ORI 1           ; A = 0x8001
        RSL 4           ; A = 0x0018   (0x8001 rotit stanga 4)
        RSR 4           ; A = 0x8001   (inapoi)
        LSR 1           ; A = 0x4000   (logic: intra 0)
        LDI X, 3
        MOV A, X        ; A = 0x0003
        RSR 1           ; A = 0x8001
        LSL 1           ; A = 0x0002   (bitul 15 se pierde)

; STARE FINALA: A = 0x0002, X = 3
        HALT
