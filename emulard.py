#!/usr/bin/env python3
"""Set up and run VIctory-NVIDIA in a private Proton prefix."""

import argparse
import fcntl
import hashlib
import os
from pathlib import Path
import platform
import shutil
import signal
import subprocess
import tempfile
import time
import urllib.request
import zipfile

GIB = 1024**3
MIN_DISK = 10 * GIB
MIN_RAM_KIB = 1_100_000
RUNNER = (
    "https://git.gtahub.st/github/trustno1-coder--VIctory-NVIDIA/releases/download/v2026.12.01.01-test/victory.exe",
    "8a3d250ac97aec235950368e0f4c26994a94333a5e7eb1a95de54756f1a41a51",
)
DXC = (
    "https://github.com/microsoft/DirectXShaderCompiler/releases/download/v1.9.2609/dxc_2026_09_29.zip",
    "ad31b1fc8443175d204f77a611fdb3ef2ec42759bdc2f1167368de24a4a7e7f1",
)
PROTON = (
    "https://github.com/GloriousEggroll/proton-ge-custom/releases/download/GE-Proton11-14/GE-Proton11-14-x86_64.tar.gz",
    "26bcea3324b68dee68bf6b9b005f4425cdb9c29872e126d790df5abfebe332a8",
)
RUNTIME = (
    "https://repo.steampowered.com/steamrt4/images/4.0.20261021.265997/SteamLinuxRuntime_4.tar.xz",
    "aa9dd1aab2173e65b631faae34b85e2c17fe323d941013154ddd2e1dce8a0910",
)
PROFILE = (
    "VICTORY_BVH_BUILDER=0",
    "VICTORY_TEXTURE_ROOM_PERCENT=65",
    "VICTORY_PIPELINE_WORKERS=2",
    "VICTORY_FILE_BACKED_PAGES=1",
    "VICTORY_TEXTURE_SOFT_MB=768",
    "VICTORY_TEXTURE_STAGE_MB=32",
    "VICTORY_SPARE_BLOCKS=0",
    "VICTORY_EXACT64=34992f2b65a789a5,7168dd781ca7efb9,71883e40620a567a",
)


def arguments():
    parser = argparse.ArgumentParser(
        description="Launch an existing Xbox game folder with VIctory-NVIDIA on Linux.",
        epilog="Bring your own game files. First launch downloads and verifies the runtime components.",
    )
    parser.add_argument("game", type=Path, nargs="?", help="directory containing game_scarlett_master.exe")
    parser.add_argument("--runner", type=Path, help="use a different VIctory-NVIDIA victory.exe")
    parser.add_argument("--steam", type=Path, help="optional Steam installation directory")
    parser.add_argument("--proton", type=Path, help="Proton directory, including an optional patched copy")
    parser.add_argument("--runtime", type=Path, help="SteamLinuxRuntime_4 directory")
    parser.add_argument("--dxc", type=Path, help="use a different directory of Windows DXC DLLs")
    parser.add_argument("--state", type=Path, help="private prefix, runtime copies, cache, and logs directory")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--setup", action="store_true", help="download and verify the runtime without launching the game")
    mode.add_argument("--preload", action="store_true", help="precompile shaders and recorded pipelines before starting the game")
    mode.add_argument("--check", action="store_true", help="verify prerequisites and the game's read-only mount")
    mode.add_argument("--smoke", action="store_true", help="start the runner's help screen without loading the game")
    return parser.parse_args()


def local_copy(source, destination, required):
    version = next((source / name for name in ("version", "VERSIONS.txt") if (source / name).is_file()), None)
    identity = f"{source}\n{version.read_text() if version else ''}"
    suffix = hashlib.sha256(identity.encode()).hexdigest()[:12]
    destination = destination.with_name(f"{destination.name}-{suffix}")
    if destination.exists():
        if not (destination / required).is_file():
            raise RuntimeError(f"Incomplete runtime copy at {destination}. Choose another --state directory.")
        return destination
    with tempfile.TemporaryDirectory(dir=destination.parent) as scratch:
        staging = Path(scratch) / "copy"
        subprocess.run(["cp", "-a", "--reflink=auto", "--", source, staging], check=True)
        staging.rename(destination)
    return destination


def download(asset, target):
    url, expected = asset
    print(f"Downloading {url.rsplit('/', 1)[-1]}", flush=True)
    digest = hashlib.sha256()
    request = urllib.request.Request(url, headers={"User-Agent": "Emulard/1.0"})
    with urllib.request.urlopen(request, timeout=60) as response, target.open("xb") as output:
        while chunk := response.read(1024 * 1024):
            output.write(chunk)
            digest.update(chunk)
    if digest.hexdigest() != expected:
        raise RuntimeError(f"Checksum mismatch for {url.rsplit('/', 1)[-1]}")


def install_asset(dependencies, name, asset, required, archive_root=None):
    destination = dependencies / f"{name}-{asset[1][:12]}"
    if all((destination / entry).is_file() for entry in required):
        return destination
    if destination.exists():
        raise RuntimeError(f"Incomplete dependency at {destination}. Choose another --state directory.")
    with tempfile.TemporaryDirectory(dir=dependencies) as temporary:
        staging = Path(temporary)
        archive = staging / "download"
        download(asset, archive)
        if archive_root:
            subprocess.run(["tar", "--extract", "--file", archive, "--directory", staging,
                            "--no-same-owner"], check=True)
            payload = staging / archive_root
        else:
            payload = staging / "payload"
            payload.mkdir()
            if name == "dxc":
                with zipfile.ZipFile(archive) as package:
                    for item in package.namelist():
                        path = item.replace("\\", "/")
                        leaf = path.rsplit("/", 1)[-1]
                        if path in ("bin/x64/dxcompiler.dll", "bin/x64/dxil.dll") or (
                            "/" not in path and path.startswith(("LICENSE-", "LICENCE-"))
                        ):
                            (payload / leaf).write_bytes(package.read(item))
            else:
                archive.rename(payload / "victory.exe")
        if any(not (payload / entry).is_file() for entry in required):
            raise RuntimeError(f"The {name} download is missing required files.")
        payload.rename(destination)
    return destination


def read_only_command(bwrap, game):
    return [str(bwrap), "--die-with-parent", "--unshare-net", "--ro-bind", "/", "/",
            "--ro-bind", str(game), str(game)]


def check_mount(bwrap, game):
    command = read_only_command(bwrap, game) + ["--proc", "/proc", "--", "/bin/cat", "/proc/self/mountinfo"]
    escaped = str(game).replace("\\", "\\134").replace(" ", "\\040").replace("\t", "\\011").replace("\n", "\\012")
    mounts = subprocess.check_output(command, text=True).splitlines()
    if not any(row[4] == escaped and "ro" in row[5].split(",") for row in map(str.split, mounts)):
        raise RuntimeError("The game's read-only bind mount could not be verified.")


def windows_path(path):
    return "Z:" + str(path).replace("/", "\\")


def available_ram():
    with open("/proc/meminfo", encoding="ascii") as meminfo:
        for line in meminfo:
            if line.startswith("MemAvailable:"):
                return int(line.split()[1])
    raise RuntimeError("Linux did not report available memory.")


def supervise(command, env, log_path, state, smoke):
    low_samples = 0
    started = time.monotonic()
    with log_path.open("xb") as output:
        process = subprocess.Popen(command, env=env, stdout=output,
                                   stderr=subprocess.STDOUT, start_new_session=True)
        try:
            while process.poll() is None:
                low_samples = low_samples + 1 if available_ram() < MIN_RAM_KIB else 0
                if low_samples >= 2:
                    raise RuntimeError("Stopped because available RAM fell below roughly 1 GiB.")
                if shutil.disk_usage(state).free < MIN_DISK:
                    raise RuntimeError("Stopped because the launcher state filesystem has less than 10 GiB free.")
                if smoke and time.monotonic() - started > 90:
                    raise RuntimeError("Timed out waiting for the runner's help screen.")
                time.sleep(1)
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
    if process.returncode:
        raise RuntimeError(f"Proton exited with status {process.returncode}. See {log_path}")
    if smoke:
        if "Usage:" not in log_path.read_text(errors="replace"):
            raise RuntimeError(f"The runner did not show its help screen. See {log_path}")
        print("Proton started the runner successfully.")


def main():
    args = arguments()
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise RuntimeError("Emulard requires 64-bit x86 Linux.")
    for tool in ("tar", "bash", *(("cp",) if args.proton or args.runtime else ())):
        if shutil.which(tool) is None:
            raise RuntimeError(f"Required Linux tool is missing: {tool}")
    for name in ("game", "runner", "steam", "proton", "runtime", "dxc"):
        path = getattr(args, name)
        if path is not None:
            setattr(args, name, path.expanduser().resolve())
    game = args.game
    if not args.setup and game is None:
        raise RuntimeError("Pass the path to your Xbox game folder, or run with --setup to download the dependencies.")
    if args.steam and not args.steam.is_dir():
        raise RuntimeError(f"Steam directory is missing: {args.steam}")
    state_default = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "emulard"
    state = (args.state or state_default).expanduser().resolve()
    if game and (state == game or game in state.parents or state in game.parents):
        raise RuntimeError("The launcher state must be separate from the original game folder.")
    for path, entries in (
        (game, ("game_scarlett_master.exe",)),
        (args.runner, ()),
        (args.proton, ("proton",)),
        (args.runtime, ("_v2-entry-point",)),
        (args.dxc, ("dxcompiler.dll", "dxil.dll")),
    ):
        if path is not None:
            for file in (tuple(path / entry for entry in entries) or (path,)):
                if not file.is_file():
                    raise RuntimeError(f"Required file is missing: {file}")

    state.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(state).free < MIN_DISK:
        raise RuntimeError("The launcher state filesystem needs at least 10 GiB free.")
    with (state / "launch.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError(f"This launcher state is already in use: {state}") from None
        dependencies = state / "dependencies"
        dependencies.mkdir(exist_ok=True)
        runner = args.runner or install_asset(dependencies, "victory", RUNNER, ("victory.exe",)) / "victory.exe"
        dxc = args.dxc or install_asset(dependencies, "dxc", DXC, ("dxcompiler.dll", "dxil.dll"))
        proton = (
            local_copy(args.proton, state / "proton", "proton") if args.proton else
            install_asset(dependencies, "proton", PROTON, ("proton",), "GE-Proton11-14-x86_64")
        )
        runtime = (
            local_copy(args.runtime, state / "steam-runtime", "_v2-entry-point") if args.runtime else
            install_asset(dependencies, "steam-runtime", RUNTIME, ("_v2-entry-point",), "SteamLinuxRuntime_4")
        )
        if args.setup:
            print(f"Runtime components ready in {state}")
            return
        bundled_bwrap = runtime / "pressure-vessel/libexec/steam-runtime-tools-0/srt-bwrap"
        bwrap = bundled_bwrap if bundled_bwrap.is_file() else shutil.which("bwrap")
        if not bwrap:
            raise RuntimeError("Could not find bubblewrap in the runtime or on this system.")
        check_mount(bwrap, game)
        if args.check:
            print(f"Runtime components ready. Game directory verified read-only: {game}")
            return
        steam = args.steam or state / "steam-client"
        steam.mkdir(exist_ok=True)
        run(args, game, runner, dxc, steam, proton, runtime, state, bwrap)


def run(args, game, runner, dxc, steam, proton, runtime, state, bwrap):
    compatdata = state / f"compatdata-{proton.name}"
    for name in ("cache", "data", "tmp", "logs"):
        (state / name).mkdir(parents=True, exist_ok=True)
    drive = compatdata / "pfx/dosdevices/g:"
    drive.parent.mkdir(parents=True, exist_ok=True)
    if drive.is_symlink() and drive.resolve() != game:
        raise RuntimeError("This prefix is mapped to another game folder. Choose another --state directory.")
    if not drive.is_symlink():
        drive.symlink_to(game, target_is_directory=True)
    env = dict(os.environ,
               STEAM_COMPAT_CLIENT_INSTALL_PATH=str(steam),
               STEAM_COMPAT_DATA_PATH=str(compatdata),
               STEAM_COMPAT_INSTALL_PATH=str(game),
               STEAM_COMPAT_MOUNTS=f"{state}:{game}:{runner.parent}:{dxc}",
               WINEDLLOVERRIDES="d3d12,d3d12core,dxgi=n;d3dcompiler_47=n,b",
               VKD3D_DISABLE_EXTENSIONS="VK_NV_raw_access_chains",
               VKD3D_SHADER_CACHE_PATH=str(state / "cache"),
               __GL_SHADER_DISK_CACHE_PATH=str(state / "cache"),
               XDG_CACHE_HOME=str(state / "cache"),
               VICTORY_GAME_DIR="G:\\",
               VICTORY_DATA_DIR=windows_path(state / "data"),
               VICTORY_CACHE_DIR=windows_path(state / "cache"))
    runner_args = ["--help"] if args.smoke else [
        "play", "G:\\game_scarlett_master.exe", "--series-s", "--res", "1080to1440",
        "--dlss", "off", "--no-framegen-ready", "--fps", "30",
        *(arg for setting in PROFILE for arg in ("--set", setting)),
    ]
    if not args.smoke:
        runner_args.extend(("--set", f"VICTORY_DXC={windows_path(dxc)}"))
    if args.preload:
        runner_args.extend(("--preload", "--set", "VICTORY_PRELOAD_JOBS=2"))
    command = read_only_command(bwrap, game) + [
        "--dev-bind", "/dev", "/dev", "--proc", "/proc", "--bind", str(state), str(state),
        "--bind", str(state / "tmp"), "/tmp", "--ro-bind-try", "/tmp/.X11-unix", "/tmp/.X11-unix",
        "--chdir", str(game), "--", str(runtime / "_v2-entry-point"), "--verb=run", "--",
        "/bin/bash", "-c", '''
            proton=$1
            shift
            if [[ ! -f "$STEAM_COMPAT_DATA_PATH/version" ]]; then
                "$proton" getcompatpath "$1" >/dev/null || exit
            fi
            exec "$proton" runinprefix "$@"
        ''', "proton-launch", str(proton / "proton"), str(runner), *runner_args,
    ]
    log = state / "logs" / f"run-{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}.log"
    print(f"Run log: {log}", flush=True)
    supervise(command, env, log, state, args.smoke)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.CalledProcessError, zipfile.BadZipFile) as error:
        raise SystemExit(f"Launcher: {error}") from None
    except KeyboardInterrupt:
        raise SystemExit(130) from None
