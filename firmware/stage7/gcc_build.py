"""Build the generated GatewayStage7 source list using the local GNU Arm tools."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET

here = Path(__file__).resolve().parent
mdk = here/"stage7/MDK"
out = mdk.parent/"gcc"
out.mkdir(exist_ok=True)
os.chdir(mdk)
config = ET.parse("stage7.uvprojx")
cc = shutil.which("arm-none-eabi-gcc")
if not cc:
    raise SystemExit("Add the ARM GCC bin directory to PATH")
tools = Path(cc).parent
cpu = ["-mcpu=cortex-m4", "-mthumb", "-mfpu=fpv4-sp-d16", "-mfloat-abi=hard"]
flags = cpu + ["-std=gnu11", "-Os", "-g", "-ffunction-sections", "-fdata-sections",
               "-fno-common", "--specs=nano.specs", "-Wall"]
for key, sep, prefix in (("IncludePath", ";", "-I"), ("Define", ",", "-D")):
    flags += [prefix + v for v in config.findtext(".//Cads/VariousControls/"+key).split(sep)]
files = [f.text for f in config.findall(".//Groups/Group/Files/File/FilePath")]
asm, = [p for p in files if p.endswith(".s")]
vectors = re.findall(r"(?m)^[^;\n]*?\bDCD\s+(\w+)", Path(asm).read_text(encoding="latin1"))
assert len(vectors) == 98 and vectors[54] == "USART2_IRQHandler"
with (out/"vectors.S").open("w", encoding="ascii") as dst:
    print('.syntax unified\n.thumb\n.section .isr_vector,"a",%progbits', file=dst)
    for symbol in vectors:
        print(".word "+symbol, file=dst)
    for symbol in vectors[2:]:
        if symbol != "0":
            print(".weak "+symbol+"\n.thumb_set "+symbol+", Default_Handler", file=dst)
    print('.section .text.Default_Handler,"ax",%progbits\n.thumb_func\nDefault_Handler: b .', file=dst)


def compile_one(item):
    i, src = item
    obj = f"../gcc/{i:02}.o"
    subprocess.run([cc, *flags, "-c", src, "-o", obj], check=True)
    return obj


sources = [p for p in files if p.endswith(".c")] + ["../gcc/vectors.S", "../../startup.c"]
with ThreadPoolExecutor(max_workers=4) as pool:
    objects = list(pool.map(compile_one, enumerate(sources)))
name = "../gcc/gateway7"
subprocess.run([cc, *cpu, "-nostartfiles", "--specs=nano.specs", "--specs=nosys.specs",
                "-T../../f407.ld", "-Wl,--gc-sections,-Map="+name+".map", *objects, "-o", name+".elf"], check=True)
subprocess.run([tools/"arm-none-eabi-size.exe", name+".elf"], check=True)
subprocess.run([tools/"arm-none-eabi-objcopy.exe", "-O", "binary", name+".elf", name+".bin"], check=True)
print((out/"gateway7.bin").resolve())
