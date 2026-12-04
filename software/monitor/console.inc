; console.inc -- the front panel's console program (D156; docs/front-panel-design.md).
; Included by monitor.asm. The CPU comes here, at address 0 with STATUS.CON set,
; when -CONREQ is low (the panel's HALT up, or the debug card's) or a program
; executes HALT with -PANELIN low: supervisor mode, interrupts off, CPC = the
; program's next instruction, CR1 = its r1 (so r1 is free). Everything else is
; as the program left it.
;
; It saves the program's registers in a save area, serves the panel's buttons
; and the debug card's commands (section 8a), and puts everything back for
; CONT, STEP, START and BOOT, which end with CRET. The save area is the panel
; card's RAM when the card is in, and otherwise the console's own page of the
; machine's memory, CONPAGE, which the kernel leaves out of its free frames
; (kernel/vm.c). The registers go to CONPAGE first in any case: the panel card
; is found by reading its ID, and an empty window is a trap (which changes EPC,
; CAUSE, BADADDR, PS and PIE); then, with the card in, they are copied to it.
;
; The panel card, window 4 (fixed):
PANEL    = -16384               ; 0xFFFF_C000, a sign-extended 16-bit offset from r0
P_SR     = 0xF00                ; the switch register (read)
P_SW     = 0xF04                ; bit 0 HALT, 1 REG, 2 PATHS; bits 8-14 the buttons held (debounced
                                ; levels: a press is a bit that came on since the last read, V_SW)
P_LAMPA  = 0xF08                ; the ADDRESS lamps
P_LAMPD  = 0xF0C                ; the DATA lamps
P_LAMPS  = 0xF10                ; bit 0 READ, 1 WRITE, 2 REG, 3 ERROR, 4 KERNEL, 5 USER (the program's)
P_ID     = 0xFF0                ; the card ID (a byte): 5
ID_PANEL = 5
P_STACK  = 0xF00                ; the console's stack, down from the registers
; With no panel card the same offsets in CONPAGE (the lamp words are written
; there, harmlessly, where the debug card may read them):
CONPAGE  = 0x001FE000           ; just below the monitor's line buffer's page
C_AREA   = 0xF20                ; in CONPAGE: the save area in use (CONPAGE or PANEL)
; The save area: register n (0-23) at 4 * n --
;   0-14 r0-r14 (15: the program's r15 is its USP or SSP, below), 16 PC (CPC),
;   17 STATUS as the program had it (S, IE, PS, PIE), 18 EPC, 19 CAUSE,
;   20 BADADDR, 21 VBR, 22 USP, 23 SSP
NREGS    = 24
S_PC     = 64
S_STATUS = 68
S_EPC    = 72
S_CAUSE  = 76
S_BAD    = 80
S_VBR    = 84
S_USP    = 88
S_SSP    = 92
V_ADDR   = 0x80                 ; the loaded address (or register number); START's address
V_LAST   = 0x84                 ; the last button: 0, 1 EXAM, 2 DEP (a repeat steps first)
V_CMD    = 0x88                 ; the debug card's command (section 8a): 1 CONT (STEP with
                                ; -CONREQ held), 2 START at V_ADDR, 3 BOOT; cleared when taken
V_COUNT  = 0x8C                 ; console entries, counted (a STEP's end is the next)
V_STATE  = 0x90                 ; 1: the registers are saved and the console waits; 0: running
V_SW     = 0x94                 ; SW at the last read (the panel card: a press is a bit come on since)
V_MODE   = 0x98                 ; the KERNEL or USER lamp bit: the halted program's mode
C_START  = 2
C_BOOT   = 3
B_LOAD   = 0x100                ; SW's button bits
B_EXAM   = 0x200
B_DEP    = 0x400
B_CONT   = 0x800
B_STEP   = 0x1000
B_START  = 0x2000
B_BOOT   = 0x4000

console:
        li    r1, CONPAGE
        sw    r2, 8(r1)
        sw    r3, 12(r1)
        sw    r4, 16(r1)
        sw    r5, 20(r1)
        sw    r6, 24(r1)
        sw    r7, 28(r1)
        sw    r8, 32(r1)
        sw    r9, 36(r1)
        sw    r10, 40(r1)
        sw    r11, 44(r1)
        sw    r12, 48(r1)
        sw    r13, 52(r1)
        sw    r14, 56(r1)
        sw    r15, S_SSP(r1)    ; supervisor mode now: r15 is the SSP
        sw    r0, 0(r1)
        mfcr  r2, CR1
        sw    r2, 4(r1)
        mfcr  r2, CPC
        sw    r2, S_PC(r1)
        mfcr  r2, STATUS        ; CS, CIE: the program's S and IE; PS, PIE as they are
        andi  r3, r2, 0xC
        srli  r4, r2, 5
        andi  r4, r4, 3
        or    r3, r3, r4
        sw    r3, S_STATUS(r1)
        mfcr  r2, EPC
        sw    r2, S_EPC(r1)
        mfcr  r2, CAUSE
        sw    r2, S_CAUSE(r1)
        mfcr  r2, BADADDR
        sw    r2, S_BAD(r1)
        mfcr  r2, VBR
        sw    r2, S_VBR(r1)
        mfcr  r2, USP
        sw    r2, S_USP(r1)
        sw    r1, C_AREA(r1)
        la    r2, con_nocard    ; is the panel card in? (an empty window: a BUSERROR)
        mtcr  VBR, r2
        li    r2, PANEL
        lbu   r3, P_ID(r2)
        li    r4, ID_PANEL
        bne   r3, r4, con_nocard
        li    r3, 0             ; it is: the registers to its RAM, the save area there
con_copy:
        add   r4, r1, r3
        lw    r5, 0(r4)
        add   r4, r2, r3
        sw    r5, 0(r4)
        addi  r3, r3, 4
        li    r4, NREGS * 4
        blt   r3, r4, con_copy
        sw    r2, C_AREA(r1)
        mov   r1, r2
con_nocard:                     ; r1: the save area
        la    r2, con_trap      ; a bad EXAMINE comes back here, not to the program's handler
        mtcr  VBR, r2
        sw    r0, V_CMD(r1)
        lw    r2, V_COUNT(r1)
        addi  r2, r2, 1
        sw    r2, V_COUNT(r1)
        sw    r0, V_LAST(r1)
        lw    r2, S_PC(r1)      ; the lamps: the PC, and the word there
        sw    r2, V_ADDR(r1)
        sw    r2, P_LAMPA(r1)
        sw    r0, P_LAMPD(r1)
        lw    r2, S_STATUS(r1)  ; the halted program's mode: KERNEL or USER
        andi  r2, r2, 1
        li    r3, 0x20          ; USER
        beqz  r2, cn_mode
        li    r3, 0x10          ; KERNEL
cn_mode:
        sw    r3, V_MODE(r1)
        sw    r3, P_LAMPS(r1)
        li    r3, PANEL
        bne   r1, r3, cn_wait
        lw    r2, P_SW(r1)      ; the levers held now (a STEP's, say) are not presses
        sw    r2, V_SW(r1)
cn_wait:
        li    r2, 1             ; waiting: last, so the debug card's V_ADDR is not overwritten
        sw    r2, V_STATE(r1)

; ---------------------------------------------------------------- the loop
con_loop:
        li    r1, CONPAGE       ; r1: the save area
        lw    r1, C_AREA(r1)
        addi  sp, r1, P_STACK
con_poll:
        lw    r2, V_CMD(r1)     ; the debug card's command, if any
        bnez  r2, con_cmd
        li    r3, PANEL
        bne   r1, r3, con_poll  ; no panel card: nothing else to wait for
        lw    r8, P_SW(r1)      ; r8: the levers and the buttons held
        lw    r9, V_SW(r1)
        sw    r8, V_SW(r1)
        and   r9, r8, r9
        xor   r9, r8, r9        ; r9: the buttons come on since the last read: pressed
        andi  r2, r9, 0xFF00
        beqz  r2, con_poll
        andi  r2, r9, B_LOAD
        bnez  r2, con_load
        andi  r2, r9, B_EXAM
        bnez  r2, con_exam
        andi  r2, r9, B_DEP
        bnez  r2, con_dep
        andi  r2, r9, B_START
        bnez  r2, con_start
        andi  r2, r9, B_BOOT
        bnez  r2, con_boot
        andi  r2, r9, 0x1800     ; CONT or STEP
        bnez  r2, con_cont
        jmp   con_poll

; The debug card's command (r2): CONT, START or BOOT; anything else is dropped
con_cmd:
        sw    r0, V_CMD(r1)
        li    r3, C_START
        beq   r2, r3, con_start
        li    r3, C_BOOT
        beq   r2, r3, con_boot
        li    r3, 1
        beq   r2, r3, con_cont
        jmp   con_poll

; LOAD ADDR: the address (or register number) from the switches
con_load:
        lw    r2, P_SR(r1)
        sw    r2, V_ADDR(r1)
        sw    r0, V_LAST(r1)
        sw    r2, P_LAMPA(r1)
        andi  r3, r8, 2         ; REG
        slli  r3, r3, 1         ; the REG lamp
        lw    r6, V_MODE(r1)
        or    r3, r3, r6
        sw    r3, P_LAMPS(r1)
        jmp   con_loop

; EXAM: the word or register there; a repeated EXAM steps to the next first
con_exam:
        li    r9, 1
        call  con_where         ; r2: the address or number, r3: the save slot (REG) or 0
        bnez  r3, ce_reg
        lw    r4, 0(r2)         ; (BUSERROR: con_trap)
        jmp   ce_show
ce_reg: lw    r4, 0(r3)
ce_show:
        sw    r4, P_LAMPD(r1)
        li    r5, 1             ; READ
        jmp   con_lamps

; DEP: the switches into the word or register there; a repeated DEP steps first
con_dep:
        li    r9, 2
        call  con_where
        lw    r4, P_SR(r1)
        bnez  r3, cd_reg
        sw    r4, 0(r2)         ; (BUSERROR: con_trap)
        jmp   cd_show
cd_reg: beq   r3, r1, cd_show   ; r0: nothing
        sw    r4, 0(r3)
cd_show:
        sw    r4, P_LAMPD(r1)
        li    r5, 2             ; WRITE
con_lamps:                      ; r5: READ or WRITE; REG from the lever; the mode
        andi  r3, r8, 2
        slli  r3, r3, 1
        or    r5, r5, r3
        lw    r6, V_MODE(r1)
        or    r5, r5, r6
        sw    r5, P_LAMPS(r1)
        jmp   con_loop

; con_where: r9 = this button (1 EXAM, 2 DEP). Steps the address when the last
; button was the same one; r2 = the address (memory: word aligned) or the
; register number, r3 = its save slot (REG; 0 for memory); the ADDRESS lamps.
; A register number past the last: the ERROR lamp, back to the loop.
con_where:
        lw    r2, V_ADDR(r1)
        lw    r4, V_LAST(r1)
        sw    r9, V_LAST(r1)
        andi  r3, r8, 2         ; REG?
        bnez  r3, cw_reg
        srli  r2, r2, 2
        slli  r2, r2, 2
        bne   r4, r9, cw_mem
        addi  r2, r2, 4
cw_mem: sw    r2, V_ADDR(r1)
        sw    r2, P_LAMPA(r1)
        li    r3, 0
        ret
cw_reg: bne   r4, r9, cw_r1
        addi  r2, r2, 1
cw_r1:  sw    r2, V_ADDR(r1)
        sw    r2, P_LAMPA(r1)
        li    r3, NREGS
        bgeu  r2, r3, con_err
        li    r3, 15            ; r15: the program's own, by its S
        bne   r2, r3, cw_slot
        lw    r3, S_STATUS(r1)
        andi  r3, r3, 1
        addi  r2, r3, 22        ; 22 USP, 23 SSP
        slli  r3, r2, 2
        add   r3, r3, r1
        li    r2, 15
        ret
cw_slot:
        slli  r3, r2, 2
        add   r3, r3, r1        ; (r0's slot is the card's first word: r3 = r1)
        ret

; A bus error (or any trap) while examining or depositing: the ERROR lamp.
con_trap:
        li    r1, CONPAGE
        lw    r1, C_AREA(r1)
con_err:
        li    r5, 8             ; ERROR
        andi  r3, r8, 2
        slli  r3, r3, 1
        or    r5, r5, r3
        lw    r6, V_MODE(r1)
        or    r5, r5, r6
        sw    r5, P_LAMPS(r1)
        sw    r0, P_LAMPD(r1)
        sw    r0, V_LAST(r1)
        jmp   con_loop

; START: the loaded address, the registers cleared, supervisor, interrupts off
con_start:
        lw    r2, V_ADDR(r1)
        sw    r2, S_PC(r1)
        li    r3, 4
cs_clr: add   r4, r1, r3
        sw    r0, 0(r4)
        addi  r3, r3, 4
        li    r4, 60
        blt   r3, r4, cs_clr
        li    r2, 1             ; S = 1, IE = 0
        sw    r2, S_STATUS(r1)
        jmp   con_cont

; BOOT: the monitor's b, from a clean start
con_boot:
        la    r2, pboot
        sw    r2, S_PC(r1)
        li    r2, 1
        sw    r2, S_STATUS(r1)  ; (pboot sets its own VBR and stack)

; CONT (and STEP: with HALT up, one instruction runs and the CPU is back here)
con_cont:
        sw    r0, V_STATE(r1)   ; running (the debug card waits for V_COUNT to move)
        sw    r0, P_LAMPS(r1)
        lw    r2, S_STATUS(r1)  ; CS, CIE from the program's S, IE; S stays 1 until CRET
        andi  r3, r2, 0xC
        andi  r4, r2, 3
        slli  r4, r4, 5
        or    r3, r3, r4
        ori   r3, r3, 1
        mtcr  STATUS, r3
        lw    r2, S_PC(r1)
        mtcr  CPC, r2
        lw    r2, 4(r1)
        mtcr  CR1, r2
        lw    r2, S_EPC(r1)
        mtcr  EPC, r2
        lw    r2, S_CAUSE(r1)
        mtcr  CAUSE, r2
        lw    r2, S_BAD(r1)
        mtcr  BADADDR, r2
        lw    r2, S_USP(r1)
        mtcr  USP, r2
        lw    r2, S_VBR(r1)
        mtcr  VBR, r2
        lw    r15, S_SSP(r1)
        lw    r2, 8(r1)
        lw    r3, 12(r1)
        lw    r4, 16(r1)
        lw    r5, 20(r1)
        lw    r6, 24(r1)
        lw    r7, 28(r1)
        lw    r8, 32(r1)
        lw    r9, 36(r1)
        lw    r10, 40(r1)
        lw    r11, 44(r1)
        lw    r12, 48(r1)
        lw    r13, 52(r1)
        lw    r14, 56(r1)
        cret                    ; PC <- CPC, r1 <- CR1, S and IE back
