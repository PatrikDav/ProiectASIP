; 11_strat_retea.asm - un strat de retea: 2 neuroni, 3 intrari
; y[j] = ReLU(w[j][0]*x[0] + w[j][1]*x[1] + w[j][2]*x[2] + b[j])
; Varianta de referinta pe procesorul de uz general (MUL + ADD, ReLU cu BRN).
; x = (3, -2, 5), w = ((1, 2, 3), (-4, 1, -2)), b = (1, 2)
;   neuron 0: 3 - 4 + 15 + 1 = 15  -> y0 = 15
;   neuron 1: -12 - 2 - 10 + 2 = -22 -> y1 = 0

        .data
x0:     .word 3
x1:     .word -2
x2:     .word 5
w00:    .word 1
w01:    .word 2
w02:    .word 3
w10:    .word -4
w11:    .word 1
w12:    .word -2
b0:     .word 1
b1:     .word 2
y0:     .word 0
y1:     .word 0

        .text
; --- neuron 0 ---
        LOAD X, x0
        MOV A, X
        LOAD X, w00
        MUL X           ; A = w00*x0
        MOV Y, A        ; Y = suma
        LOAD X, x1
        MOV A, X
        LOAD X, w01
        MUL X
        ADD Y
        MOV Y, A
        LOAD X, x2
        MOV A, X
        LOAD X, w02
        MUL X
        ADD Y
        MOV Y, A
        LOAD X, b0
        MOV A, X
        ADD Y           ; A = suma + b0
        BRN neg0        ; ReLU
        MOV X, A
        BRA st0
neg0:   LDI X, 0
st0:    STORE X, y0

; --- neuron 1 ---
        LOAD X, x0
        MOV A, X
        LOAD X, w10
        MUL X
        MOV Y, A
        LOAD X, x1
        MOV A, X
        LOAD X, w11
        MUL X
        ADD Y
        MOV Y, A
        LOAD X, x2
        MOV A, X
        LOAD X, w12
        MUL X
        ADD Y
        MOV Y, A
        LOAD X, b1
        MOV A, X
        ADD Y
        BRN neg1
        MOV X, A
        BRA st1
neg1:   LDI X, 0
st1:    STORE X, y1

; STARE FINALA: Mem[11] = 15, Mem[12] = 0, A = 0xFFEA (-22), 47 cicli
        HALT
