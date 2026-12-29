"""Send synthetic payments. Usage: python scripts/traffic.py URL [--count 100]"""
import argparse
import json
import random
import time
import urllib.error
import urllib.request
import uuid
from collections import Counter

parser = argparse.ArgumentParser()
parser.add_argument("url")
parser.add_argument("--count", type=int, default=100)
args = parser.parse_args()

results = Counter()
for _ in range(args.count):
    body = json.dumps({"amount": random.randint(500, 200000), "currency": "AED"}).encode()
    request = urllib.request.Request(args.url, data=body, headers={
        "Content-Type": "application/json", "Idempotency-Key": str(uuid.uuid4())})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            results[response.status] += 1
    except urllib.error.HTTPError as exc:
        results[exc.code] += 1
    except OSError:
        results["network error"] += 1
    time.sleep(0.5)
print(dict(results))
