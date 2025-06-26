    .section .text
    .globl _start
    .option norvc         # Disable compressed instructions if needed

_start:
    auipc sp, 0x1         # Set SP (redundant here, likely placeholder)
    mv    sp, sp

    # Zero out all registers (except x0, sp)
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

    # Zero BSS (assuming _bss_start = 0xf8, _bss_end = 0xf8 — update as needed)
    li    t0, 0xF8        # t0 = _bss_start
    li    t1, 0xF8        # t1 = _bss_end

zero_bss_loop:
    bge   t0, t1, zero_bss_done
    sw    zero, 0(t0)
    addi  t0, t0, 4
    j     zero_bss_loop

zero_bss_done:
    jal   a0, main        # Jump to main (linked as symbol)

infinite_loop:
    j     infinite_loop
