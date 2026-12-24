#!/usr/bin/env python3
"""Build a ready-to-use OpenCore EFI folder for the ThinkPad E480.

  python3 build.py --install    EFI for the installer USB stick (startup text on, no wireless)
  python3 build.py              EFI for daily use (Wi-Fi, Bluetooth, quiet startup, icon menu)

Downloads pinned releases from their authors, checks each SHA-256, and gives you your own serial numbers.
Serials are kept in build/serials.json, so both builds use the same ones. Never publish that file or the EFI.
Needs Python 3.8+ and nothing else. Runs on macOS, Linux and Windows.
"""
from concurrent.futures import ThreadPoolExecutor
import argparse, hashlib, json, os, platform, plistlib, re, shutil, subprocess, sys, urllib.request, uuid, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BUILD, CACHE = ROOT / "build", ROOT / "build/downloads"
SERIALS = BUILD / "serials.json"
MODEL = "MacBookPro15,4"
GH = "https://github.com/"
OCLP = "https://raw.githubusercontent.com/dortania/OpenCore-Legacy-Patcher/76516394fddb7ce4526ccbcc5b806795c30e9a89/"

# name: (url, sha256, {kext in the EFI: path inside the zip})
PACKAGES = {
    "OpenCore": (GH + "acidanthera/OpenCorePkg/releases/download/1.0.8/OpenCore-1.0.8-RELEASE.zip",
        "2011e8b7216ecb2645d97ea710df965947edd406846e92050b9bc4190be6d27b", {}),
    "Lilu": (GH + "acidanthera/Lilu/releases/download/1.7.2/Lilu-1.7.2-RELEASE.zip",
        "53967d7dcfaab01023a33df2e969a89522f13d6654a6a56ac4711b62dabf3ab8", {"Lilu.kext": "Lilu.kext"}),
    "VirtualSMC": (GH + "acidanthera/VirtualSMC/releases/download/1.3.8/VirtualSMC-1.3.8-RELEASE.zip",
        "2e29a8aaf91b4eb0bcdf5913ed17e70f5cf76531122acd4132eff7813a54de8b",
        {k: "Kexts/" + k for k in ("VirtualSMC.kext", "SMCProcessor.kext", "SMCBatteryManager.kext")}),
    "ECEnabler": (GH + "averycblack/ECEnabler/releases/download/1.0.6/ECEnabler-1.0.6-RELEASE.zip",
        "e21149519856308c6c4c06e0917aef9e3423ff3e23b6ea77989099f4f2cf0f0a", {"ECEnabler.kext": "ECEnabler.kext"}),
    "WhateverGreen": (GH + "acidanthera/WhateverGreen/releases/download/1.7.1/WhateverGreen-1.7.1-RELEASE.zip",
        "1bfdd2d40290ecce237606db121cbc01d7041179f03394bd59660a2ed52e5c95", {"WhateverGreen.kext": "WhateverGreen.kext"}),
    "AppleALC": (GH + "acidanthera/AppleALC/releases/download/1.9.8/AppleALC-1.9.8-RELEASE.zip",
        "d4d36cd2da7863cf7cbfcb0892d45c08457f4f4ddd065a073dd010e46bd63bcb", {"AppleALC.kext": "AppleALC.kext"}),
    "RealtekRTL8111": (GH + "Mieze/RTL8111_driver_for_OS_X/releases/download/v3.0.0/RealtekRTL8111-V3.0.0.zip",
        "a0f2e64ac3c76e2d416ff88f35a197ce229e74ea78e968631a736a43b4d8231c",
        {"RealtekRTL8111.kext": "RealtekRTL8111-V3.0.0/Release/RealtekRTL8111.kext"}),
    "NVMeFix": (GH + "acidanthera/NVMeFix/releases/download/1.1.3/NVMeFix-1.1.3-RELEASE.zip",
        "e1d5657ab7ac31f69771708f7b80bf218ab9aa0b8e4c4fe6ff943983037e3dfb", {"NVMeFix.kext": "NVMeFix.kext"}),
    "BrightnessKeys": (GH + "acidanthera/BrightnessKeys/releases/download/1.0.3/BrightnessKeys-1.0.3-RELEASE.zip",
        "c9a80f6275e39c18886087a70ba0fe615ce45f83b7afa254b74335f7a92b8544", {"BrightnessKeys.kext": "BrightnessKeys.kext"}),
    "VoodooPS2": (GH + "acidanthera/VoodooPS2/releases/download/2.3.7/VoodooPS2Controller-2.3.7-RELEASE.zip",
        "d5483298736ba4b3b82c7203d9a46968c668fb7af732b8b22c2096deb0acf83f", {"VoodooPS2Controller.kext": "VoodooPS2Controller.kext"}),
    "VoodooRMI": (GH + "VoodooSMBus/VoodooRMI/releases/download/1.4.3/VoodooRMI-1.4.3-RELEASE.zip",
        "8c55d92b5cb23423e332d60f4d3d1e33efaf697c8afaa8441a7f305af3e367f9",
        {"VoodooRMI.kext": "VoodooRMI.kext", "VoodooSMBus.kext": "VoodooSMBus.kext"}),
    "USBToolBox": (GH + "USBToolBox/kext/releases/download/1.2.0/USBToolBox-1.2.0-RELEASE.zip",
        "c315a3a5acfd496dd97d0d19b4fbd1d487103d2fd541c5651583d4c9cebcfe07", {"USBToolBox.kext": "USBToolBox.kext"}),
    # Wireless, daily build only
    "AMFIPass": (OCLP + "payloads/Kexts/Acidanthera/AMFIPass-v1.4.1-RELEASE.zip",
        "07b266145906db41f4b13a7938fbb173ea28888cc1fa65f84417f8820adc961e", {"AMFIPass.kext": "AMFIPass.kext"}),
    "AirportRTW": (GH + "souissiak1-maker/AirportRTW/releases/download/V2.3.3/AirportRTW-Sequoia-Release.zip",
        "c34945ff6558bfa226be5398a4e97b8677e4280a9351b65fbcebc355f1521099", {"AirportRTW.kext": "AirportRTW.kext"}),
    "RealtekBluetoothFirmware": (GH + "Nguyen12345tt/RealtekBluetoothFirmware/releases/download/1.0.1/RealtekBluetoothFirmware-1.0.1-RELEASE.zip",
        "0247553da38c2f1d19dc1d5106a4314b0e2c3d0f93b1d08f3533d85d9a7ec713",
        {"RealtekBluetoothFirmware.kext": "RealtekBluetoothFirmware.kext"}),
    "BrcmPatchRAM": (GH + "acidanthera/BrcmPatchRAM/releases/download/2.7.2/BrcmPatchRAM-2.7.2-RELEASE.zip",
        "e1c1c55347526d031a8ae2fdd1f52efa3019161e497fb38e1cfa809752f8af21", {"BlueToolFixup.kext": "BlueToolFixup.kext"}),
}


def fetch(name):
    """Download, check and unpack one package; return its folder."""
    url, sha, _ = PACKAGES[name]
    z, out = CACHE / f"{name}.zip", CACHE / name
    if not z.exists() or hashlib.sha256(z.read_bytes()).hexdigest() != sha:
        print("Downloading", name)
        with urllib.request.urlopen(url, timeout=120) as r:
            data = r.read()
        got = hashlib.sha256(data).hexdigest()
        if got != sha:
            sys.exit(f"STOPPED: {name} does not match its expected SHA-256.\n  expected {sha}\n  got      {got}")
        z.write_bytes(data)
    if out.exists():
        shutil.rmtree(out)
    with zipfile.ZipFile(z) as f:
        f.extractall(out)
    return out


def menu_files(dest):
    """Download the boot menu's icons, fonts and labels, checking each against its git hash."""
    commit, *rows = [l for l in (ROOT / "config/menu-files.txt").read_text().splitlines() if not l.startswith("#")]

    def get(row):
        sha, path = row.split(" ", 1)
        good = lambda b: hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest() == sha
        saved = CACHE / "OcBinaryData" / path
        if not saved.exists() or not good(saved.read_bytes()):
            with urllib.request.urlopen(f"https://raw.githubusercontent.com/acidanthera/OcBinaryData/{commit}/{path}", timeout=60) as r:
                data = r.read()
            if not good(data):
                raise SystemExit(f"STOPPED: {path} does not match its expected hash.")
            saved.parent.mkdir(parents=True, exist_ok=True)
            saved.write_bytes(data)
        out = dest / path
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(saved, out)

    print("Adding menu icons")
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(get, rows))


def serials(oc, mac, new):
    s = json.loads(SERIALS.read_text()) if SERIALS.exists() and not new else None
    if s is None:
        exe = {"Darwin": "macserial", "Windows": "macserial.exe"}.get(platform.system(), "macserial.linux")
        tool = oc / "Utilities/macserial" / exe
        tool.chmod(0o755)
        text = subprocess.run([str(tool), "-m", MODEL, "-n", "1"], check=True, capture_output=True, text=True).stdout
        serial, mlb = re.search(r"^(\w{12}) \| (\w{17})", text, re.M).groups()
        s = dict(serial=serial, mlb=mlb, uuid=str(uuid.uuid4()).upper(), rom=os.urandom(6).hex())
    if mac:
        s["rom"] = re.sub(r"[:-]", "", mac).lower()
        if not re.fullmatch(r"[0-9a-f]{12}", s["rom"]):
            sys.exit("STOPPED: --mac should look like 12:34:56:78:9a:bc")
    SERIALS.write_text(json.dumps(s, indent=1))
    return s


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--install", action="store_true", help="build the installer version")
    a.add_argument("--mac", help="this laptop's Ethernet address, used as ROM (random if left out)")
    a.add_argument("--new-serial", action="store_true", help="replace the saved serial numbers")
    a = a.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)

    config = plistlib.loads((ROOT / "config" / ("config-install.plist" if a.install else "config.plist")).read_bytes())
    wanted = {k["BundlePath"].split("/")[0] for k in config["Kernel"]["Add"]}
    oc = fetch("OpenCore")
    s = serials(oc, a.mac, a.new_serial)

    efi = BUILD / ("install" if a.install else "daily") / "EFI"
    if efi.exists():
        shutil.rmtree(efi)
    d = efi / "OC"
    for p in ("ACPI", "Drivers", "Kexts", "Tools", "Resources"):
        (d / p).mkdir(parents=True)
    (efi / "BOOT").mkdir()
    x = oc / "X64/EFI"
    shutil.copyfile(x / "BOOT/BOOTx64.efi", efi / "BOOT/BOOTx64.efi")
    shutil.copyfile(x / "OC/OpenCore.efi", d / "OpenCore.efi")
    for i in config["UEFI"]["Drivers"]:
        shutil.copyfile(x / "OC/Drivers" / i["Path"], d / "Drivers" / i["Path"])
    for i in config["Misc"]["Tools"]:
        shutil.copyfile(x / "OC/Tools" / i["Path"], d / "Tools" / i["Path"])
    for i in config["ACPI"]["Add"]:
        own = ROOT / "acpi" / i["Path"]
        shutil.copyfile(own if own.exists() else oc / "Docs/AcpiSamples/Binaries" / i["Path"], d / "ACPI" / i["Path"])

    if config["Misc"]["Boot"]["PickerMode"] == "External":
        menu_files(d)

    shutil.copytree(ROOT / "kexts/UTBMap.kext", d / "Kexts/UTBMap.kext", ignore=shutil.ignore_patterns("._*", ".DS_Store"))
    for name, (_, _, kexts) in PACKAGES.items():
        if wanted & set(kexts):
            src = fetch(name)
            for kext, path in kexts.items():
                shutil.copytree(src / path, d / "Kexts" / kext, ignore=shutil.ignore_patterns("._*", ".DS_Store"))

    bt = d / "Kexts/RealtekBluetoothFirmware.kext/Contents/Info.plist"
    if bt.exists():
        # 1.0.1 does not list this chip (0bda:b023), and its catch-all rule mixes vendor and class
        # keys, a combination macOS USB matching ignores. Without this the driver loads but never attaches.
        info = plistlib.loads(bt.read_bytes())
        rules = info["IOKitPersonalities"]
        rules["RealtekBluetoothFirmware_0bda_b023"] = dict(rules["RealtekBluetoothFirmware_0bda_0724"], idProduct=0xB023)
        bt.write_bytes(plistlib.dumps(info, sort_keys=True))

    config["PlatformInfo"]["Generic"].update(SystemSerialNumber=s["serial"], MLB=s["mlb"],
                                             SystemUUID=s["uuid"], ROM=bytes.fromhex(s["rom"]))
    (d / "config.plist").write_bytes(plistlib.dumps(config, sort_keys=True))
    missing = [k["BundlePath"] for k in config["Kernel"]["Add"] if not (d / "Kexts" / k["BundlePath"] / k["PlistPath"]).exists()]
    if missing:
        sys.exit("STOPPED: missing " + ", ".join(missing))
    print("Built", efi, "\nIt contains your own serial numbers, so do not share it.")


if __name__ == "__main__":
    main()
