# softpanel.fp -- the debug card as a software panel (D156, section 8a), no
# panel card in (-DP). The debug card holds -CONREQ low from power-on, loads
# a program by DMA, STARTs it (one instruction: -CONREQ still low), reads the
# registers from the save area at CONPAGE, lets it run, halts it, changes r1,
# and with -PANELIN low lets it run to its own HALT, which enters console mode.
# run_tests.sh expands @DLOAD from the .bin.
dhalt
dwait                # the console, at power-on
dread 001fef20       # C_AREA: CONPAGE itself
@DLOAD panel_prog.bin 00100000
dread 00100000
dread 00100018
dcmd start 00100000  # -CONREQ low: one instruction
dwait
dreg 1               # r1 = 0
dreg 16              # PC = 0x00100004
dreg 17              # STATUS: S
drun
dcmd cont
after 300
dhalt
dwait
dreg 1
dreg 2
dreg 16
dsetreg 1 000007c0   # 64 to go
dpanelin             # a HALT into console mode now
drun
dcmd cont
dwait                # the program's HALT
dreg 1               # 2000
dreg 2               # 6000
dreg 16              # past the HALT
dread 04000000       # nothing there
end
