/*
 * fpec_generic.c
 * 
 * Respond to drive select while Flash is programmed or erased.
 * Included by the FPEC driver of each MCU.
 * 
 * The CPU stalls on any access to Flash while Flash is programmed (~50us per
 * halfword) or erased (~20ms). Usually that is the fetch of the next
 * instruction or, for an interrupt, of its vector. A host that selects our
 * drive in that time would not see our outputs: For example an Amiga would
 * read a wrong drive ID, and then not use the drive until it is reset.
 * 
 * Hence we wait in SRAM, and allow only the drive-select interrupt, whose
 * handler is in SRAM already, by means of a vector table in SRAM.
 * 
 * This is free and unencumbered software released into the public domain.
 * See the file COPYING for more details, or visit <http://unlicense.org>.
 */

#define __ramfunc __attribute__((section(".ramfuncs"))) noinline

#if (TARGET == TARGET_shugart) || (TARGET == TARGET_apple2)

/* System exceptions, and IRQs 0-15: Drive select is IRQ 6. VTOR ignores the
 * low 7 bits of the address. */
static uint32_t sram_vectors[32] aligned(128);

static void flash_busy_init(void)
{
    memcpy(sram_vectors, vector_table, sizeof(sram_vectors));
}

static always_inline uint32_t flash_busy_begin(void)
{
    uint32_t oldpri = IRQ_save(FLOPPY_IRQ_SEL_PRI + 1);
    scb->vtor = (uint32_t)(unsigned long)sram_vectors;
    cpu_sync();
    return oldpri;
}

static always_inline void flash_busy_end(uint32_t oldpri)
{
    scb->vtor = (uint32_t)(unsigned long)vector_table;
    cpu_sync();
    IRQ_restore(oldpri);
}

#else

/* Nothing here has to respond in time. */
static void flash_busy_init(void) {}
static always_inline uint32_t flash_busy_begin(void) { return 0; }
static always_inline void flash_busy_end(uint32_t oldpri) {}

#endif

/*
 * Local variables:
 * mode: C
 * c-file-style: "Linux"
 * c-basic-offset: 4
 * tab-width: 4
 * indent-tabs-mode: nil
 * End:
 */
