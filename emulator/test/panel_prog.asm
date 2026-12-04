; panel_prog.asm -- the front panel test's program (D156): deposited at
; 0x0010_0000 by the panel's DEP, then STARTed, stepped, halted, continued.
; It counts r1 to 2000, r2 by 3, then executes HALT (into console mode).
start:  li    r1, 0
        li    r2, 0
loop:   addi  r1, r1, 1
        addi  r2, r2, 3
        li    r3, 2000
        blt   r1, r3, loop
        halt
