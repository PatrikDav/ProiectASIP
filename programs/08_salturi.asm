; 08_salturi.asm - bucle si salturi conditionate (fara CALL)
; 1) suma 1 + 2 + ... + 10 cu o bucla numarata invers (DEC + BRZ / BRA)
; 2) BRN, BRC, BRO: fiecare salt sare peste un "LDI Y, -1" (marcaj de eroare)

        .data
n:      .word 10
suma:   .word 0

        .text
; --- 1) suma 1..10: Y = suma, X = contor ---
        LDI Y, 0
        LOAD X, n       ; X = 10
bucla:  MOV A, Y
        ADD X           ; suma += contor
        MOV Y, A
        MOV A, X
        DEC             ; contor - 1, seteaza Z cand ajunge la 0
        MOV X, A
        BRZ gata
        BRA bucla
gata:   STORE Y, suma   ; Mem[1] = 55

; --- 2) BRN: 3 - 5 e negativ ---
        LDI X, 3
        MOV A, X
        SUBI 5          ; N = 1
        BRN neg_ok
        LDI Y, -1       ; nu trebuie sa ajunga aici
neg_ok:
; --- BRC: 0xFFFF + 1 da transport ---
        LDI X, -1
        MOV A, X
        INC             ; C = 1
        BRC c_ok
        LDI Y, -1
c_ok:
; --- BRO: 0x7FFF + 1 da depasire cu semn ---
        LDI X, 127
        MOV A, X
        LSL 8
        ORI 255         ; A = 0x7FFF
        ADDI 1          ; V = 1
        BRO v_ok
        LDI Y, -1
v_ok:
; --- salt neluat: Z = 0, deci se executa LDI X, 7 ---
        BRZ sfarsit
        LDI X, 7
sfarsit:
; STARE FINALA: A = 0x8000, X = 7, Y = 55 (0x0037), Mem[1] = 55
        HALT
