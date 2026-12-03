"""Link the shared Rust analyzer and QuickJS into the Android JNI backend."""

import os
from pathlib import Path
from shutil import which
import subprocess
import sys
import tempfile


def main(sdk, ios, quickjs, jni, assets, target):
    env = os.environ.copy()
    toolchain = ios / "build/cargo/bin/cargo.exe"
    cargo = env.get("TIMELINE_CARGO") or (str(toolchain) if toolchain.is_file() else which("cargo"))
    if not cargo:
        raise ValueError("Rust cargo is required")
    if Path(cargo) == toolchain:
        env.update(CARGO_HOME=str(ios / "build/cargo"), RUSTUP_HOME=str(ios / "build/rustup"))
    env["CARGO_TARGET_DIR"] = str(target)
    llvm = sdk / "ndk/28.2.13676358/toolchains/llvm/prebuilt/windows-x86_64"
    clang = llvm / "bin/clang.exe"
    manifest = ios / "core/Cargo.toml"
    source = Path(__file__).with_name("rust_jni.c")
    sysroot = subprocess.check_output([str(Path(cargo).with_name("rustc.exe")), "--print", "sysroot"],
                                      encoding="utf-8", env=env).strip()
    subprocess.run([cargo, "fetch", "--locked", "--manifest-path", str(manifest)], check=True, env=env)
    subprocess.run([sys.executable, "-B", str(ios / "tools/prepare.py"), str(assets), sysroot], check=True, env=env)
    variants = {"arm64-v8a": "aarch64-linux-android", "x86_64": "x86_64-linux-android"}
    with tempfile.TemporaryDirectory(prefix="timeline-rust-jni-") as directory:
        workspace = Path(directory)
        for abi, triple in variants.items():
            subprocess.run([cargo, "build", "--locked", "--release", "--target", triple, "--features",
                            "quickjs", "--manifest-path", str(manifest)], check=True, env=env)
            archive = target / triple / "release/libtimeline_core.a"
            output = jni / abi / "libtimeline_rust.so"
            output.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run([str(clang), f"--target={triple}26", f"--sysroot={llvm / 'sysroot'}",
                            "-O2", "-shared", "-fPIC", "-Wl,--no-undefined", "-Wl,--exclude-libs,ALL",
                            "-Wl,-z,max-page-size=16384", "-Wl,-soname,libtimeline_rust.so",
                            str(source), str(archive), "-L", str(quickjs / abi), "-ltimeline_js", "-llog",
                            "-ldl", "-lm", "-o", str(workspace / output.name)], check=True)
            output.write_bytes((workspace / output.name).read_bytes())


if __name__ == "__main__":
    main(*(Path(value) for value in sys.argv[1:]))
