"""Build Genome Hub: the viewer (Svelte + DuckDB-WASM) embedded in a tiny Go launcher.

Outputs:
  ~/Applications/Genome Hub.app   macOS, universal: a Swift window (launcher/macos/GenomeHub.swift) around the
                                  Go launcher, which serves the viewer and the local results (ADR-029)
  <out>/Genome Hub.exe            Windows x64, only with --windows (untested)

Work happens in an internal scratch directory because exFAT drives cannot hold the symlinks
that npm needs. Usage:  pixi run build-dashboard [--out DIR] [--skip-npm]
"""

from __future__ import annotations

import argparse
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
APP_NAME = "Genome Hub"
BUNDLE_ID = "io.github.daniel-beachy.genome-hub"


def run(cmd: list[str], cwd: Path, env: dict | None = None) -> None:
    print("  $", " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=cwd, check=True, env={**os.environ, **(env or {})})


def sync(src: Path, dst: Path, *exclude: str) -> None:
    args = ["rsync", "-a", "--delete", "--exclude", "._*", "--exclude", ".DS_Store"]
    for e in exclude:
        args += ["--exclude", e]
    run([*args, f"{src}/", f"{dst}/"], cwd=REPO)


def version() -> str:
    try:
        out = subprocess.run(["git", "describe", "--always", "--dirty"], cwd=REPO, capture_output=True, text=True)
        return out.stdout.strip() or "dev"
    except OSError:
        return "dev"


def icon_png(scratch: Path) -> Path:
    """Render the app icon (padded favicon) to a 1024 px PNG using macOS sips."""
    svg = (REPO / "viewer/public/favicon.svg").read_text().replace('viewBox="0 0 32 32"', 'viewBox="-3.5 -3.5 39 39"')
    src = scratch / "icon.svg"
    src.write_text(svg)
    png = scratch / "icon.png"
    subprocess.run(
        ["sips", "-s", "format", "png", "-Z", "1024", str(src), "--out", str(png)], check=True, capture_output=True
    )
    return png


def sync_paths() -> dict:
    try:
        sys.path.insert(0, str(REPO / "src"))
        from wgs.config import load_config

        cfg = load_config()
        pixi = shutil.which("pixi") or "/opt/homebrew/bin/pixi"
        return {"GHRepo": str(REPO), "GHWorkspace": str(cfg.workspace), "GHPixi": pixi}
    except Exception as exc:  # no local config: the app still works, without Sync
        print(f"  (no Sync button: {exc})")
        return {}


def build(out_dir: Path, skip_npm: bool, windows: bool = False) -> None:
    scratch = Path(tempfile.gettempdir()) / "wgs-build"
    scratch.mkdir(exist_ok=True)
    viewer, launcher = scratch / "viewer", scratch / "launcher"
    print("1/4 Sync sources to", scratch)
    sync(REPO / "viewer", viewer, "node_modules", "dist")
    sync(REPO / "docs", scratch / "docs")
    sync(REPO / "launcher", launcher, "app", "bin", "*.syso")

    print("2/4 Build the viewer")
    if not skip_npm or not (viewer / "node_modules").exists():
        run(
            ["npm", "ci" if (viewer / "package-lock.json").exists() else "install", "--no-audit", "--no-fund"],
            cwd=viewer,
        )
        shutil.copy2(viewer / "package-lock.json", REPO / "viewer/package-lock.json")
    run(["npx", "svelte-check", "--threshold", "error"], cwd=viewer)
    app_dir = launcher / "app"
    shutil.rmtree(app_dir, ignore_errors=True)
    run(
        ["npx", "vite", "build", "--emptyOutDir", "--logLevel", "warn"],
        cwd=viewer,
        env={"WGS_VIEWER_OUT": str(app_dir)},
    )

    print("3/4 Compile the launcher")
    ver = version()
    ldflags = f"-s -w -X main.version={ver}"
    bins = launcher / "bin"
    shutil.rmtree(bins, ignore_errors=True)
    bins.mkdir()
    png = icon_png(scratch)
    # Windows icon + manifest via a .syso resource (best effort: needs the go-winres module).
    try:
        run(
            [
                "go",
                "run",
                "github.com/tc-hib/go-winres@v0.3.3",
                "simply",
                "--icon",
                str(png),
                "--manifest",
                "gui",
                "--product-name",
                APP_NAME,
                "--file-description",
                APP_NAME,
                "--arch",
                "amd64",
            ],
            cwd=launcher,
        )
    except subprocess.CalledProcessError:
        print("  (no Windows icon: go-winres unavailable)")
    gobuild = ["go", "build", "-trimpath", "-ldflags"]
    run(
        [*gobuild, ldflags + " -H windowsgui", "-o", str(bins / "win-amd64.exe")],
        cwd=launcher,
        env={"GOOS": "windows", "GOARCH": "amd64", "CGO_ENABLED": "0"},
    )
    for f in launcher.glob("*.syso"):
        f.unlink()
    for arch in ("arm64", "amd64"):
        run(
            [*gobuild, ldflags, "-o", str(bins / f"mac-{arch}")],
            cwd=launcher,
            env={"GOOS": "darwin", "GOARCH": arch, "CGO_ENABLED": "0"},
        )
    run(
        ["lipo", "-create", "-output", str(bins / "mac-universal"), str(bins / "mac-arm64"), str(bins / "mac-amd64")],
        cwd=bins,
    )

    print("4/4 Package into", out_dir)
    # The app is a small Swift window (launcher/macos/GenomeHub.swift, like the other hubs' apps) that starts the
    # Go launcher bundled beside it and shows the dashboard in Safari's engine.
    swift = scratch / "swift"
    shutil.rmtree(swift, ignore_errors=True)
    swift.mkdir()
    for arch in ("arm64", "x86_64"):
        run(["xcrun", "swiftc", "-O", "-swift-version", "5", "-target", f"{arch}-apple-macos13.0",
             str(REPO / "launcher/macos/GenomeHub.swift"), "-o", str(swift / f"GenomeHub-{arch}")], cwd=swift)
    run(["lipo", "-create", "-output", str(swift / "GenomeHub"), str(swift / "GenomeHub-arm64"),
         str(swift / "GenomeHub-x86_64")], cwd=swift)
    iconset = swift / "AppIcon.iconset"
    run([str(swift / "GenomeHub"), "--make-icon", str(iconset)], cwd=swift)
    run(["iconutil", "-c", "icns", str(iconset), "-o", str(swift / "AppIcon.icns")], cwd=swift)

    bundle = scratch / f"{APP_NAME}.app"
    shutil.rmtree(bundle, ignore_errors=True)
    (bundle / "Contents/MacOS").mkdir(parents=True)
    (bundle / "Contents/Resources").mkdir()
    shutil.copy2(swift / "GenomeHub", bundle / "Contents/MacOS/GenomeHub")
    shutil.copy2(bins / "mac-universal", bundle / "Contents/MacOS/genome-dashboard")
    shutil.copy2(swift / "AppIcon.icns", bundle / "Contents/Resources/AppIcon.icns")
    with open(bundle / "Contents/Info.plist", "wb") as fh:
        plistlib.dump(
            {
                "CFBundleName": APP_NAME,
                "CFBundleDisplayName": APP_NAME,
                "CFBundleIdentifier": BUNDLE_ID,
                "CFBundleExecutable": "GenomeHub",
                "CFBundleIconFile": "AppIcon",
                "CFBundlePackageType": "APPL",
                "CFBundleShortVersionString": "0.2.0",
                "CFBundleVersion": ver,
                "LSMinimumSystemVersion": "13.0",
                "LSApplicationCategoryType": "public.app-category.medical",
                "NSHighResolutionCapable": True,
                # For the dashboard's Sync button (ADR-030 addendum): where to run `wgs refresh`, and the drive
                # folder whose presence means the raw data is plugged in.
                **sync_paths(),
            },
            fh,
        )
    run(
        ["codesign", "--force", "--deep", "--sign", "-", str(bundle)], cwd=scratch
    )  # ad-hoc signature (required on Apple Silicon)

    out_dir.mkdir(parents=True, exist_ok=True)
    dest_app = out_dir / f"{APP_NAME}.app"
    shutil.rmtree(dest_app, ignore_errors=True)
    # exFAT can't store macOS extended attributes; ditto writes them as ._ files, which is fine.
    run(["ditto", "--norsrc", str(bundle), str(dest_app)], cwd=scratch)
    outputs = [dest_app]
    if windows:
        shutil.copy2(bins / "win-amd64.exe", out_dir / f"{APP_NAME}.exe")
        outputs.append(out_dir / f"{APP_NAME}.exe")
    for p in outputs:
        size = sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) if p.is_dir() else p.stat().st_size
        print(f"  {p}  ({size / 1e6:.1f} MB)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument(
        "--out",
        type=Path,
        default=Path.home() / "Applications",
        help="where to put the app (default: ~/Applications)",
    )
    ap.add_argument("--windows", action="store_true", help="also copy the (untested) Windows .exe to --out")
    ap.add_argument("--skip-npm", action="store_true", help="reuse installed node_modules")
    a = ap.parse_args()
    if sys.platform != "darwin":
        sys.exit("The build script currently runs on macOS (it packages the .app with lipo/codesign/iconutil).")
    build(a.out.resolve(), a.skip_npm, a.windows)


if __name__ == "__main__":
    main()
