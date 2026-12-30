# USB link: for USB devices that emulate a drive

FlashFloppy reads its disk images from a USB drive. That "drive" can also be a
small computer which only behaves like one: for example a touch screen with
Wi-Fi which offers one disk image at a time. This page describes how such a
device can

* show what the Gotek is doing: track, side, reading or writing, errors;
* show and change the settings of FlashFloppy;
* update FlashFloppy without anybody pressing buttons on the Gotek.

The link needs no extra wires, and no USB driver on either side. Everything
goes through a few small files on the emulated drive.

**Ordinary USB drives are not affected.** FlashFloppy looks for two files when a
drive is mounted. If they do not exist then nothing else happens, and nothing is
ever written.

Users can turn all of this off in `FF.CFG`:

    usb-link = no


## 1. Status and settings: `USBLINK.SYS`

### What the device provides

A file `USBLINK.SYS` in the root folder. It must

* be at least 4096 bytes (8 sectors of 512 bytes) in size;
* be stored in one piece, that is, in consecutive clusters;
* begin with the 8 characters `USBLINK2`.

If any of these is not the case then FlashFloppy ignores the file.

| Sector | Written by  | Content                                      |
|--------|-------------|----------------------------------------------|
| 0      | the device  | `USBLINK2`. The rest is reserved: write zeros |
| 1      | FlashFloppy | Status                                       |
| 2 to 7 | FlashFloppy | Settings                                     |

FlashFloppy writes to these sectors directly. It does not change the size, the
date or anything else about the file. The device sees ordinary write commands
for sectors that it knows, and need not understand the filesystem for that.

The device should not store these writes in flash memory: there is at least one
each second.

### Format

Status and settings are text (ASCII), one item per line:

    name = value

Lines end with a single newline character. The text ends with a NUL byte, and
the rest of its last sector is filled with NUL bytes. The text of the settings
continues from one sector to the next, also in the middle of a line.

To remain compatible with later versions, a device must ignore names that it
does not know, and must not rely on the order of lines, or on any one of them
being there.

### Status

FlashFloppy reports its status

* when any of `track`, `side`, `selected`, `writing`, `direct-access`,
  `ejected` or `error` has changed, but no sooner than 50 milliseconds after
  the last report;
* otherwise once each second.

If there is no report for a few seconds then the Gotek is busy with something
else, or has restarted, or is switched off.

| Name            | Value                                                      |
|-----------------|------------------------------------------------------------|
| `report`        | Number of this report. Counts from 1 when FlashFloppy starts |
| `version`       | Version of FlashFloppy                                     |
| `mcu`           | `stm32f105` (also for AT32F415) or `at32f435`: which firmware the Gotek needs |
| `uptime`        | Seconds since FlashFloppy started                          |
| `reset`         | Why it started: `power`, `software` or `other` (reset pin) |
| `track`         | Current track, from 0                                      |
| `side`          | Current side, `0` or `1`                                   |
| `selected`      | `yes` while the host selects the drive                     |
| `writing`       | `yes` while the host writes                                |
| `direct-access` | `yes` while the host uses Direct Access mode (HxC)         |
| `ejected`       | `yes` if the image is ejected on the Gotek                 |
| `error`         | `0`, or the number of the error that the Gotek displays    |
| `settings`      | Number of the report that came with the current settings   |

`selected` and `writing` are samples, taken when the report is made. A short
access can fall between two reports.

After an error FlashFloppy stops until a button is pressed or the USB device is
connected again. The report with the error is the last one until then.

Example:

    report = 42
    version = 3.44
    mcu = stm32f105
    uptime = 40
    reset = power
    track = 0
    side = 1
    selected = yes
    writing = no
    direct-access = no
    ejected = no
    error = 0
    settings = 1

### Settings

These are all options of FlashFloppy with their current values, in the way that
`FF.CFG` has them and in the same order: that is, the text is a valid `FF.CFG`.
See [`examples/FF.CFG`](../examples/FF.CFG) for what they mean.

FlashFloppy writes the settings before its first status report, and again
whenever they have changed. It always writes them completely before the status
report whose `settings` refers to them. So a device should read them when that
number has changed.


## 2. Changing settings: `FF.CFG`

There is no special mechanism. The device offers a file `FF.CFG` and then
disconnects from USB and connects again, as if the drive was pulled out and
plugged in. FlashFloppy reads the file when it mounts the drive. It remembers
the settings in its own flash memory.

* `FF.CFG` should contain **all** options: FlashFloppy applies the file on top of
  its factory defaults, not on top of the current settings. The easiest way is
  to take the reported settings, change some values, and write out all of them.
  Options which the device does not know are then kept too.
* Without an `FF.CFG` the settings remain as they are. A device that does not
  want to change any should not offer the file.
* A change of `display-type`, `oled-font` or `oled-contrast` restarts
  FlashFloppy.


## 3. Updates: `AUTOUPDT.CFG`

An update usually starts with both buttons being held at power-on. Many devices
that emulate a drive are used with a Gotek that has no buttons, or that is
inside of a computer. So a device can offer an update instead.

### What the device provides

Two files in the root folder:

* The update file of the FlashFloppy release, with its usual name, for example
  `flashfloppy-3.45.upd`. There must be no other update file.
* `AUTOUPDT.CFG`, which contains the version in that file, for example `3.45`.
  This must be exactly what the new firmware reports as its version, and at most
  15 characters. White space at the end does not matter.

Then the device disconnects from USB and connects again.

### What happens

1. When the drive is mounted, FlashFloppy compares `AUTOUPDT.CFG` with its own
   version. If they are the same then it continues as usual.
2. Otherwise it restarts into its bootloader. The bootloader finds
   `AUTOUPDT.CFG` as well, and installs the update file without waiting for
   buttons. The USB connection is reset by this. Progress is on the display of
   the Gotek as with any update.
3. The new firmware starts. If its status reports the new version then the
   device should remove both files.

The device should not offer an update while the host uses the drive.

### If something goes wrong

* **There is only one attempt.** If the version is still a different one after
  the update, for example because the content of `AUTOUPDT.CFG` was wrong, then
  FlashFloppy carries on without another try until it is started again. After a
  successful update it takes another one at any time.
* **Loss of power during the update** leaves the bootloader, which is not
  touched, and no valid main firmware. The first word of the firmware is written
  last, so an incomplete one is never started. At the next power-on the
  bootloader looks for `AUTOUPDT.CFG` itself and starts over. A device should
  hence offer the update until it has seen the new version.
* **The update file is damaged:** this is detected before the old firmware is
  erased, which then continues to be used.
* The update with buttons works as before, also with these files present.

This needs a bootloader that knows about `AUTOUPDT.CFG`. An older one
does not tell FlashFloppy at each start that it does, so that FlashFloppy does
not try. (At most it restarts once, without any other effect.) The bootloader is
part of the `.hex` and `.dfu` files, and of the `.upd` file in the folder
`alt/bootloader` of a release.


## Differences between versions

`USBLINK1` was used during development, with a binary format. It was never part
of a release.
