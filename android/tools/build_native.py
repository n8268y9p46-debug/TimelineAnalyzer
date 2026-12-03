"""Compile the shared QuickJS bridge with the Android NDK."""

import hashlib
import os
from pathlib import Path
from shutil import copyfile
import subprocess
import sys
import tarfile
import tempfile


def main(sdk, source, output):
    prebuilt = sdk / "ndk" / "28.2.13676358" / "toolchains/llvm/prebuilt"
    tag = "windows-x86_64" if os.name == "nt" else (
        "darwin-x86_64" if sys.platform == "darwin" else "linux-x86_64")
    llvm = prebuilt / tag
    compiler = llvm / "bin" / ("clang.exe" if os.name == "nt" else "clang")
    archive = source / "quickjs-0.18.0.tar.gz"
    if hashlib.sha256(archive.read_bytes()).hexdigest() != (
            "28bcd89aa3683fd2a946537e5ce3f11cc46b5cbf3383c7561aaef3df5ff9f1dd"):
        raise ValueError("Unexpected QuickJS-ng source archive")
    # Stage source and build files outside Unicode Windows paths used by the Android NDK tools.
    staging_root = os.environ.get("TIMELINE_ANDROID_NATIVE_TEMP")
    with tempfile.TemporaryDirectory(prefix="timeline-qjs-", dir=staging_root) as temporary:
        work = Path(temporary)
        wrapper = work / "script.c"
        copyfile(source / wrapper.name, wrapper)
        with tarfile.open(archive) as packed:
            packed.extractall(work, filter="data")
        vendor = work / "quickjs-0.18.0"
        sources = [vendor / name for name in ("quickjs.c", "libregexp.c", "libunicode.c", "dtoa.c")]
        variants = {"arm64-v8a": "aarch64-linux-android26", "x86_64": "x86_64-linux-android26"}
        for abi, triple in variants.items():
            library = work / (abi + ".so")
            subprocess.run([
                str(compiler), f"--target={triple}", f"--sysroot={llvm / 'sysroot'}",
                "-shared", "-fPIC", "-O2", "-std=gnu11", "-fvisibility=hidden",
                "-DQUICKJS_NG_BUILD", "-D_GNU_SOURCE", "-I", str(vendor),
                str(wrapper), *map(str, sources), "-lm", "-Wl,-soname,libtimeline_js.so",
                "-o", str(library),
            ], check=True)
            target = output / abi
            target.mkdir(parents=True, exist_ok=True)
            copyfile(library, target / "libtimeline_js.so")


if __name__ == "__main__":
    main(*(Path(argument) for argument in sys.argv[1:]))
