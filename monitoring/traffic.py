"""Read-only local traffic for three or more 30-second scrape intervals."""
import time
from urllib.request import urlopen
for i in range(36):
    with urlopen("http://127.0.0.1:8000/health",timeout=5) as response:
        print(i+1, response.status, flush=True)
    if i<35:
        time.sleep(3)
