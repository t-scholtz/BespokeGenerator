
output/source.elf:     file format elf32-littleriscv


Disassembly of section .text:

00000000 <_start>:
   0:	00020117          	auipc	sp,0x20
   4:	00010113          	mv	sp,sp
   8:	0ec00293          	li	t0,236
   c:	0ec00313          	li	t1,236

00000010 <zero_bss_loop>:
  10:	0062d863          	bge	t0,t1,20 <zero_bss_done>
  14:	0002a023          	sw	zero,0(t0)
  18:	00428293          	addi	t0,t0,4
  1c:	ff5ff06f          	j	10 <zero_bss_loop>

00000020 <zero_bss_done>:
  20:	06c000ef          	jal	8c <main>

00000024 <stop>:
  24:	00100073          	ebreak

00000028 <infinite_loop>:
  28:	0000006f          	j	28 <infinite_loop>

0000002c <read>:
  2c:	ff010113          	addi	sp,sp,-16 # 1fff0 <_ebss+0x1ff04>
  30:	00112623          	sw	ra,12(sp)
  34:	00812423          	sw	s0,8(sp)
  38:	01010413          	addi	s0,sp,16
  3c:	0e402783          	lw	a5,228(zero) # e4 <in>
  40:	0007a783          	lw	a5,0(a5)
  44:	00078513          	mv	a0,a5
  48:	00c12083          	lw	ra,12(sp)
  4c:	00812403          	lw	s0,8(sp)
  50:	01010113          	addi	sp,sp,16
  54:	00008067          	ret

00000058 <write>:
  58:	fe010113          	addi	sp,sp,-32
  5c:	00112e23          	sw	ra,28(sp)
  60:	00812c23          	sw	s0,24(sp)
  64:	02010413          	addi	s0,sp,32
  68:	fea42623          	sw	a0,-20(s0)
  6c:	0e802783          	lw	a5,232(zero) # e8 <out>
  70:	fec42703          	lw	a4,-20(s0)
  74:	00e7a023          	sw	a4,0(a5)
  78:	00000013          	nop
  7c:	01c12083          	lw	ra,28(sp)
  80:	01812403          	lw	s0,24(sp)
  84:	02010113          	addi	sp,sp,32
  88:	00008067          	ret

0000008c <main>:
  8c:	fe010113          	addi	sp,sp,-32
  90:	00112e23          	sw	ra,28(sp)
  94:	00812c23          	sw	s0,24(sp)
  98:	02010413          	addi	s0,sp,32
  9c:	00500513          	li	a0,5
  a0:	fb9ff0ef          	jal	58 <write>
  a4:	f89ff0ef          	jal	2c <read>
  a8:	fea42623          	sw	a0,-20(s0)
  ac:	f81ff0ef          	jal	2c <read>
  b0:	fea42423          	sw	a0,-24(s0)
  b4:	fec42703          	lw	a4,-20(s0)
  b8:	fe842783          	lw	a5,-24(s0)
  bc:	02f747b3          	div	a5,a4,a5
  c0:	fef42223          	sw	a5,-28(s0)
  c4:	fe442503          	lw	a0,-28(s0)
  c8:	f91ff0ef          	jal	58 <write>
  cc:	00000793          	li	a5,0
  d0:	00078513          	mv	a0,a5
  d4:	01c12083          	lw	ra,28(sp)
  d8:	01812403          	lw	s0,24(sp)
  dc:	02010113          	addi	sp,sp,32
  e0:	00008067          	ret
