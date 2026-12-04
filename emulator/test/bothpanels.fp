# bothpanels.fp -- the panel card and the debug card at once (D156, section 8a):
# the save area is the card's RAM; either side halts the machine, and it runs
# only when both let go.
halt                 # the panel's HALT up at power-on
console
dwait                # the debug card sees it too: the card's RAM
dread 001fef20       # C_AREA: the panel card's window
@DLOAD panel_prog.bin 00100000
dcmd start 00100000  # HALT up: one instruction
dwait
console
dreg 16              # PC = 0x00100004
run                  # the panel lets go, the debug card holds
dhalt
dcmd cont            # one more instruction: -CONREQ is still low
dwait
dreg 16              # PC = 0x00100008
reg
sr 10
press load
press exam           # the panel shows the same PC
drun
press cont           # both let go: it runs
after 300
dhalt
dwait
dreg 1
end
