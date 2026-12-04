#!/usr/bin/env python3
"""Run a supplied VIctory-NVIDIA build in a private Proton prefix."""

import argparse
import fcntl
import hashlib
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import time

GIB = 1024**3
MIN_DISK = 10 * GIB
MIN_RAM_KIB = 1_100_000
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
        epilog="Bring your own VIctory-NVIDIA build and game files. No firmware, driver, or Steam changes are required.",
    )
    parser.add_argument("game", type=Path, help="directory containing game_scarlett_master.exe")
    parser.add_argument("--runner", type=Path, required=True, help="path to VIctory-NVIDIA victory.exe")
    parser.add_argument("--steam", type=Path, help="Steam installation directory")
    parser.add_argument("--proton", type=Path, help="Proton directory, including an optional patched copy")
    parser.add_argument("--runtime", type=Path, help="SteamLinuxRuntime_4 directory")
    parser.add_argument("--dxc", type=Path, help="Windows DXC directory with dxcompiler.dll and dxil.dll (required for play)")
    parser.add_argument("--state", type=Path, help="private prefix, runtime copies, cache, and logs directory")
    mode = parser.add_mutually_exclusive_group()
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


def read_only_command(game):
    return ["bwrap", "--die-with-parent", "--unshare-net", "--ro-bind", "/", "/",
            "--ro-bind", str(game), str(game)]


def check_mount(game):
    command = read_only_command(game) + ["--", "findmnt", "-n", "-o", "OPTIONS", "--target", str(game)]
    options = subprocess.check_output(command, text=True).strip().split(",")
    if "ro" not in options:
        raise RuntimeError("The game's read-only bind mount could not be verified.")


def windows_path(path):
    return "Z:" + str(path).replace("/", "\\")


def available_ram():
    with open("/proc/meminfo", encoding="ascii") as meminfo:
        for line in meminfo:
            if line.startswith("MemAvailable:"):
                return int(line.split()[1])
    raise RuntimeError("Linux did not report available memory.")


def steam_installation(explicit):
    if explicit:
        return explicit.expanduser().resolve()
    for relative in (".local/share/Steam", ".steam/steam",
                     ".var/app/com.valvesoftware.Steam/data/Steam"):
        candidate = Path.home() / relative
        if (candidate / "steamapps").is_dir():
            return candidate.resolve()
    raise RuntimeError("Steam was not found in the usual locations. Pass its path with --steam.")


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
    for tool in ("bwrap", "findmnt", "cp"):
        if shutil.which(tool) is None:
            raise RuntimeError(f"Required Linux tool is missing: {tool}")
    game = args.game.expanduser().resolve()
    runner = args.runner.expanduser().resolve()
    steam = steam_installation(args.steam)
    common = steam / "steamapps/common"
    proton = (args.proton or common / "Proton - Experimental").expanduser().resolve()
    runtime = (args.runtime or common / "SteamLinuxRuntime_4").expanduser().resolve()
    state_default = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "gta6-proton"
    state = (args.state or state_default).expanduser().resolve()
    for path in (game / "game_scarlett_master.exe", runner, proton / "proton", runtime / "_v2-entry-point"):
        if not path.is_file():
            raise RuntimeError(f"Required file is missing: {path}")
    if not args.dxc and not args.smoke:
        raise RuntimeError("Pass --dxc with a Windows DXC folder. The fresh Proton prefix needs it to render the interface.")
    if args.dxc:
        args.dxc = args.dxc.expanduser().resolve()
        for dll in ("dxcompiler.dll", "dxil.dll"):
            if not (args.dxc / dll).is_file():
                raise RuntimeError(f"Required file is missing: {args.dxc / dll}")
    if state == game or game in state.parents or state in game.parents:
        raise RuntimeError("The launcher state must be separate from the original game folder.")
    check_mount(game)
    if args.check:
        print(f"Prerequisites found. Game directory verified read-only: {game}")
        return

    state.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(state).free < MIN_DISK:
        raise RuntimeError("The launcher state filesystem needs at least 10 GiB free.")
    with (state / "launch.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError(f"This launcher state is already in use: {state}") from None
        run(args, game, runner, steam, proton, runtime, state)


def run(args, game, runner, steam, proton, runtime, state):
    proton = local_copy(proton, state / "proton", "proton")
    runtime = local_copy(runtime, state / "steam-runtime", "_v2-entry-point")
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
               STEAM_COMPAT_MOUNTS=f"{state}:{game}:{runner.parent}",
               WINEDLLOVERRIDES="d3d12,d3d12core,dxgi=n;d3dcompiler_47=n,b",
               VKD3D_DISABLE_EXTENSIONS="VK_NV_raw_access_chains",
               VKD3D_SHADER_CACHE_PATH=str(state / "cache"),
               __GL_SHADER_DISK_CACHE_PATH=str(state / "cache"),
               XDG_CACHE_HOME=str(state / "cache"),
               VICTORY_GAME_DIR="G:\\",
               VICTORY_DATA_DIR=windows_path(state / "data"),
               VICTORY_CACHE_DIR=windows_path(state / "cache"))
    if args.dxc:
        env["STEAM_COMPAT_MOUNTS"] += f":{args.dxc}"
    runner_args = ["--help"] if args.smoke else [
        "play", "G:\\game_scarlett_master.exe", "--series-s", "--res", "1080to1440",
        "--dlss", "off", "--no-framegen-ready", "--fps", "30",
        *(arg for setting in PROFILE for arg in ("--set", setting)),
    ]
    if args.dxc and not args.smoke:
        runner_args.extend(("--set", f"VICTORY_DXC={windows_path(args.dxc)}"))
    if args.preload:
        runner_args.extend(("--preload", "--set", "VICTORY_PRELOAD_JOBS=2"))
    command = read_only_command(game) + [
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
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"Launcher: {error}") from None
    except KeyboardInterrupt:
        raise SystemExit(130) from None
