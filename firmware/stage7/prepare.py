"""Generate local projects from ATK F407 V3 HAL ZIP and screenless acceptance kit."""
import argparse
import importlib.util
from pathlib import Path
import re
import shutil

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("hal_project", HERE.parent / "stage2/prepare.py")
hal = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hal)


def configure(root, settings, sources, integrated):
    sdk = root / "SDK"
    drivers = kit / "Drivers"
    lw = sdk / "lwip"
    shutil.copytree(kit / "Middlewares/lwip", lw, dirs_exist_ok=True)
    shutil.copytree(drivers / "BSP/ETHERNET", sdk / "BSP/ETHERNET", dirs_exist_ok=True)
    config = (kit / "User/stm32f4xx_hal_conf.h").read_bytes()
    keep = set(b"ETH IWDG UART RCC GPIO FLASH PWR DMA CORTEX".split())
    config = re.sub(rb"(?m)^[ \t]*#define HAL_(\w+)_MODULE_ENABLED[^\n]*",
                    lambda m: m[0] if m[1] in keep else b"", config)
    for module in (b"ETH", b"IWDG", b"UART"):
        config = re.sub(rb"(?m)^.*?#define HAL_"+module+rb"_MODULE_ENABLED[^\n]*",
                        b"#define HAL_"+module+b"_MODULE_ENABLED", config)
    (sdk / "stm32f4xx_hal_conf.h").write_bytes(config)
    for name in ("SYSTEM/sys/sys.h", "SYSTEM/delay/delay.h", "SYSTEM/usart/usart.h",
                 "MALLOC/malloc.h"):
        header = sdk / name
        header.parent.mkdir(exist_ok=True, parents=True)
        header.write_text('#include "net_support.h"\n', encoding="ascii")
    startup = sdk / hal.DEVICE / "Source/Templates/arm/startup_stm32f407xx.s"
    startup.write_bytes(re.sub(rb"(?m)^Stack_Size\s+EQU\s+0x\w+",
                               b"Stack_Size      EQU     0x00001000", startup.read_bytes()))
    if not integrated:
        netif = lw / "src/core/netif.c"
        netif.write_bytes(re.sub(rb"(netif_do_ip_addr_changed\(const ip_addr_t [^)]*\)\s*\{)",
                                 rb"\1\n  (void)old_addr;\n  (void)new_addr;", netif.read_bytes()))
    arch = lw / "arch"
    cc = arch / "cc.h"
    cc.write_bytes(cc.read_bytes().replace(b"#include <sys/time.h>", b""))
    opts = arch / "lwipopts.h"
    data = opts.read_bytes()
    for name, value in dict(LWIP_DHCP=0, LWIP_UDP=0, LWIP_TCP=int(integrated), MEM_SIZE=16384, TCP_WND=5840, TCP_SND_BUF=5840,
                            MEMP_NUM_TCP_SEG=40, PBUF_POOL_SIZE=10).items():
        data, count = re.subn(rb"(?m)^#define\s+"+name.encode()+rb"[ \t]+[^\n]*",
                              f"#define {name} {value}".encode(), data)
        if count != 1:
            raise ValueError(name)
    opts.write_bytes(data)
    comm = arch / "lwip_comm.c"
    data = comm.read_bytes()
    for field, octets in {"ip": (169,254,75,30), "netmask": (255,255,0,0),
                          "gateway": (0,0,0,0)}.items():
        for i, octet in enumerate(octets):
            key = f"lwipx->{field}[{i}] = ".encode()
            data, count = re.subn(re.escape(key)+rb"\d+;", key+str(octet).encode()+b";", data)
            if count != 1:
                raise ValueError(key)
    comm.write_bytes(data)
    eth = sdk / "BSP/ETHERNET/ethernet.c"
    eth.write_bytes(eth.read_bytes().replace(b"uint8_t macaddress[6]", b"static uint8_t macaddress[6]"))
    test = (kit / "Middlewares/TEST/test.c").read_bytes()
    first = test.index(b"void net_test(void)")
    end = test.index(b"ETHERNET_RST(0)", first)
    (sdk / "net_test.c").write_bytes(b'#include "net_support.h"\n#include "lwip_comm.h"\n'+
                                    test[first:end]+b"}\n")
    for path in (comm, sdk/"net_test.c", eth, arch/"ethernetif.c"):
        source = path.read_bytes().decode("gb18030")
        source = re.sub(r"(void HAL_ETH_MspInit\([^)]*\)\s*\{)", r"\1\n    (void)heth;", source)
        source = re.sub(r"(low_level_(?:input|output)\(struct netif [^)]*\)\s*\{)",
                        r"\1\n    (void)netif;", source)
        path.write_bytes(source.encode("utf8"))
    if integrated:
        # ATK ships only the Arm compiler headers. Pin the missing GCC adapter.
        from hashlib import sha256
        from urllib.request import urlopen
        adapter = sdk / "CMSIS/Include/cmsis_gcc.h"
        digest = "43bfd1fe69fbbc2ca70aaf7d43cc3e20f16e0c7f66e1bdef9b51af6dc14b2617"
        if not adapter.exists() or sha256(adapter.read_bytes()).hexdigest() != digest:
            with urlopen("https://raw.githubusercontent.com/ARM-software/CMSIS_5/"
                         "5.9.0/CMSIS/Core/Include/cmsis_gcc.h", timeout=30) as response:
                header = response.read()
            if sha256(header).hexdigest() != digest:
                raise ValueError("cmsis_gcc.h digest mismatch")
            adapter.write_bytes(header)
        # NO_SYS raw API and the DMA receive ring have a single owner.
        drv = eth.read_bytes().replace(b"ETH_RXINTERRUPT_MODE", b"ETH_RXPOLLING_MODE")
        drv = drv.replace(b"!(uint32_t)&g_eth_", b"!g_eth_")
        drv = drv.replace(b"HAL_NVIC_EnableIRQ(ETH_IRQn);", b"HAL_NVIC_DisableIRQ(ETH_IRQn);")
        drv = drv.replace(b"if (HAL_ETH_Init(&g_eth_handler) == HAL_OK)",
                          b"HAL_StatusTypeDef rc = HAL_ETH_Init(&g_eth_handler);\n"
                          b"    if (rc == HAL_OK || (rc == HAL_TIMEOUT && "
                          b"g_eth_handler.State == HAL_ETH_STATE_READY))")
        eth.write_bytes(drv)
        # On link timeout this HAL configures a 100M full duplex MAC. The PHY
        # continues negotiation independently. Do not keep PA2 for retries.
        # Keep the V3 kit's PHY reset and link negotiation delays.
        data = re.sub(rb"(?m)^\s*printf\([^\n]*", b"", comm.read_bytes())
        comm.write_bytes(data.replace(b"retry > 5", b"retry > 0"))
    settings["TargetName"] = "GatewayStage7" if integrated else "NetCheck"
    settings["OutputName"] = root.name
    prefix = "Cads/VariousControls/"
    settings[prefix+"Define"] = "USE_HAL_DRIVER,STM32F407xx,GATEWAY_NETCHECK"
    settings[prefix+"IncludePath"] = r"..\..;..\..\..\stage2;..\SDK;..\SDK\CMSIS\Include;" \
        r"..\SDK\CMSIS\Device\ST\STM32F4xx\Include;..\SDK\STM32F4xx_HAL_Driver\Inc;" \
        r"..\SDK\lwip;..\SDK\lwip\arch;..\SDK\lwip\src\include"
    src = ["../../netcheck_main.c", "../SDK/net_test.c", "../../../stage2/board.c",
           "../../net_support.c", "../SDK/BSP/ETHERNET/ethernet.c",
           "../SDK/STM32F4xx_HAL_Driver/Src/stm32f4xx_hal_eth.c",
           "../SDK/lwip/arch/lwip_comm.c", "../SDK/lwip/arch/ethernetif.c",
           "../SDK/lwip/src/netif/ethernet.c"]
    for folder in (lw/"src/core", lw/"src/core/ipv4"):
        src += ["../"+f.relative_to(root).as_posix() for f in sorted(folder.glob("*.c"))]
    if integrated:
        settings[prefix+"Define"] = "USE_HAL_DRIVER,STM32F407xx,GATEWAY_STAGE4,GATEWAY_STAGE6,GATEWAY_STAGE7"
        settings[prefix+"IncludePath"] += (r";..\..\..\stage6;..\..\..\acq;..\..\..\modbus;"
                                          r"..\SDK\FreeRTOS\include;..\SDK\FreeRTOS\portable\GCC\ARM_CM4F")
        src = ["../../network.c", "../../mbtcp.c", "../../../stage3/main.c",
               "../../../modbus/rtu.c", "../../../acq/poll.c",
               "../../../stage6/tasks_app.c", "../../../stage6/rx_irq.c"] + src[2:]
        src += [f for f in sources if f.startswith("../SDK/FreeRTOS/")]
    return src


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("disk", type=Path)
    ap.add_argument("--kernel", type=Path, help="Build GatewayStage7 with FreeRTOS kernel ZIP")
    args = ap.parse_args()
    kit = args.disk / "1，入门资料/验收所需资料（无屏幕版）/1，验收工程（无屏幕版）"
    hal.prepare(args.disk / "4，程序源码/2，标准例程-HAL库版本.zip", kernel=args.kernel, network=configure)
