; lock_test.asm -- the bus lock at gate level (D54, D164), for
; generators/sim_lock.py: SWAPs (a locked LOADW, then its STOREW) and plain
; loads (unlocked bus cycles), with a DMA master on slot 0 asking for the bus
; at chosen points. The program itself only has to run to HALT with r1 = 0:
; the word is 0 and every SWAP puts 0 back.

WORD     = 0x00200000

        li    r6, WORD          ; (RAM starts at 0: the word too)
        li    r1, 0             ; the total of what the SWAPs took
        li    r5, 4             ; rounds
loop:   li    r2, 0
        swap  r2, 0(r6)         ; r2 = the word, the word = 0: one bus tenure
        lw    r3, 4(r6)         ; a plain load: an unlocked bus cycle
        add   r1, r1, r2
        addi  r5, r5, -1
        bnez  r5, loop
        halt
