/*
 * fpec_stm32f105.c
 * 
 * STM32F10x Flash Memory Program/Erase Controller (FPEC).
 * 
 * Written & released by Keir Fraser <keir.xen@gmail.com>
 * 
 * This is free and unencumbered software released into the public domain.
 * See the file COPYING for more details, or visit <http://unlicense.org>.
 */

/* The CPU stalls on any access to Flash while Flash is programmed (~50us per
 * halfword) or erased (~20ms). Usually that is the fetch of the next
 * instruction or, for an interrupt, of its vector. A host that selects our
 * drive in that time would not see our outputs: For example an Amiga would
 * read a wrong drive ID, and then not use the drive until it is reset.
 * 
 * Hence we wait in SRAM, and allow only the drive-select interrupt, whose
 * handler is in SRAM already, by means of a vector table in SRAM.
 * 
 * AT32F435 does not need this: Its zero-wait Flash is backed by SRAM, and the
 * CPU executes from there while Flash is erased. */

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

static __ramfunc void fpec_wait_and_clear(void)
{
    while (flash->sr & FLASH_SR_BSY)
        continue;
    flash->sr = FLASH_SR_EOP | FLASH_SR_WRPRTERR | FLASH_SR_PGERR;
    flash->cr = 0;
}

void fpec_init(void)
{
    flash_busy_init();

    /* Erases and writes require the HSI oscillator. */
    rcc->cr |= RCC_CR_HSION;
    while (!(rcc->cr & RCC_CR_HSIRDY))
        cpu_relax();

    /* Unlock the FPEC. */
    if (flash->cr & FLASH_CR_LOCK) {
        flash->keyr = 0x45670123;
        flash->keyr = 0xcdef89ab;
    }

    fpec_wait_and_clear();
}

__ramfunc void fpec_page_erase(uint32_t flash_address)
{
    uint32_t oldpri;
    fpec_wait_and_clear();
    flash->cr |= FLASH_CR_PER;
    flash->ar = flash_address;
    oldpri = flash_busy_begin();
    flash->cr |= FLASH_CR_STRT;
    fpec_wait_and_clear();
    flash_busy_end(oldpri);
}

__ramfunc void fpec_write(const void *data, unsigned int size, uint32_t flash_address)
{
    uint16_t *_f = (uint16_t *)flash_address;
    const uint16_t *_d = data;
    uint16_t x;
    uint32_t oldpri;

    fpec_wait_and_clear();
    for (; size != 0; size -= 2) {
        flash->cr |= FLASH_CR_PG;
        x = *_d++; /* may be in Flash */
        oldpri = flash_busy_begin();
        *_f++ = x;
        fpec_wait_and_clear();
        flash_busy_end(oldpri);
   }
}

/*
 * Local variables:
 * mode: C
 * c-file-style: "Linux"
 * c-basic-offset: 4
 * tab-width: 4
 * indent-tabs-mode: nil
 * End:
 */
