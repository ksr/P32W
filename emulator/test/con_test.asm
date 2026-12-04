; con_test.asm -- console mode at gate level (D156; docs/front-panel-design.md
; section 3): the CPU card as wired against both emulators. It is its own
; console program: console mode starts at 0, where reset starts too, so the
; code at 0 asks STATUS' CON which it is. The script (con_test.dp) holds
; -PANELIN low from the start, so HALT enters console mode, and later holds
; -CONREQ low for 120 instructions: console mode at each instruction's END,
; one instruction of the program a CRET (the panel's STEP).
; r1 = case; a mismatch ends with r1 = that case. All pass: r1 = 0.

REC      = 0x00100000           ; the console program's record, in RAM
R_R2     = 0                    ; (the program's r2, r3 while the console runs)
R_R3     = 4
R_COUNT  = 8                    ; console entries
R_CPC    = 12                   ; the last entry's CPC, STATUS, CR1
R_ST     = 16
R_CR1    = 20
R_ACT    = 24                   ; what the program asks of the next entry
SSP_TOP  = 0x00200000
CON      = 0x10                 ; STATUS: CON, CS, CIE (D156)
CS       = 0x20
CIE      = 0x40

        mfcr  r1, STATUS        ; at 0: reset, or console mode?
        andi  r1, r1, CON
        bnez  r1, console
        jmp     main

; ---- the console program: record the entry, do what R_ACT asks, CRET
console:
        li    r1, REC
        sw    r2, R_R2(r1)
        sw    r3, R_R3(r1)
        lw    r2, R_COUNT(r1)
        addi  r2, r2, 1
        sw    r2, R_COUNT(r1)
        mfcr  r2, CPC
        sw    r2, R_CPC(r1)
        mfcr  r2, STATUS
        sw    r2, R_ST(r1)
        mfcr  r2, CR1
        sw    r2, R_CR1(r1)
        lw    r3, R_ACT(r1)
        sw    r0, R_ACT(r1)
        li    r2, 1
        beq   r3, r2, act_r1
        li    r2, 2
        beq   r3, r2, act_skip
        li    r2, 3
        beq   r3, r2, act_cie
        li    r2, 9
        beq   r3, r2, act_end
        jmp     con_ret
act_r1: li    r2, 0x1234        ; 1: the program's r1 becomes 0x1234
        mtcr  CR1, r2
        jmp     con_ret
act_skip:                       ; 2: skip the instruction after the HALT
        mfcr  r2, CPC
        addi  r2, r2, 4
        mtcr  CPC, r2
        jmp     con_ret
act_cie:                        ; 3: return with interrupts off (CIE clear)
        mfcr  r2, STATUS
        andi  r2, r2, 0x3F
        mtcr  STATUS, r2
        jmp     con_ret
act_end:                        ; 9: stop here, r1 = the program's r1
        mfcr  r1, CR1
        halt                    ; (CON set: a real HALT)
con_ret:
        lw    r2, R_R2(r1)
        lw    r3, R_R3(r1)
        cret

; ---- the program
main:   li    sp, SSP_TOP
        li    r6, REC
        sw    r0, R_COUNT(r6)
        sw    r0, R_ACT(r6)
        la    r4, unexpected
        mtcr  VBR, r4
        li    r4, 3             ; S and IE on, IMASK 0: nothing can interrupt
        mtcr  STATUS, r4
        li    r1, 0

        addi  r1, r1, 1         ; 1  HALT with a panel in: console mode, back after it
        li    r7, 0x77
        halt
h1:     lw    r2, R_COUNT(r6)
        li    r3, 1
        bne   r2, r3, fail
        lw    r2, R_CPC(r6)
        la    r3, h1
        bne   r2, r3, fail
        addi  r1, r1, 1         ; 2  the entry's STATUS: CON, CS = S, CIE = IE; S on, IE off
        lw    r2, R_ST(r6)
        andi  r2, r2, 0x73
        li    r3, CON | CS | CIE | 1
        bne   r2, r3, fail
        addi  r1, r1, 1         ; 3  back: STATUS as it was, CON clear; CR1 was r1; r7 kept
        mfcr  r2, STATUS
        andi  r2, r2, 0x73
        li    r3, 3
        bne   r2, r3, fail
        lw    r2, R_CR1(r6)     ; (r1 was 1 at that HALT)
        li    r3, 1
        bne   r2, r3, fail
        li    r3, 0x77
        bne   r7, r3, fail
        addi  r1, r1, 1         ; 4  the console sets r1 (CR1)
        li    r2, 1
        sw    r2, R_ACT(r6)
        mov   r8, r1
        halt
        li    r3, 0x1234
        bne   r1, r3, fail0
        mov   r1, r8
        addi  r1, r1, 1         ; 5  the console moves CPC: the instruction after HALT is skipped
        li    r2, 2
        sw    r2, R_ACT(r6)
        li    r7, 5
        halt
        li    r7, 0             ; (skipped)
        li    r3, 5
        bne   r7, r3, fail
        addi  r1, r1, 1         ; 6  MTCR STATUS in console mode writes CIE: back with IE off
        li    r2, 3
        sw    r2, R_ACT(r6)
        halt
        mfcr  r2, STATUS
        andi  r2, r2, 0x73
        li    r3, 1
        bne   r2, r3, fail
        li    r4, 3
        mtcr  STATUS, r4
        addi  r1, r1, 1         ; 7  -CONREQ held low (the script, during this loop): an entry at
        lw    r9, R_COUNT(r6)   ;    each END, one instruction a CRET; the loop's sums are right
        li    r5, 0
        li    r10, 0
        li    r11, 300
loop:   addi  r5, r5, 1
        add   r10, r10, r5
        blt   r5, r11, loop
        li    r3, 300
        bne   r5, r3, fail
        li    r3, 45150         ; 1 + 2 + ... + 300
        bne   r10, r3, fail
        addi  r1, r1, 1         ; 8  entries during the loop, a CPC each in it
        lw    r2, R_COUNT(r6)
        sub   r2, r2, r9
        li    r3, 3
        blt   r2, r3, fail
        lw    r2, R_CPC(r6)
        la    r3, loop
        blt   r2, r3, fail
        la    r3, done8
        bgt   r2, r3, fail
done8:  li    r1, 0             ; all pass
        jmp     end
fail0:  mov   r1, r8
fail:   nop
end:    li    r2, 9             ; the console ends the run with this r1
        sw    r2, R_ACT(r6)
        halt
unexpected:
        li    r1, 99
        halt
