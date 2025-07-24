
output/source.elf:     file format elf32-littleriscv


Disassembly of section .text:

00000000 <_start>:
   0:	00020117          	auipc	sp,0x20
   4:	00010113          	mv	sp,sp
   8:	0a000293          	li	t0,160
   c:	0a000313          	li	t1,160

00000010 <zero_bss_loop>:
  10:	0062d863          	bge	t0,t1,20 <zero_bss_done>
  14:	0002a023          	sw	zero,0(t0)
  18:	00428293          	addi	t0,t0,4
  1c:	ff5ff06f          	j	10 <zero_bss_loop>

00000020 <zero_bss_done>:
  20:	00c000ef          	jal	2c <main>

00000024 <stop>:
  24:	00100073          	ebreak

00000028 <infinite_loop>:
  28:	0000006f        	j	28 <infinite_loop>

0000002c <main>:
  2c:	fe010113  	addi	sp,sp,-32 
  30:	00112e23  	sw	ra,28(sp)
  34:	00812c23  	sw	s0,24(sp)
  38:	02010413  	addi	s0,sp,32
     # Load in 0xXXXXXXXX
  3c:	09802783  	lw	a5,152(zero) 
  40:	0007a783  	lw	a5,0(a5)
    # ADD a + a (gets converted into this)
  64:	00171713  	slli	a5,a5,0x1 
    # Load in 0x0000000X
  3c:	09802783  	lw	a5,152(zero)
  40:	0007a783  	lw	a5,0(a5)
    # MUL a x a
  78:	02f787b3  	mul	a5,a5,a5
  88:	01c12083  	lw	ra,28(sp)
  8c:	01812403  	lw	s0,24(sp)
  90:	02010113  	addi	sp,sp,32
  94:	00008067  	ret
