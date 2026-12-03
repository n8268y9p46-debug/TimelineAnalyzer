"""Create and verify an unsigned device IPA."""

from pathlib import Path
import plistlib
import struct
import sys
import zipfile

from PIL import Image


def verify(executable, plist):
    magic, cpu, _, kind, commands, length, _, _ = struct.unpack_from("<8I", executable)
    assert magic == 0xFEEDFACF and cpu == 0x0100000C and kind == 2, "Expected executable ARM64 Mach-O"
    cursor = 32
    platform = minimum = None
    for _ in range(commands):
        command, size = struct.unpack_from("<II", executable, cursor)
        assert command != 0x1D, "Unexpected Mach-O code signature"
        if command == 0x32:
            platform, minimum = struct.unpack_from("<II", executable, cursor + 8)
        assert size >= 8 and cursor + size <= 32 + length
        cursor += size
    assert platform == 2 and minimum == 0x000F0000, "Expected iOS device executable with minimum iOS 15"
    assert plist["CFBundleExecutable"] == "TimelineAnalyzer"


def icons(app, source):
    original = Image.open(source).convert("RGBA")
    for name, size in (("AppIcon60@2x", 120), ("AppIcon60@3x", 180),
                       ("AppIcon76@2x", 152), ("AppIcon83.5@2x", 167)):
        base = Image.new("RGBA", (size, size), "#e4f3ec")
        logo = original.copy()
        logo.thumbnail((int(size * .82), int(size * .82)), Image.Resampling.LANCZOS)
        base.alpha_composite(logo, ((size - logo.width) // 2, (size - logo.height) // 2))
        base.convert("RGB").save(app / (name + ".png"))


def main(app, output, icon):
    icons(app, icon)
    plist = plistlib.loads((app / "Info.plist").read_bytes())
    name = plist["CFBundleExecutable"]
    verify((app / name).read_bytes(), plist)
    output.parent.mkdir(parents=True, exist_ok=True)
    prefix = "Payload/" + app.name + "/"
    stage = output.with_suffix(".ipa.tmp")
    with zipfile.ZipFile(stage, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(app.iterdir()):
            if not path.is_file():
                raise ValueError(f"Unexpected bundle member: {path.name}")
            entry = zipfile.ZipInfo(prefix + path.name)
            entry.create_system = 3
            entry.external_attr = (0o100755 if path.name == name else 0o100644) << 16
            archive.writestr(entry, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(stage) as archive:
        assert archive.testzip() is None
        assert not any("_CodeSignature" in name or "mobileprovision" in name for name in archive.namelist())
        verify(archive.read(prefix + name), plist)
        assert archive.getinfo(prefix + name).external_attr >> 16 == 0o100755
        for resource in ("index.html", "style.css", "app.js", "notices.json", "QUICKJS-LICENSE.txt",
                         "RUST-LICENSES.txt", "RUST-STANDARD-COPYRIGHT.html"):
            assert prefix + resource in archive.namelist()
    stage.replace(output)
    print(f"Verified unsigned iOS ARM64 IPA: {output} ({output.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main(*(Path(arg) for arg in sys.argv[1:]))
