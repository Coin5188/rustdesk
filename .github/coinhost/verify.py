"""Verify AMD64 package and compare decompressed payloads against the runner."""
import hashlib
from pathlib import Path
import re
import sys
import brotli

def check(ok, reason):
    if not ok:
        raise ValueError(reason)

def pe(data):
    offset = int.from_bytes(data[60:64], 'little')
    check(data[:2] == b'MZ' and data[offset:offset+6].hex() == '504500006486', 'Expected AMD64 PE')

def verify(package, original=None):
    data = package.read_bytes()
    pe(data)
    marker = b'rustdesk'
    cursor = data.index(marker + bytes([0, 0, 0]))
    while data[cursor+12:cursor+14] not in (b'.\\',b'./'):
        cursor = data.index(marker + bytes([0, 0, 0]), cursor+1)
    cursor += 8
    def take(n):
        nonlocal cursor
        check(0 <= n <= len(data)-cursor, 'Truncated package')
        cursor += n
        return data[cursor-n:cursor]
    def field():
        return take(int.from_bytes(take(4), 'big'))
    seen = set()
    while data[cursor:cursor+8] != marker:
        name = field().decode().replace('\\','/')
        check(name.startswith('./') and '..' not in name and ':' not in name and name not in seen, 'Unexpected filename')
        seen.add(name)
        raw = brotli.decompress(field())
        check(take(32) == hashlib.md5(raw).hexdigest().encode(), name)
        if original:
            check((original/name).read_bytes() == raw, name)
        if name in ('./CoinHost.exe','./librustdesk.dll'):
            pe(raw)
            print(name, hashlib.sha256(raw).hexdigest())
            for encoding in ['ascii','utf-16le']:
                check('rs-ny.rustdesk.com'.encode(encoding) not in raw.lower(), 'Upstream server')
            if name.endswith('.dll'):
                check(b'CoinHost' in raw, 'Missing CoinHost')
                check(not re.search(rb'rs-[a-z0-9-]+\.rustdesk\.com',raw.lower()), 'Public endpoint')
    check({'./CoinHost.exe','./librustdesk.dll','./flutter_windows.dll','./data/app.so'} <= seen, 'Missing files')
    check(take(8)==marker and take(14).replace(b'\\',b'/')==b'./CoinHost.exe','Launch path')
    print(len(seen),'verified files.',hashlib.sha256(data).hexdigest())

if __name__ == '__main__':
    verify(*map(Path,sys.argv[1:]))
