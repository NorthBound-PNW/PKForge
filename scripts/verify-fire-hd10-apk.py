#!/usr/bin/env python3
"""Verify the APK is built only for the Fire HD 10 (2017) 32-bit Android userspace."""
import re
import struct
import sys
import zipfile
from pathlib import Path

NO_INDEX = 0xFFFFFFFF

def u16(b, p): return struct.unpack_from("<H", b, p)[0]
def u32(b, p): return struct.unpack_from("<I", b, p)[0]

def length8(b, p):
    n = b[p]; p += 1
    if n & 0x80: return ((n & 0x7F) << 8) | b[p], p + 1
    return n, p

def length16(b, p):
    n = u16(b, p); p += 2
    if n & 0x8000: return ((n & 0x7FFF) << 16) | u16(b, p), p + 2
    return n, p

def manifest_values(b):
    if u16(b, 0) != 3: raise ValueError("Manifest is not Android binary XML")
    strings, found, p = [], {}, u16(b, 2)
    while p + 8 <= len(b):
        typ, header, size = u16(b, p), u16(b, p + 2), u32(b, p + 4)
        if size < header or p + size > len(b): raise ValueError("Malformed manifest chunk")
        if typ == 1:
            count, flags, start = u32(b, p + 8), u32(b, p + 16), u32(b, p + 20)
            strings = []
            for i in range(count):
                q = p + start + u32(b, p + header + i * 4)
                if flags & 0x100:
                    _, q = length8(b, q); n, q = length8(b, q)
                    s = b[q:q+n].decode("utf-8")
                else:
                    n, q = length16(b, q)
                    s = b[q:q+n*2].decode("utf-16le")
                strings.append(s)
        elif typ == 0x0102:
            name_id = u32(b, p + 20)
            tag = strings[name_id]
            astart, asize, acount = u16(b, p + 24), u16(b, p + 26), u16(b, p + 28)
            if asize < 20: raise ValueError("Unexpected manifest attribute size")
            attrs = {}
            for i in range(acount):
                q = p + 16 + astart + i * asize
                ni, raw, vt, vd = u32(b, q + 4), u32(b, q + 8), b[q + 15], u32(b, q + 16)
                name = strings[ni]
                attrs[name] = strings[raw] if raw != NO_INDEX else vd if vt == 0x10 else (vt, vd)
            if tag in ("manifest", "uses-sdk", "application"): found[tag] = attrs
        p += size
    if "manifest" not in found or "uses-sdk" not in found: raise ValueError("Package/SDK metadata missing")
    return found

def verify(path):
    with zipfile.ZipFile(path) as apk:
        names = set(apk.namelist())
        meta = manifest_values(apk.read("AndroidManifest.xml"))
        package = meta["manifest"].get("package")
        if "application" not in meta:
            raise ValueError("Application metadata missing")
        large_heap = meta["application"].get("largeHeap")
        large_heap_enabled = large_heap == "true" or (
            isinstance(large_heap, tuple) and len(large_heap) == 2
            and large_heap[0] == 0x12 and large_heap[1] != 0
        )
        if not large_heap_enabled:
            raise ValueError(f"android:largeHeap must be true for this low-memory target, got {large_heap!r}")
        sdk = meta["uses-sdk"]
        minimum, target = sdk.get("minSdkVersion"), sdk.get("targetSdkVersion")
        # The PR diagnostic package is unique per Actions run/attempt because each hosted
        # runner creates a different debug signing certificate. This permits side-by-side
        # installs without uninstalling an earlier diagnostic build or touching its data.
        diagnostic_package = package == "org.pkforge.app.debug" or (
            isinstance(package, str) and re.fullmatch(
                r"org\.pkforge\.app\.diag[0-9]+a[0-9]+", package
            )
        )
        if package != "org.pkforge.app" and not diagnostic_package:
            raise ValueError(f"Unexpected package: {package}")
        if not isinstance(minimum, int) or minimum != 22: raise ValueError(f"minSdkVersion must be exactly 22 for Fire OS 5, got {minimum}")
        specs = {"armeabi-v7a": (1, 40)}
        packaged_abis = {name.split("/")[1] for name in names if name.startswith("lib/") and len(name.split("/")) > 2}
        if packaged_abis != {"armeabi-v7a"}:
            raise ValueError(f"This device-only build must contain only armeabi-v7a native libraries, got {sorted(packaged_abis)}")
        sets = {}
        assembly_stores_by_abi = {}
        for abi, (klass, machine) in specs.items():
            prefix = f"lib/{abi}/"
            libs = {n[len(prefix):] for n in names if n.startswith(prefix) and n.endswith(".so")}
            for required in ("libSkiaSharp.so", "libmonodroid.so", "libxamarin-app.so"):
                if required not in libs: raise ValueError(f"{abi} missing {required}")
            if not libs: raise ValueError(f"No native libraries for {abi}")
            assembly_stores = {
                lib for lib in libs
                if "libassembly-store" in lib.lower()
                or ("libassemblies." in lib.lower() and ".blob.so" in lib.lower())
            }
            assembly_stores_by_abi[abi] = assembly_stores
            # Android 5.1/.NET Android must be able to mmap every ABI DSO directly
            # from the APK. A ZIP-compressed lib/armeabi-v7a entry causes runtime aborts.
            for entry in apk.infolist():
                if entry.filename.startswith(prefix) and entry.compress_type != zipfile.ZIP_STORED:
                    raise ValueError(f"{entry.filename} must be stored uncompressed in the APK")
            for lib in libs:
                data = apk.read(prefix + lib)
                if data[:4] != b"\x7fELF" or len(data) < 20: raise ValueError(f"{abi}/{lib} is not ELF")
                if (data[4], u16(data, 18)) != (klass, machine):
                    raise ValueError(f"{abi}/{lib} has wrong ELF class/machine")
            sets[abi] = libs - assembly_stores

        # .NET 10 Mono supports either one assembly-store DSO per ABI or individual
        # assemblies under assemblies/. Debug builds often default to the latter;
        # accept it only when the app's own managed assemblies are really embedded.
        required_assemblies = {
            "PKForge.App.dll", "PKForge.Domain.dll", "PKForge.Engine.dll",
            "PKForge.Infrastructure.dll", "PKForge.Chrome.dll",
            "PKHeX.Core.dll", "PKHeX.Core.AutoMod.dll",
        }
        dll_entries = {
            entry.filename for entry in apk.infolist()
            if entry.filename.startswith("assemblies/") and entry.filename.lower().endswith(".dll")
        }
        dll_names = {entry.rsplit("/", 1)[-1] for entry in dll_entries}
        stores_complete = all(assembly_stores_by_abi.values())
        dlls_complete = required_assemblies.issubset(dll_names)
        if not stores_complete and not dlls_complete:
            found = sorted(
                [f"lib/{abi}/{name}" for abi, values in assembly_stores_by_abi.items() for name in values]
                + list(dll_entries)
            )
            raise ValueError(
                "No complete embedded managed-assembly payload was found. "
                f"Expected an assembly-store DSO for each ABI or these assemblies under assemblies/: "
                f"{sorted(required_assemblies)}. Found: {found[:40]}"
            )
        if stores_complete:
            assembly_mode = "per-ABI assembly-store DSOs"
        else:
            compressed_dlls = sorted(
                entry.filename for entry in apk.infolist()
                if entry.filename in dll_entries and entry.compress_type != zipfile.ZIP_STORED
            )
            if compressed_dlls:
                raise ValueError(f"Managed assembly DLLs must be stored uncompressed: {compressed_dlls[:20]}")
            assembly_mode = f"{len(dll_entries)} individually embedded DLLs (uncompressed)"

    print(f"APK verified: {package}; minSdk={minimum}; targetSdk={target}; largeHeap=true")
    print(f"Managed payload verified: {assembly_mode}")
    print(f"Native ABI payload verified: {len(sets['armeabi-v7a'])} shared libraries for armeabi-v7a; all entries are uncompressed")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: verify-fire-hd10-apk.py <apk>")
    try: verify(Path(sys.argv[1]))
    except (OSError, ValueError, zipfile.BadZipFile, struct.error) as e:
        raise SystemExit(f"APK compatibility verification failed: {e}")
