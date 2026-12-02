"""
Repair a GDS file that KLayout refuses to open with "Empty cell name (position=..., record number=...)".

Such a file has a cell whose name (STRNAME record) is empty, and may have references (SNAME records) to it with
an empty name too.  This script gives every nameless cell a name (UNNAMED_1, UNNAMED_2, ...) and points the
nameless references to it; everything else is copied byte for byte.  The original file is not changed.

    python fix_gds_names.py broken.gds              -> writes broken_fixed.gds
    python fix_gds_names.py broken.gds out.gds

With more than one nameless cell, the references cannot tell which one they meant: they are all pointed to
UNNAMED_1 and the script says so - check those instances in KLayout.
"""
import struct
import sys

STRNAME, SNAME = 0x06, 0x12
ASCII = 0x06


def _record(rtype, text):
    data = text.encode("ascii")
    if len(data) % 2:
        data += b"\0"
    return struct.pack(">HBB", 4 + len(data), rtype, ASCII) + data


def _is_empty(data):
    return not data.rstrip(b"\0").strip()


def fix(src, dst):
    raw = open(src, "rb").read()
    out = bytearray()
    names, refs, pos = [], 0, 0
    used = set()
    # first pass: the names already used, so the new ones do not clash
    p = 0
    while p + 4 <= len(raw):
        n, rtype = struct.unpack(">HB", raw[p:p + 3])
        if n < 4:
            break
        if rtype == STRNAME:
            used.add(raw[p + 4:p + n].rstrip(b"\0").decode("ascii", "replace"))
        p += n
    while pos + 4 <= len(raw):
        n, rtype = struct.unpack(">HB", raw[pos:pos + 3])
        if n < 4:
            out += raw[pos:]          # padding at the end of the file
            break
        data = raw[pos + 4:pos + n]
        if rtype == STRNAME and _is_empty(data):
            k = len(names) + 1
            while "UNNAMED_%d" % k in used:
                k += 1
            name = "UNNAMED_%d" % k
            used.add(name)
            names.append((name, pos))
            out += _record(STRNAME, name)
        elif rtype == SNAME and _is_empty(data):
            refs += 1
            out += _record(SNAME, "UNNAMED_1")      # fixed below if that name had to differ
        else:
            out += raw[pos:pos + n]
        pos += n
    if names and names[0][0] != "UNNAMED_1":
        out = out.replace(_record(SNAME, "UNNAMED_1"), _record(SNAME, names[0][0]))
    with open(dst, "wb") as fh:
        fh.write(out)
    return names, refs


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    src = argv[1]
    dst = argv[2] if len(argv) > 2 else src.rsplit(".", 1)[0] + "_fixed.gds"
    names, refs = fix(src, dst)
    if not names and not refs:
        print("No nameless cells found in %s - nothing to fix (a copy was written to %s)." % (src, dst))
        return 0
    for name, pos in names:
        print("Nameless cell at byte %d renamed to %s" % (pos, name))
    if refs:
        print("%d nameless reference(s) pointed to %s" % (refs, names[0][0] if names else "UNNAMED_1"))
    if len(names) > 1 and refs:
        print("More than one nameless cell: check the instances of %s in KLayout." % names[0][0])
    print("Written: %s" % dst)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
