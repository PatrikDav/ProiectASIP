; 07_expresie_x.asm - X = (a*b*c + d/e) mod (f - g), fara subrutina
; Valori (etichetele au prefixul v, pentru ca "a" e numele registrului A):
;   a=3 b=4 c=5 d=20 e=3 f=10 g=3
;   a*b*c = 60, d/e = 6, suma = 66, f-g = 7, 66 mod 7 = 3
; Rezultatul se scrie in memorie la eticheta rez.

        .data
va:     .word 3
vb:     .word 4
vc:     .word 5
vd:     .word 20
ve:     .word 3
vf:     .word 10
vg:     .word 3
rez:    .word 0

        .text
; --- a*b*c ---
        LOAD X, va
        MOV A, X        ; A = a
        LOAD X, vb
        MUL X           ; A = a*b
        LOAD X, vc
        MUL X           ; A = a*b*c = 60
        MOV Y, A        ; Y = 60 (pastram produsul)

; --- d/e ---
        LOAD X, vd
        MOV A, X        ; A = d
        LOAD X, ve
        DIV X           ; A = d/e = 6

; --- suma ---
        ADD Y           ; A = 60 + 6 = 66
        MOV Y, A        ; Y = 66

; --- f-g ---
        LOAD X, vf
        MOV A, X        ; A = f
        LOAD X, vg
        SUB X           ; A = f-g = 7
        MOV X, A        ; X = 7

; --- mod ---
        MOV A, Y        ; A = 66
        MOD X           ; A = 66 mod 7 = 3
        MOV X, A
        STORE X, rez    ; Mem[rez] = 3

; STARE FINALA: A = 3, X = 3, Y = 66 (0x0042), Mem[7] = 3, 22 cicli
        HALT
