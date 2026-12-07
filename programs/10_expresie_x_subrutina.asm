; 10_expresie_x_subrutina.asm - X = (a*b*c + d/e) mod (f - g) cu subrutina
; Parametrii se dau prin stiva, rezultatul se intoarce tot prin stiva.
;   apelantul: PUSH a, b, c, d, e, f, g   apoi JMP expr   apoi POP rezultat
;   la intrarea in expr: varful stivei = adresa de intoarcere, sub ea g, f, ..., a
; Valori ca in 07: a=3 b=4 c=5 d=20 e=3 f=10 g=3 -> rezultat 3

        .data
va:     .word 3
vb:     .word 4
vc:     .word 5
vd:     .word 20
ve:     .word 3
vf:     .word 10
vg:     .word 3
rez:    .word 0
t_ret:  .word 0         ; variabile de lucru ale subrutinei
t_div:  .word 0
t_cat:  .word 0

        .text
; --- programul principal ---
        LOAD X, va
        PUSH X
        LOAD X, vb
        PUSH X
        LOAD X, vc
        PUSH X
        LOAD X, vd
        PUSH X
        LOAD X, ve
        PUSH X
        LOAD X, vf
        PUSH X
        LOAD X, vg
        PUSH X
        JMP expr        ; pune PC+1 pe stiva si sare
        POP X           ; rezultatul
        STORE X, rez    ; Mem[7] = 3
        HALT            ; SP = 0, stiva e din nou goala

; --- subrutina: consuma cei 7 parametri, lasa rezultatul pe stiva ---
expr:   POP X           ; adresa de intoarcere
        STORE X, t_ret

        POP Y           ; g
        POP X           ; f
        MOV A, X
        SUB Y           ; A = f - g
        MOV X, A
        STORE X, t_div

        POP Y           ; e
        POP X           ; d
        MOV A, X
        DIV Y           ; A = d / e
        MOV X, A
        STORE X, t_cat

        POP X           ; c
        MOV A, X
        POP X           ; b
        MUL X
        POP X           ; a
        MUL X           ; A = a*b*c

        LOAD Y, t_cat
        ADD Y           ; A = a*b*c + d/e
        LOAD Y, t_div
        MOD Y           ; A = (...) mod (f - g)

        MOV X, A
        PUSH X          ; rezultatul pe stiva
        LOAD X, t_ret
        PUSH X          ; adresa de intoarcere inapoi in varf
        RET

; STARE FINALA: A = 3, X = 3, Y = 7, SP = 0, Mem[7] = 3
