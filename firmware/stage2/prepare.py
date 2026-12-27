"""Extract the local HAL SDK and create an AC6 project from ATK experiment 26."""
import argparse
from pathlib import Path, PurePosixPath
from zipfile import ZipFile
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent

DEVICE = "CMSIS/Device/ST/STM32F4xx"
HAL = "STM32F4xx_HAL_Driver"
MODULES = "cortex gpio rcc rcc_ex uart dma dma_ex iwdg".split()


def prepare(archive, stage3=False, stage4=False, kernel=None, network=None):
    if kernel:
        stage4 = True
    name = "stage6" if kernel else "stage4" if stage4 else "stage3" if stage3 else "gateway"
    root = ROOT.parent / name if stage3 or stage4 else ROOT
    if network:
        name = "stage7" if kernel else "netcheck"
        root = ROOT.parent / "stage7" / name
        root.mkdir(parents=True, exist_ok=True)
    MDK = root / "MDK"
    MDK.mkdir(exist_ok=True)
    with ZipFile(archive) as z:
        suffix = "/Projects/MDK-ARM/atk_f407.uvprojx"
        prefix, = [n[:-len(suffix)] for n in z.namelist()
                   if n.endswith(suffix) and "26 485" in n]
        for n in z.namelist():
            if not n.startswith(prefix + "/") or n.endswith("/"):
                continue
            rel = n[len(prefix)+1:]
            if rel == "User/stm32f4xx_hal_conf.h":
                rel = "stm32f4xx_hal_conf.h"
            elif rel.startswith(("Drivers/CMSIS/", "Drivers/" + HAL + "/")):
                rel = rel[len("Drivers/"):]
            else:
                continue
            if ".." in PurePosixPath(rel).parts or "\\" in rel or ":" in rel:
                raise ValueError(rel)
            dest = root / "SDK" / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            data = z.read(n)
            if rel == "stm32f4xx_hal_conf.h":
                enabled = {b"HAL_" + name + b"_MODULE_ENABLED" for name in
                           b"RCC GPIO FLASH PWR DMA CORTEX IWDG UART".split()}
                data = b"".join(line for line in data.splitlines(keepends=True)
                                if not (line.startswith(b"#define HAL_") and
                                        b"_MODULE_ENABLED" in line and
                                        line.split()[1] not in enabled))
            dest.write_bytes(data)
        proj = ET.fromstring(z.read(prefix + suffix))
        opts = ET.fromstring(z.read(prefix + suffix.replace("uvprojx", "uvoptx")))

    target = proj.find("Targets/Target")
    settings = {
        "TargetName": "Gateway", "uAC6": "1", "pCCUsed": "",
        "PackID": "Keil.STM32F4xx_DFP.3.1.1", "useUlib": "1",
        "OutputDirectory": ".\\Objects\\", "ListingPath": ".\\Listings\\",
        "OutputName": "gateway", "CreateHexFile": "1",
        "Cads/Optim": "4", "Cads/v6Lang": "3",
        "Cads/VariousControls/IncludePath": ";".join(
            ["..", "..\\..\\modbus", "..\\SDK", "..\\SDK\\CMSIS\\Include",
             "..\\SDK\\" + DEVICE.replace("/", "\\") + "\\Include",
             "..\\SDK\\" + HAL + "\\Inc"]),
    }
    sources = ["../main.c", "../board.c", "../../modbus/rtu.c"]
    if stage3 or stage4:
        settings["TargetName"] = "GatewayStage3"
        settings["OutputName"] = "stage3"
        settings["Cads/VariousControls/Define"] = "USE_HAL_DRIVER,STM32F407xx,GATEWAY_STAGE3"
        settings["Cads/VariousControls/IncludePath"] += r";..\..\stage2;..\..\acq"
        sources = ["../main.c", "../../stage2/board.c", "../../acq/poll.c", "../../modbus/rtu.c"]
    if stage4:
        settings["TargetName"] = "GatewayStage4"
        settings["OutputName"] = name
        settings["Cads/VariousControls/Define"] = "USE_HAL_DRIVER,STM32F407xx,GATEWAY_STAGE4"
        sources[0] = "../../stage3/main.c"
    if kernel:
        from hashlib import sha256
        if sha256(kernel.read_bytes()).hexdigest() != "3150cc63b717c8a4c3abb004cb4c8d21ed2562d475fa49d4da392e3d591de36d":
            raise ValueError("Expected FreeRTOS-Kernel V11.2.0 commit ZIP")
        port = "portable/GCC/ARM_CM4F/"
        files = ["tasks.c", "queue.c", "list.c", port+"port.c"]
        with ZipFile(kernel) as z:
            for n in z.namelist():
                rel = n.partition("/")[2]
                if rel in files + ["LICENSE.md", port+"portmacro.h"] or (
                        rel.startswith("include/") and rel.endswith(".h")):
                    dest = root / "SDK/FreeRTOS" / rel
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(z.read(n))
        sources += ["../tasks_app.c", "../rx_irq.c"] + ["../SDK/FreeRTOS/"+f for f in files]
        settings["TargetName"] = "GatewayStage6"
        settings["Cads/VariousControls/Define"] += ",GATEWAY_STAGE6"
        settings["Cads/VariousControls/IncludePath"] += r";..\SDK\FreeRTOS\include;..\SDK\FreeRTOS\portable\GCC\ARM_CM4F"
    if network:
        sources = network(root, settings, sources, bool(kernel))
    for key, value in settings.items():
        target.find(".//" + key).text = value
    cpu = target.find(".//Cpu")
    cpu.text = cpu.text.replace("CLOCK(12000000)", "CLOCK(8000000)")
    target.find(".//RegisterFile").text = r"..\SDK\CMSIS\Device\ST\STM32F4xx\Include\stm32f4xx.h"
    target.find(".//SFDFile").text = r"$$Device:STM32F407ZGTx$CMSIS\SVD\STM32F407.svd"
    for action in target.iter():
        if action.tag.startswith("RunUserProg"):
            action.text = "0"
    groups = target.find("Groups")
    groups.clear()
    base = "../SDK/" + DEVICE + "/Source/Templates/"
    driver = "../SDK/" + HAL + "/Src/stm32f4xx_hal"
    for title, paths in {
        "Gateway": sources,
        "CMSIS": [base+"arm/startup_stm32f407xx.s", base+"system_stm32f4xx.c"],
        "HAL": [driver+".c"] + [driver+"_"+m+".c" for m in MODULES],
    }.items():
        group = ET.SubElement(groups, "Group")
        ET.SubElement(group, "GroupName").text = title
        files = ET.SubElement(group, "Files")
        for path in paths:
            if not (MDK / path).is_file():
                raise FileNotFoundError(path)
            f = ET.SubElement(files, "File")
            ET.SubElement(f, "FileName").text = Path(path).name
            ET.SubElement(f, "FileType").text = "2" if path.endswith(".s") else "1"
            ET.SubElement(f, "FilePath").text = path.replace("/", "\\")
    opts.find("Target/TargetName").text = settings["TargetName"]
    for group in opts.findall("Group"):
        opts.remove(group)
    for root, ext in [(proj, "uvprojx"), (opts, "uvoptx")]:
        ET.indent(root)
        ET.ElementTree(root).write(MDK / (name + "." + ext), encoding="utf-8",
                                   xml_declaration=True, short_empty_elements=False)
    print(MDK / (name + ".uvprojx"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="正点原子标准例程 HAL 库版本 ZIP")
    stage = parser.add_mutually_exclusive_group()
    stage.add_argument("--stage3", action="store_true")
    stage.add_argument("--stage4", action="store_true")
    stage.add_argument("--stage6", type=Path, metavar="KERNEL_ZIP")
    args = parser.parse_args()
    prepare(args.archive, args.stage3, args.stage4, args.stage6)
