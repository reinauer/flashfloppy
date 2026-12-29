/*
 * usb_link.c
 * 
 * Report our status and settings to an attached USB device which emulates a
 * drive, so that it can show them. See option usb-link in FF.CFG.
 * 
 * The device asks for this by placing LINK_FILE in the root folder. The file
 * is one cluster in size, at least two sectors, and hence contiguous:
 *  Sector 0: Written by the device. Begins with LINK_MAGIC.
 *  Sector 1: Written by us. See struct link_status.
 * We write to sector 1 directly, bypassing the filesystem, whenever something
 * has changed. The device sees the sector write.
 * 
 * This is free and unencumbered software released into the public domain.
 * See the file COPYING for more details, or visit <http://unlicense.org>.
 */

#define LINK_FILE "USBLINK.SYS"
#define LINK_MAGIC "USBLINK1"
#define LINK_STATUS_MAGIC "USBSTAT1"

struct packed link_status {
    char magic[8]; /* LINK_STATUS_MAGIC */
    uint32_t seq;
    uint8_t cyl, side;
#define LINKF_selected (1u<<0) /* drive is selected by the host */
#define LINKF_writing  (1u<<1)
#define LINKF_da_mode  (1u<<2) /* Direct Access mode */
#define LINKF_ejected  (1u<<3)
    uint8_t flags;
    uint8_t error; /* FRESULT. We are stopped if this is non-zero. */
    char fw_ver[16];
    uint8_t mcu, board_id, display_type, target;
    /* Begins with its own version and size. */
    struct ff_cfg cfg;
};

/* 0 if there is no device, else its sector which we write to. */
static LBA_t link_lba;
static uint32_t link_seq;
static time_t link_time;
static uint8_t link_prev[4];

/* Call this when a volume is mounted. May be cancelled on disk error. */
void link_init(FATFS *fatfs, FIL *fp)
{
    char magic[8];

    link_lba = 0;
    if ((F_try_open(fp, LINK_FILE, FA_READ) != FR_OK) || (fatfs->csize < 2))
        return;
    F_read(fp, magic, sizeof(magic), NULL);
    if (!memcmp(magic, LINK_MAGIC, sizeof(magic))
        && (f_size(fp) >= 1024) && (fp->obj.sclust >= 2)) {
        link_lba = fatfs->database + 1
            + (LBA_t)fatfs->csize * (fp->obj.sclust - 2);
        link_time = time_now() - time_ms(2000);
        printk("USB link at %u\n", link_lba);
    }
    F_close(fp);
}

/* Call this often, whenever a volume is mounted. Reports changes at most every
 * 50ms, so as not to get in the way of floppy data. */
void link_update(bool_t ejected, uint8_t error)
{
    static uint32_t buf[512/4];
    struct link_status *s = (struct link_status *)buf;
    struct track_info ti = { 0 };
    uint8_t now[4];
    int32_t elapsed;

    BUILD_BUG_ON(sizeof(*s) > sizeof(buf));

    if (!link_lba || !ff_cfg.usb_link)
        return;

    elapsed = time_since(link_time);
    if ((elapsed < time_ms(50)) && !error)
        return;

    if (!ejected && !error)
        floppy_get_track(&ti);
    now[0] = ti.cyl;
    now[1] = ti.side;
    now[2] = (ti.sel ? LINKF_selected : 0)
        | (ti.writing ? LINKF_writing : 0)
        | (ti.in_da_mode ? LINKF_da_mode : 0)
        | (ejected ? LINKF_ejected : 0);
    now[3] = error;
    if ((elapsed < time_ms(1000)) && !memcmp(now, link_prev, sizeof(now)))
        return;

    memset(buf, 0, sizeof(buf));
    memcpy(s->magic, LINK_STATUS_MAGIC, sizeof(s->magic));
    s->seq = ++link_seq;
    s->cyl = now[0];
    s->side = now[1];
    s->flags = now[2];
    s->error = now[3];
    snprintf(s->fw_ver, sizeof(s->fw_ver), "%s", fw_ver);
    s->mcu = MCU;
    s->board_id = board_id;
    s->display_type = display_type;
    s->target = TARGET;
    s->cfg = ff_cfg;

    /* On error the link is off until the next mount. */
    if (disk_write(0, (BYTE *)buf, link_lba, 1) != RES_OK)
        link_lba = 0;

    memcpy(link_prev, now, sizeof(now));
    link_time = time_now();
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
