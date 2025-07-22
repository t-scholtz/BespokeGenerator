.section .text
.globl main
.option norvc         # Disable compressed instructions

main:
    la sp, _stack_top     # Set up stack from linker symbol

    # Test 1: All X's pattern (0xFFFFFFFF from MMIO)
    li    t1, 0x0001FFF0    # Load input address into t1
    lw    t0, 0(t1)         # Load all X's into t0 (guaranteed to work)
    
    # Load all X's into each register
    mv    x7, t0
    mv    x8, t0
    mv    x9, t0
    mv    x10, t0
    mv    x11, t0
    mv    x12, t0
    mv    x13, t0
    mv    x14, t0
    mv    x15, t0
    mv    x16, t0
    mv    x17, t0
    mv    x18, t0
    mv    x19, t0
    mv    x20, t0
    mv    x21, t0
    mv    x22, t0
    mv    x23, t0
    mv    x24, t0
    mv    x25, t0
    mv    x26, t0
    mv    x27, t0
    mv    x28, t0
    mv    x29, t0
    mv    x30, t0
    mv    x31, t0

    # Write back - if all X's are written it means register works fully
    li    t1, 0x0001FFF4    # Load output address into t1

    mv    t0, x7
    sw    t0, 0(t1)
    mv    t0, x8
    sw    t0, 0(t1)
    mv    t0, x9
    sw    t0, 0(t1)
    mv    t0, x10
    sw    t0, 0(t1)
    mv    t0, x11
    sw    t0, 0(t1)
    mv    t0, x12
    sw    t0, 0(t1)
    mv    t0, x13
    sw    t0, 0(t1)
    mv    t0, x14
    sw    t0, 0(t1)
    mv    t0, x15
    sw    t0, 0(t1)
    mv    t0, x16
    sw    t0, 0(t1)
    mv    t0, x17
    sw    t0, 0(t1)
    mv    t0, x18
    sw    t0, 0(t1)
    mv    t0, x19
    sw    t0, 0(t1)
    mv    t0, x20
    sw    t0, 0(t1)
    mv    t0, x21
    sw    t0, 0(t1)
    mv    t0, x22
    sw    t0, 0(t1)
    mv    t0, x23
    sw    t0, 0(t1)
    mv    t0, x24
    sw    t0, 0(t1)
    mv    t0, x25
    sw    t0, 0(t1)
    mv    t0, x26
    sw    t0, 0(t1)
    mv    t0, x27
    sw    t0, 0(t1)
    mv    t0, x28
    sw    t0, 0(t1)
    mv    t0, x29
    sw    t0, 0(t1)
    mv    t0, x30
    sw    t0, 0(t1)
    mv    t0, x31
    sw    t0, 0(t1)

   

    #Line break
    li    t0, 0xDEADBEEF    # Completion marker (different from test patterns)
    li    t1, 0x0001FFF4
    sw    t0, 0(t1)

  

    li    t1, 0x0001FFF0    # Load input address into t1
    lw    t0, 0(t1)         # Load all X's into t0 (guaranteed to work)
    not   t0, t0             # if any outputs of not are set to constants, this will identify it
    li    t1, 0x0001FFF4   
    sw    t0, 0(t1)

    li    t1, 0x0001FFF0    # Load input address into t1
    lw    t0, 0(t1)         # Load all X's into t0 (guaranteed to work)
    and   t0, t0,t0           # if any outputs of not are set to constants, this will identify it
    li    t1, 0x0001FFF4   
    sw    t0, 0(t1)

    li    t1, 0x0001FFF0    # Load input address into t1
    lw    t0, 0(t1)         # Load all X's into t0 (guaranteed to work)
    or   t0, t0,t0          # if any outputs of not are set to constants, this will identify it
    li    t1, 0x0001FFF4   
    sw    t0, 0(t1)

    li    t1, 0x0001FFF0    # Load input address into t1
    lw    t0, 0(t1)         # Load all X's into t0 (guaranteed to work)
    xor   t0, t0,t0           # if any outputs of not are set to constants, this will identify it
    li    t1, 0x0001FFF4   
    sw    t0, 0(t1)


    ebreak
