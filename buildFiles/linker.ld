ENTRY(_start)

MEMORY {
  RAM (xrw) : ORIGIN = 0x00000000, LENGTH = 0x20000   /* 128KB RAM */
}

/* Define top of stack as end of RAM */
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

  /* Symbols for startup */
  PROVIDE(_sbss = LOADADDR(.bss));
  PROVIDE(_ebss = ADDR(.bss) + SIZEOF(.bss));
  PROVIDE(_sdata = LOADADDR(.data));
  PROVIDE(_edata = ADDR(.data) + SIZEOF(.data));

  /* Align end */
  . = ALIGN(4);
  PROVIDE(_end = .);
}
