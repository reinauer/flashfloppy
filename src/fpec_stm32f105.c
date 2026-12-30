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

/* The CPU stalls on any access to Flash while Flash is programmed (~50us) or 
 * erased (~20ms), and cannot take interrupts meanwhile. A host which selects
 * our drive in that time would not see our outputs. For example an Amiga could
 * read a wrong drive ID, and then not use the drive until it is reset. 
 * Hence we wait in SRAM, and respond to drive selects from there. */
#define __ramfunc __attribute__((section(".ramfuncs"))) noinline

#if (TARGET == TARGET_shugart) || (TARGET == TARGET_apple2)
/* IRQ 6 = EXTI0 = drive select. Its handler is in SRAM. */
void IRQ_6(void);
static always_inline void fpec_poll(void)
{
    if (exti->pr & exti->imr & m(0)) {
        IRQ_6();
        IRQx_clear_pending(6);
    }
}
#else
#define fpec_poll() ((void)0)
#endif

static __ramfunc void fpec_wait_and_clear(void)
{
    while (flash->sr & FLASH_SR_BSY)
        fpec_poll();
    flash->sr = FLASH_SR_EOP | FLASH_SR_WRPRTERR | FLASH_SR_PGERR;
    flash->cr = 0;
}

void fpec_init(void)
{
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
    uint32_t oldpri = IRQ_save(FLOPPY_IRQ_SEL_PRI);
    fpec_wait_and_clear();
    flash->cr |= FLASH_CR_PER;
    flash->ar = flash_address;
    flash->cr |= FLASH_CR_STRT;
    fpec_wait_and_clear();
    IRQ_restore(oldpri);
}

__ramfunc void fpec_write(const void *data, unsigned int size, uint32_t flash_address)
{
    uint16_t *_f = (uint16_t *)flash_address;
    const uint16_t *_d = data;
    uint16_t x;
    uint32_t oldpri;

    fpec_wait_and_clear();
    for (; size != 0; size -= 2) {
        x = *_d++; /* may be in Flash */
        oldpri = IRQ_save(FLOPPY_IRQ_SEL_PRI);
        flash->cr |= FLASH_CR_PG;
        *_f++ = x;
        fpec_wait_and_clear();
        IRQ_restore(oldpri);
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
