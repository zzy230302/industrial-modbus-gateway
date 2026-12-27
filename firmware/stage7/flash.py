"""User-invoked DAP programming; without --program only inspect the board."""
import argparse
from pathlib import Path
import struct
from pyocd.core.helpers import ConnectHelper
from pyocd.core.target import Target
from pyocd.flash.file_programmer import FileProgrammer

base = 0x08000000
folder = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--program", action="store_true")
parser.add_argument("--pack", type=Path, default=Path(
    r"D:\Keil_Packs\.Download\Keil.STM32F4xx_DFP.3.1.1.pack"))
args = parser.parse_args()
image = folder / "stage7/gcc/gateway7.bin"
data = image.read_bytes()
sp, start = struct.unpack_from("<II", data)
if sp != 0x20020000 or not base < start < base+len(data) or not start & 1 or len(data)>0x100000:
    raise SystemExit("Invalid image")
if not args.pack.is_file():
    raise SystemExit("Missing Keil.STM32F4xx_DFP pack")
probes = ConnectHelper.get_all_connected_probes(blocking=False)
if len(probes) != 1:
    raise SystemExit("Connect exactly one DAP and close Keil debug")
session = ConnectHelper.session_with_chosen_probe(
    unique_id=probes[0].unique_id, target_override="stm32f407zg", pack=[str(args.pack)],
    connect_mode="attach", auto_unlock=False, resume_on_disconnect=False, frequency=1000000)
if session is None:
    raise SystemExit("DAP unavailable")
with session:
    t = session.target
    chip = t.read32(0xE0042000) & 0xfff
    capacity = t.read16(0x1fff7a22)
    print(f"Device 0x{chip:03X}, {capacity} KiB, image {len(data)} bytes", flush=True)
    if chip != 0x413 or capacity != 1024:
        raise SystemExit("Unexpected device family or flash size")
    if args.program:
        # An attach-only halt can leave SysTick and DMA active while the
        # vector table is being erased. Reset all peripherals and catch
        # reset before the application (or a partially erased image) runs.
        print("Resetting and halting before sector erase...", flush=True)
        t.halt()
        t.reset_and_halt(Target.ResetType.SYSRESETREQ)
        if t.get_state() != Target.State.HALTED or t.read32(0xE000E010) & 1:
            raise SystemExit("Cannot isolate the running firmware; erase cancelled")
        t.write_core_register("primask", 1)
        t.flush()
        print("Core halted, SysTick off. Programming...", flush=True)
        FileProgrammer(session, chip_erase="sector", smart_flash=False).program(
            str(image), file_format="bin", base_address=base)
        t.halt()
        if bytes(t.read_memory_block8(base, len(data))) != data:
            raise SystemExit("Flash verification failed")
        t.reset_and_halt(Target.ResetType.SYSRESETREQ)
        t.resume()
        print("Verify OK - GatewayStage7 running")
