ENTRY(_start)

MEMORY {
  RAM (xrw) : ORIGIN = 0x00000000, LENGTH = 0x20000   /* 128KB RAM */
}

_stack_top = ORIGIN(RAM) + LENGTH(RAM);

SECTIONS {
  /* Place .text at start of RAM */
  .text : {
    *(.text*)
  } > RAM

  /* Read-only data */
  .rodata : {
    *(.rodata*)
  } > RAM

  /* Initialized data section: load at .text end, run in RAM */
  .data : {
    *(.data*)
  } > RAM AT > RAM


  /* Uninitialized data section */
  .bss : {
    *(.bss*)
    *(COMMON)
  } > RAM

  /* Reserve 1KB for the stack at the top of RAM */
  . = ORIGIN(RAM) + LENGTH(RAM) - 0x400;
  _stack_top = .;
  .stack (NOLOAD) : {
    . = . + 0x400;
  } > RAM

  /* Symbols for startup */
  PROVIDE(_sbss = ADDR(.bss));
  PROVIDE(_ebss = ADDR(.bss) + SIZEOF(.bss));
  PROVIDE(_sdata = ADDR(.data));
  PROVIDE(_edata = ADDR(.data) + SIZEOF(.data));

  /* Align end */
  . = ALIGN(4);
  PROVIDE(_end = .);
}
