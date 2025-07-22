.section .text
.globl _start

_start:
    la sp, _stack_top     # Set up stack from linker symbol

    # Zero out .bss section
    la    t0, _sbss       # Start of .bss (from linker)
    la    t1, _ebss       # End of .bss (from linker)

zero_bss_loop:            # According to the C standard, these variables must be zero-initialized at runtime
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
