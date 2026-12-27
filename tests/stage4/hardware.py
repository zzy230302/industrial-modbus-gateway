"""Run after dotnet build tests/stage4 -c Release. Ports: board, simulator."""
import sys
import subprocess
import threading
from pathlib import Path
from datetime import datetime, timezone

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / 'tools'))
from slave import open_bus, serve

if __name__ == '__main__':
    mode, board, bus = sys.argv[1:]
    assert mode in ('cycles', 'resets', 'retry', 'ui') and board.upper() != bus.upper()
    folder = root / 'logs' / datetime.now(timezone.utc).strftime('stage4-%Y%m%d%H%M%S')
    folder.mkdir(parents=True)
    print(folder, flush=True)
    stop = threading.Event()
    with open_bus(bus) as port, (folder / 'sim.txt').open('w') as log:
        def choose():
            if mode == "ui" and not (folder / "enable").exists():
                return "timeout"
            return "ok"

        worker = threading.Thread(target=serve, args=(port, choose, log, stop.is_set))
        worker.start()
        try:
            exe = root / 'tests/stage4/bin/Release/net8.0-windows/Checks.exe'
            subprocess.run([exe, mode, board], cwd=folder, check=True)
        finally:
            stop.set()
            worker.join()
