param(
    [string]$KxRoot = "D:/KXBuild",
    [string]$Python = "python",
    [string]$Cargo = "cargo"
)

$ErrorActionPreference = 'Stop'
$env:MIMALLOC_DISABLE_REDIRECT = '1'
$env:KXBUILD_HOME = $KxRoot
$env:IPHONEOS_DEPLOYMENT_TARGET = '15.0'
$KxRoot = (Resolve-Path -LiteralPath $KxRoot).Path
$toolchain = Join-Path $KxRoot 'Developer/Toolchains/6.4.0+NoAsserts/usr/bin'
$env:Path = "$KxRoot/bin;$toolchain;$KxRoot/Developer/Runtimes/6.4.0/usr/bin;" + $env:Path

function Invoke-Checked($Executable, [string[]]$Arguments) {
    & $Executable @Arguments
    if ($LASTEXITCODE) { throw "$Executable failed with exit code $LASTEXITCODE" }
}

$project = $PSScriptRoot
$desktop = Get-ChildItem -LiteralPath (Split-Path -Parent $project) -Directory -Filter '02_*SimHistoryAnalyzer' | Select-Object -First 1
if (!$desktop) { throw 'Desktop parser and QuickJS sources are required next to the iOS project' }
$localCargo = Join-Path $project 'build/cargo/bin/cargo.exe'
if ($Cargo -eq 'cargo' -and (Test-Path -LiteralPath $localCargo)) {
    $Cargo = $localCargo
    $env:CARGO_HOME = Join-Path $project 'build/cargo'
    $env:RUSTUP_HOME = Join-Path $project 'build/rustup'
}
$sdk = & (Join-Path $KxRoot 'bin/xcrun.exe') --sdk iphoneos --show-sdk-path
if ($LASTEXITCODE -or !(Test-Path -LiteralPath $sdk)) { throw 'The local KXBuild iPhoneOS SDK is unavailable' }
$work = New-Item -ItemType Directory -Force -Path (Join-Path $project ('build/ios-' + [Guid]::NewGuid().ToString('N')))
$app = New-Item -ItemType Directory -Force -Path (Join-Path $work.FullName 'Payload/TimelineAnalyzer.app')
$manifest = Join-Path $project 'core/Cargo.toml'
$cargoBin = Split-Path -Parent (Get-Command $Cargo).Source
$sysroot = & (Join-Path $cargoBin 'rustc.exe') --print sysroot
if ($LASTEXITCODE) { throw 'Unable to locate the Rust toolchain' }
Invoke-Checked $Cargo @('fetch', '--locked', '--target', 'aarch64-apple-ios', '--manifest-path', $manifest)
Invoke-Checked $Python @('-B', (Join-Path $project 'tools/prepare.py'), $app.FullName, $sysroot)
Invoke-Checked $Cargo @('build', '--locked', '--release', '--target', 'aarch64-apple-ios', '--features',
    'quickjs', '--manifest-path', $manifest)

$archive = Join-Path $desktop.FullName 'native/quickjs-0.18.0.tar.gz'
if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ine '28bcd89aa3683fd2a946537e5ce3f11cc46b5cbf3383c7561aaef3df5ff9f1dd') {
    throw 'Unexpected QuickJS-ng archive'
}
Invoke-Checked 'tar' @('-xf', $archive, '-C', $work.FullName)
$quickjs = Join-Path $work.FullName 'quickjs-0.18.0'
$clang = Join-Path $toolchain 'clang.exe'
$target = @('-target', 'arm64-apple-ios15.0', '-isysroot', $sdk)
$sources = @('quickjs.c','libunicode.c','libregexp.c','dtoa.c') | ForEach-Object { Join-Path $quickjs $_ }
$sources += Join-Path $desktop.FullName 'native/script.c'
$objects = foreach ($source in $sources) {
    $object = Join-Path $work.FullName ([IO.Path]::GetFileNameWithoutExtension($source) + '.o')
    Invoke-Checked $clang ($target + @('-std=gnu11','-O2','-DQUICKJS_NG_BUILD',"-I$quickjs",'-c',$source,'-o',$object))
    $object
}
$native = Join-Path $work.FullName 'main.o'
Invoke-Checked $clang ($target + @('-fobjc-arc','-O2','-c',(Join-Path $project 'app/main.m'),'-o',$native))
$rust = Join-Path $project 'core/target/aarch64-apple-ios/release/libtimeline_core.a'
$linker = Join-Path $toolchain 'ld64.lld.exe'
$exe = Join-Path $app.FullName 'TimelineAnalyzer'
Invoke-Checked $clang ($target + @("--ld-path=$linker",'-Wl,-no_adhoc_codesign','-Wl,-dead_strip',$native,$rust) +
    $objects + @('-framework','UIKit','-framework','Foundation','-framework','WebKit',
    '-framework','UniformTypeIdentifiers','-framework','Security','-framework','CoreGraphics','-liconv','-o',$exe))

Copy-Item -Path (Join-Path $project 'app/web/*') -Destination $app.FullName
Copy-Item -LiteralPath (Join-Path $project 'app/Info.plist'),(Join-Path $desktop.FullName 'assets/QUICKJS-LICENSE.txt') -Destination $app.FullName
$ipa = Join-Path $project 'dist/TimelineAnalyzer-iOS-1.1.3-arm64-unsigned.ipa'
Invoke-Checked $Python @('-B',(Join-Path $project 'tools/package.py'),$app.FullName,$ipa,(Join-Path $desktop.FullName 'assets/icon.png'))
