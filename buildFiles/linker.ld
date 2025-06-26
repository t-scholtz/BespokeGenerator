ENTRY(_start)

MEMORY {
  RAM (xrw) : ORIGIN = 0x00000000, LENGTH = 0x1000   /* 4KB RAM */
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

  /* Uninitialized data */
  .bss : {
    *(.bss*)
    *(COMMON)
  } > RAM

  /* Provide symbols for startup code to zero .bss and initialize .data */
  PROVIDE(_sbss = LOADADDR(.bss));
  PROVIDE(_ebss = ADDR(.bss) + SIZEOF(.bss));
  PROVIDE(_sdata = LOADADDR(.data));
  PROVIDE(_edata = ADDR(.data) + SIZEOF(.data));

  /* Align end */
  . = ALIGN(4);
  PROVIDE(_end = .);
}
