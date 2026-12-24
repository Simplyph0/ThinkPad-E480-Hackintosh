# ThinkPad E480 Hackintosh (OpenCore, macOS Sequoia)

An OpenCore setup for the **Lenovo ThinkPad E480**, with Wi-Fi and Bluetooth working on the
factory **Realtek RTL8822BE** card, and the built-in **SD card reader** working too.

Tested on one laptop with **macOS Sequoia 15.8.5** and **OpenCore 1.0.8**.

> This repo has no ready-made EFI folder. A small script downloads the drivers from their authors,
> checks them, and builds one **with your own serial numbers**. Sharing serials causes Apple account problems.

New to this? Read the [Dortania OpenCore Install Guide](https://dortania.github.io/OpenCore-Install-Guide/)
first. It explains what each part does. This page only covers what is specific to the E480.

## Tested hardware

| Part | This laptop |
|---|---|
| Model | ThinkPad E480, type 20KN, BIOS R0PET73W 1.50 |
| CPU / graphics | Core i5-8250U, Intel UHD 620 |
| Memory / SSD | 16 GB, Toshiba KBG30ZMT128G 128 GB NVMe |
| Audio | Conexant CX20753/4 |
| Ethernet | Realtek RTL8111 |
| Wi-Fi / Bluetooth | Realtek RTL8822BE (`10ec:b822` / `0bda:b023`) |
| SD card reader | O2 Micro (`1217:8621`) |
| Touchpad / TrackPoint | Synaptics over SMBus / Elan |
| Mac model used | `MacBookPro15,4` |

Different parts need changes:

- **Radeon RX 550 models:** not covered. The Radeon has to be turned off for macOS.
- **Intel Wi-Fi card:** the wireless drivers here are for Realtek only. See [OpenIntelWireless](https://openintelwireless.github.io/).
- **Other CPUs:** check the graphics settings against Dortania's [laptop guide](https://dortania.github.io/OpenCore-Install-Guide/config-laptop.plist/kaby-lake.html).

## What works

| Part | Status |
|---|---|
| Graphics acceleration | Works (Metal) |
| Ethernet | Works, 1 Gb |
| Wi-Fi | Works on 5 GHz, about 93 Mbps down and 68 up in one test. Experimental driver |
| Bluetooth | Works, headset tested. Needs the chip ID fix that `build.py` applies |
| Touchpad | Works, including two-finger scrolling and right-click |
| Battery status | Works |
| Boot menu | OpenCore's graphical menu with icons (OpenCanopy, Golden Gate theme) |
| Sleep | Works by closing the lid. Wi-Fi, Bluetooth and the card reader still work after waking (one short test) |
| System Integrity Protection | Stays fully on |
| Speakers, microphone, camera, brightness keys | Work |
| HDMI, headphone jack | Set up, but not confirmed |
| SD card reader | Works, about 19 MB/s read and 10 MB/s write with one 16 GB card. Cards can be removed and reinserted. See the [patch details](#sd-card-reader) |
| Fingerprint reader | Not tested, assume it does not work |

**macOS versions:** only Sequoia is tested. The wireless drivers are limited to 15.2 and later 15.x versions.
macOS 26 Tahoe dropped this Mac model, so do not upgrade to it with this setup.

## Setup guide

You need Python 3.8 or newer, a USB stick of at least 2 GB (it gets erased), and an **Ethernet cable**.
Wi-Fi is not available during installation. **Back up the laptop first.**

### 1. BIOS (press F1 at the Lenovo logo)

- Security > Secure Boot: **Disabled**
- Security > Intel SGX: **Disabled**
- Startup > UEFI/Legacy Boot: **UEFI Only**
- Config > Storage > Controller Mode: **AHCI**, if shown

### 2. Build the installer EFI

```bash
git clone https://github.com/Simplyph0/ThinkPad-E480-Hackintosh.git
cd ThinkPad-E480-Hackintosh
python3 build.py --install --mac 12:34:56:78:9a:bc
```

Replace the example with your laptop's Ethernet address, or leave out `--mac` for a random one.
The result is `build/install/EFI`.

Look up the serial from `build/serials.json` at [checkcoverage.apple.com](https://checkcoverage.apple.com).
You want it to be **not valid**. If it shows a real Mac, rebuild with `--new-serial`.

### 3. Make the USB stick

1. Format the stick as **FAT32** with a **GUID** partition map.
2. Download Apple's Sequoia recovery (about 700-900 MB):

   ```bash
   python3 build/downloads/OpenCore/Utilities/macrecovery/macrecovery.py -b Mac-7BA5B2D9E42DDD94 -m 00000000000000000 download
   ```

3. Copy `build/install/EFI` and `com.apple.recovery.boot` to the top level of the stick.
4. If you copied from a Mac, delete the hidden `._*` files, above all
   `com.apple.recovery.boot/._BaseSystem.dmg`. OpenCore can try to open that instead of the real installer.

More detail for each operating system: [Dortania, Creating the USB](https://dortania.github.io/OpenCore-Install-Guide/installer-guide/).

### 4. Install macOS

1. Plug in Ethernet and the stick. Press **F12** at the Lenovo logo and choose the stick.
2. In the OpenCore menu, choose the entry ending in **`(dmg)`**. Press Space if it is missing.
3. In Disk Utility, choose View > Show All Devices, then erase the target SSD as **APFS** with a **GUID**
   partition map. **This deletes everything on that drive**, so check its name and size.
4. Install. The laptop restarts several times; choose the macOS installer entry each time, then your disk.
   Long pauses are normal.

### 5. Turn on Wi-Fi and Bluetooth

1. Build the daily version. It keeps the same serial numbers:

   ```bash
   python3 build.py
   ```

2. On the stick, rename `EFI` to `EFI-install`, then copy `build/daily/EFI` onto it.
3. **Shut down** fully, start from the stick again, and test everything, including sleep.

### 6. Start without the stick

Once the stick version works, copy its `EFI` folder to the SSD's EFI partition. Follow
[Dortania, Moving OpenCore to the hard drive](https://dortania.github.io/OpenCore-Post-Install/universal/oc2hdd.html).
Keep the stick as a rescue drive.

## Things specific to this laptop

- **`SecureBootModel` is `Disabled`.** With `Default`, the Sequoia installer kept looping on this laptop.
- **Bluetooth chip ID.** RealtekBluetoothFirmware 1.0.1 does not list `0bda:b023`, so it loads but never attaches.
  `build.py` adds it.
- **SD card reader** needs a small patch, explained [below](#sd-card-reader).
- **AMFIPass** is needed by the Wi-Fi driver. It loosens macOS app-signature checks. To avoid it, stay on the
  `--install` build and use Ethernet.
- **No fake EC patch.** The real controller is already named `EC`, so adding one would clash.
- **USB map** (`kexts/UTBMap.kext`) is made for the E480's ports. Bluetooth is on HS05, marked internal.
- **SIP value is reset at startup**, because an old value stored in the laptop had left SIP partly off.

### SD card reader

The O2 Micro `1217:8621` has no macOS driver of its own. The daily config makes Apple's `AppleSDXC` run it, with no extra kext:

1. **DeviceProperties** on `PciRoot(0x0)/Pci(0x1d,0x3)/Pci(0x0,0x0)` set `compatible` and `IOName` to `pci14e4,16bc`,
   a reader Apple supports.
2. **A 12-byte kernel patch** for `com.apple.driver.AppleSDXC`. The reader says it supports SD host version 4, so the driver
   checks for UHS-II errors at register `0xC4`. This chip returns an unrelated value there, and the driver treats it as a
   constant error. The patch makes the driver use version 3, which skips UHS-II.

   ```text
   Find:    E84935FFFF 668983DC010000
   Replace: 6A02586690 668983DC010000
   ```

The patch was made for macOS **15.8.5 (24H350)**. It is applied in memory and does not change macOS. If an update changes the driver,
the patch may stop matching and the reader will stop working until the patch is redone. Keep backups of anything important on a card.

The same approach may help other laptops with this reader, but the PCI path will differ.

## Troubleshooting

| Problem | Try |
|---|---|
| Need to see startup text | Hold Cmd+V (Windows key + V) at the OpenCore menu, or use the `--install` build |
| Recovery or tools missing from the menu | Press Space |
| Menu disappears too fast | It waits 3 seconds. Press an arrow key to stop the countdown, or raise `Misc > Boot > Timeout` |
| Prefer the plain text menu | Set `Misc > Boot > PickerMode` to `Builtin` |
| Stuck early in startup | Reset NVRAM from the OpenCore menu |
| Black screen when graphics load | Add `-igfxblt` to `boot-args`; `-igfxvesa` gets you in without acceleration |
| Bluetooth switch looks on but finds nothing | In System Information > Bluetooth, the chipset should not be `BCM_4350C2`. Shut down fully and start again |
| SD card stops showing up after a macOS update | The [patch](#sd-card-reader) probably no longer matches |
| Crash after adding wireless | Start with the `--install` build |

For anything else, see [Dortania's troubleshooting guide](https://dortania.github.io/OpenCore-Install-Guide/troubleshooting/troubleshooting.html).
For iMessage and FaceTime, see [Fixing iServices](https://dortania.github.io/OpenCore-Post-Install/universal/iservices.html).

## What is in this repo

| Path | Contents |
|---|---|
| `build.py` | Downloads, checks and assembles the EFI |
| `config/config.plist` | Daily config, with placeholder serials |
| `config/config-install.plist` | Installer config: startup text on, no wireless or SD card reader |
| `config/menu-files.txt` | List of menu icons and fonts that `build.py` downloads |
| `acpi/` | Firmware patches, as source and compiled |
| `kexts/UTBMap.kext` | USB port map |

**Never upload your built EFI folder or `build/serials.json`.** Both contain your serial numbers.

## Credits

- [Dortania](https://dortania.github.io/) for the guides, and OpenCore Legacy Patcher for hosting AMFIPass
- [Acidanthera](https://github.com/acidanthera) for OpenCore and its menu icons, Lilu, VirtualSMC, WhateverGreen, AppleALC, NVMeFix, BrightnessKeys, VoodooPS2 and BlueToolFixup
- [AirportRTW](https://github.com/souissiak1-maker/AirportRTW) and [RealtekBluetoothFirmware](https://github.com/Nguyen12345tt/RealtekBluetoothFirmware) for Realtek wireless
- [VoodooRMI](https://github.com/VoodooSMBus/VoodooRMI), [ECEnabler](https://github.com/averycblack/ECEnabler), [USBToolBox](https://github.com/USBToolBox/kext) and [Mieze's RTL8111 driver](https://github.com/Mieze/RTL8111_driver_for_OS_X)
- [A485-Hackintosh](https://github.com/Rembosss/A485-Hackintosh), whose working Bluetooth pointed to the chip ID fix

Not affiliated with Lenovo or Apple. Apple's licence only allows macOS on Apple hardware. Use at your own risk.
