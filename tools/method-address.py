#!/usr/bin/env python3
"""method-address.py -- the addresses of an RE Engine game's managed methods, read off its exe on disk, with NO game running.

The type database's own "function" field is empty in the file, but the exe also carries one row per type for the runtime:
    [type slot] [instance size << 32 | type number] [methods << 32 | virtuals] [table of virtuals] [TABLE OF METHODS] [statics] [statics' size]
and the table of methods holds one pointer per own method, in the type database's order. This reads those.

    method-address.py <exe> name <regex>          address, Type.method, for every match
    method-address.py <exe> at <address> ...      which method(s) start there (several names on one address = shared code)

Needs tdb-read.py (the toolkit's tools folder; --tdb <path> when it is elsewhere). Version 69 (Resident Evil Village) only, as that one.
In Village it finds 709,552 of the 880,234 methods; a type with no row in the file (many generic ones) is left out, so "not found" proves nothing.
Addresses are the exe's own (image base 0x140000000), as a disassembler shows them. Read-only. Written 2026-12-25.
"""
import importlib.util
import os
import re
import struct
import sys

import numpy as np

EXECUTABLE = 0x20000000


def load_tdb(argv):
    where = argv[argv.index("--tdb") + 1] if "--tdb" in argv else None
    here = os.path.dirname(os.path.abspath(__file__))
    for path in (where, os.path.join(here, "tdb-read.py"), os.path.expanduser("~/github-backups/flat-to-vr-RE-toolkit/tools/tdb-read.py")):
        if path and os.path.exists(path):
            spec = importlib.util.spec_from_file_location("tdb_read", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module
    sys.exit("tdb-read.py was not found: give it with --tdb <path>")


def sections(m, base):
    pe = struct.unpack_from("<I", m, 0x3C)[0]
    count, optional = struct.unpack_from("<H", m, pe + 6)[0], struct.unpack_from("<H", m, pe + 20)[0]
    for i in range(count):
        at = pe + 24 + optional + i * 40
        size, va, raw_size, raw = struct.unpack_from("<4I", m, at + 8)
        flags = struct.unpack_from("<I", m, at + 36)[0]
        yield base + va, size, raw, raw_size, bool(flags & EXECUTABLE)


def addresses(tdb):
    """[(address, type number, method number)]"""
    m, all_sections = tdb.m, list(sections(tdb.m, tdb.image_base))
    code = [(va, va + size) for va, size, _r, _s, ex in all_sections if ex]
    data = [(va, va + size, raw, raw_size) for va, size, raw, raw_size, ex in all_sections if not ex]

    def in_file(va):
        for lo, _hi, raw, raw_size in data:
            if lo <= va < lo + raw_size:
                return raw + va - lo
        return None

    lo_data, hi_data = min(d[0] for d in data), max(d[1] for d in data)
    out, done = [], set()
    for _lo, _hi, raw, raw_size in data:
        a = np.frombuffer(m, dtype="<u8", count=raw_size // 8, offset=raw)
        if len(a) < 7:
            continue
        slot, number, counts, table = a[:-6], a[1:-5], a[2:-4], a[4:-2]
        index, methods = number & 0xFFFFFFFF, counts >> np.uint64(32)
        ok = ((slot >= lo_data) & (slot < hi_data) & (index > 0) & (index < tdb.n_types) & (methods > 0) & (methods < 5000)
              & (table >= lo_data) & (table < hi_data))
        for i in np.nonzero(ok)[0]:
            t, n = int(index[i]), int(methods[i])
            if t in done:
                continue
            record, at = tdb.type_record(t), in_file(int(table[i]))
            if at is None or not record["member_method"] or tdb.type_impl(record["impl"])[2] != n:
                continue
            pointers = struct.unpack_from("<%dQ" % n, m, at)
            if not all(p == 0 or any(lo <= p < hi for lo, hi in code) for p in pointers):
                continue
            done.add(t)
            out += [(p, t, record["member_method"] + k) for k, p in enumerate(pointers) if p]
    return out


def main():
    if len(sys.argv) < 4 or sys.argv[2] not in ("name", "at"):
        sys.exit(__doc__)
    tdb = load_tdb(sys.argv).Tdb(sys.argv[1])
    found = addresses(tdb)
    print("%d methods with an address" % len(found))
    if sys.argv[2] == "name":
        want = re.compile(sys.argv[3])
        for p, t, i in found:
            name = tdb.type_name(t) + "." + tdb.method(i)["name"]
            if want.search(name):
                print("0x%x  %s" % (p, name))
    else:
        for text in [a for a in sys.argv[3:] if a.lower().startswith("0x")]:
            names = [tdb.type_name(t) + "." + tdb.method(i)["name"] for p, t, i in found if p == int(text, 16)]
            print(text, len(names), "name(s):", ", ".join(names[:6]))


if __name__ == "__main__":
    main()
