"""Read-only thermal and budget sampling for the active experiment."""
import datetime, json, shutil, time
from pathlib import Path
p=Path('private')
sessions=sorted((p/'sessions').glob('*.json'))
deadline=int((p/'deadline').read_text())
start=json.loads(sessions[-1].read_text())['start'] if sessions else deadline-10800
hw={d.joinpath('name').read_text().strip():d for d in Path('/sys/class/hwmon').glob('hwmon*')}
while not (p/'done').exists() and time.time()<deadline:
    now=time.time()
    temps=[int((hw[name]/'temp1_input').read_text())/1000 for name in ('k10temp','amdgpu')]
    memory=int(next(s for s in Path('/proc/meminfo').read_text().splitlines() if s.startswith('MemAvailable:')).split()[1])/1024
    print(datetime.datetime.now().isoformat(timespec='seconds'),f'budget {int(now-start)}s / reste {int(deadline-now)}s CPU/GPU {temps} °C RAM libre {memory:.0f} Mio',flush=True)
    time.sleep(10)
