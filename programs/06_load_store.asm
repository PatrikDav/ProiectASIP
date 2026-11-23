; 06_load_store.asm - LOAD / STORE cu valori din .data
; Adrese date: va=0, vb=1, vc=2, r1=3, r2=4.
; Conventie presupusa: Mem[100] e in afara .data si e scris doar de STORE.

        .data
va:     .word 10
vb:     .word -3
vc:     .word 0x1234
r1:     .word 0
r2:     .word 0

        .text
        LOAD X, va      ; X = 10
        LOAD Y, vb      ; Y = -3 = 0xFFFD
        MOV A, X        ; A = 10
        ADD Y           ; A = 7
        MOV X, A
        STORE X, r1     ; Mem[3] = 7
        MUL Y           ; A = 7 * -3 = -21 = 0xFFEB
        MOV X, A
        STORE X, r2     ; Mem[4] = 0xFFEB
        LOAD Y, vc      ; Y = 0x1234
        STORE Y, 100    ; Mem[100] = 0x1234 (adresa numerica)

; STARE FINALA: A = 0xFFEB, X = 0xFFEB, Y = 0x1234
; Memorie date: [0]=0x000A [1]=0xFFFD [2]=0x1234 [3]=0x0007 [4]=0xFFEB [100]=0x1234
        HALT
