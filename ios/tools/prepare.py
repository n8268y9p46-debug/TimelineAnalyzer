"""Export the existing parser rules and publication notices into the iOS build."""

import hashlib
import json
import os
from pathlib import Path
from shutil import copyfile
import sys
from tempfile import NamedTemporaryFile
import tomllib

root = Path(__file__).resolve().parents[1]
source = next(root.parent.glob("02_*SimHistoryAnalyzer"))
sys.path.insert(0, str(source))
import app
import core_patch
import i18n
import langpacks
import notice
import startup
import script_rules


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, encoding="utf-8", mode="w", delete=False) as stage:
        json.dump(data, stage, ensure_ascii=False)
    Path(stage.name).replace(path)


def encode_rules(rules):
    return [[keyword, cat, rx.pattern] for keyword, cat, rx in rules]


def rust_licenses(resources, sysroot):
    lock = tomllib.loads((root / "core/Cargo.lock").read_text(encoding="utf-8"))
    registry = Path(os.environ.get("CARGO_HOME", Path.home() / ".cargo")) / "registry/src"
    sections = ["Rust dependencies\nStandard library: RUST-STANDARD-COPYRIGHT.html (included in this package)."]
    for package in lock["package"]:
        if not package.get("source", "").startswith("registry+"):
            continue
        name = f'{package["name"]}-{package["version"]}'
        crate = next(registry.glob(f"*/{name}"))
        licenses = [file for file in sorted(crate.iterdir()) if file.is_file()
                    and file.name.startswith(("LICENSE", "COPYING", "UNLICENSE", "NOTICE"))]
        if not licenses:
            raise ValueError(f"Missing license for {name}")
        sections.append(name + "\n" + f'https://crates.io/crates/{package["name"]}/{package["version"]}')
        sections.extend(f"{file.name}\n{file.read_text(encoding='utf-8')}" for file in licenses)
    text = "\n\n".join(sections)
    (resources / "RUST-LICENSES.txt").write_text(text, encoding="utf-8")
    copyfile(sysroot / "share/doc/rust/COPYRIGHT-library.html", resources / "RUST-STANDARD-COPYRIGHT.html")
    return text


def main(resources, sysroot=None):
    write(root / "core/src/rules.json", {
        "zh": encode_rules(app.RULES),
        "en": encode_rules(langpacks.EN_RULES),
        "fr": encode_rules(langpacks.FR_RULES),
        "names": [app.ORD_RE.pattern, app.NOORD_RE.pattern,
                  r"^(" + langpacks._EN_ORD_RE + r")?\s*(" + langpacks.POL_EN + r")\s+of\s+(.+)$",
                  r"^(" + langpacks._ORD_FR + r")?\s*(" + langpacks.POL_FR + r")\s+d[eu]\s+(.+)$"],
        "ordinals": langpacks.EN_ORD,
        "repair": {name.removeprefix("P_"): regex.pattern
                   for name, regex in vars(core_patch).items() if name.startswith("P_")},
    })
    translation = "AI 翻译，如有不准请您反馈；如因翻译问题导致冒犯，绝非作者本意，提前向您致歉。"
    audit = hashlib.sha256(startup.txt("zh").encode()).hexdigest() == startup._H1
    license_text = (source / "assets/QUICKJS-LICENSE.txt").read_text(encoding="utf-8")
    if sysroot is not None:
        license_text += "\n\n" + rust_licenses(resources, sysroot)
    write(resources / "notices.json", {
        "notice": {lang: notice.NOTICE[lang] + ("" if lang == "zh" else
                   "\n\n" + translation + "\n" + i18n.get(lang, translation))
                   for lang in ("zh", "en", "fr")},
        "help": notice.TIP,
        "warning": {lang: startup.txt(lang) for lang in ("zh", "en", "fr")},
        "warningLabels": {lang: startup.label(lang) for lang in ("zh", "en", "fr")},
        "license": license_text,
        "translations": i18n._TR,
        "androidTranslations": {lang: script_rules.ui_strings(lang) for lang in ("zh","en","fr")},
        "headers": [app.COLS_ENT, app.COLS_REST, app.COLS_DEAD, app.COLS_CAT],
        "scriptExample": script_rules.EXAMPLE,
        "scriptHelp": script_rules.HELP,
        "valid": audit,
    })


if __name__ == "__main__":
    main(*(Path(arg) for arg in sys.argv[1:]))
