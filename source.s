.section .data
ptr:
    .word 0x00020000
.section .text
.global _start
_start:
    auipc   sp, 0x1
    mv      sp, sp
    li      ra, 0
    li      gp, 0
    li      tp, 0
    li      t0, 0
    li      t1, 0
    li      t2, 0
    li      s0, 0
    li      s1, 0
    li      a0, 0
    li      a1, 0
    li      a2, 0
    li      a3, 0
    li      a4, 0
    li      a5, 0
    li      a6, 0
    li      a7, 0
    li      s2, 0
    li      s3, 0
    li      s4, 0
    li      s5, 0
    li      s6, 0
    li      s7, 0
    li      s8, 0
    li      s9, 0
    li      s10, 0
    li      s11, 0
    li      t3, 0
    li      t4, 0
    li      t5, 0
    li      t6, 0

    li      t0, 248
    li      t1, 248

zero_bss_loop:
    bge     t0, t1, zero_bss_done
    sw      zero, 0(t0)
    addi    t0, t0, 4
    j       zero_bss_loop

zero_bss_done:
    jal     ra, main

infinite_loop:
    j       infinite_loop

main:

addi	sp,sp,-32 # fe0 <_ebss+0xee8>
sw	ra,28(sp)
sw	s0,24(sp)
addi	s0,sp,32
li	a5,5
sw	a5,-20(s0)
li	a5,6
sw	a5,-24(s0)
lw	a4,-20(s0)
lw	a5,-24(s0)
add	a5,a4,a5
sw	a5,-28(s0)
la	a4, ptr
lw	a5, 0(a4)
lw	a4,-28(s0)
sw	a4,0(a5)
lw	a5,-28(s0)
mv	a0,a5
lw	ra,28(sp)
lw	s0,24(sp)
addi	sp,sp,32
ret
