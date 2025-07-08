.section .text
.globl _start
.option norvc         # Disable compressed instructions if needed

_start:
    la sp, _stack_top     # Set up stack from linker symbol

    # Zero out all registers (except x0 and sp)
    li    ra, 0
    li    gp, 0
    li    tp, 0
    li    t0, 0
    li    t1, 0
    li    t2, 0
    li    s0, 0
    li    s1, 0
    li    a0, 0
    li    a1, 0
    li    a2, 0
    li    a3, 0
    li    a4, 0
    li    a5, 0
    li    a6, 0
    li    a7, 0
    li    s2, 0
    li    s3, 0
    li    s4, 0
    li    s5, 0
    li    s6, 0
    li    s7, 0
    li    s8, 0
    li    s9, 0
    li    s10, 0
    li    s11, 0
    li    t3, 0
    li    t4, 0
    li    t5, 0
    li    t6, 0

    # Zero out .bss section
    la    t0, _sbss       # Start of .bss (from linker)
    la    t1, _ebss       # End of .bss (from linker)

zero_bss_loop:
    bge   t0, t1, zero_bss_done
    sw    zero, 0(t0)
    addi  t0, t0, 4
    j     zero_bss_loop

zero_bss_done:
    call main             # Call main

stop:
    ebreak                # Trigger trap (to end simulation or halt debugger)

infinite_loop:
    j infinite_loop       # Safety fallback loop
