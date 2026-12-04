# panel.fp -- the front panel test (D156): the panel card worked as by hand.
# A program is deposited word by word, STARTed with HALT up (one instruction),
# examined, continued, halted, changed and continued to its own HALT, which
# brings it back to console mode. run_tests.sh expands @DEPOSIT from the .bin.
halt                 # HALT up at power-on: straight into console mode
console
mem
sr 00100000
press load
@DEPOSIT panel_prog.bin   # sr WORD / press dep, a word at a time
sr 00100000
press load
press exam
press exam
sr 00100000
press load
press start          # HALT still up: one instruction, then console again
console
reg
sr 1
press load
press exam           # r1 = 0
sr 10
press load
press exam           # PC = 0x00100004
run
press cont
after 300
halt
console
sr 1
press load
press exam           # r1
press exam           # r2
sr 10
press load
press exam           # PC
sr 11
press load
press exam           # STATUS
sr 1
press load
sr 000007c0
press dep            # r1 = 0x7C0: 64 to go
mem
sr 04000000
press load
press exam           # nothing there: ERROR
run
press cont
console              # the program's HALT: console mode
reg
sr 1
press load
press exam           # r1 = 2000
press exam           # r2
sr 10
press load
press exam           # PC past the HALT
end
