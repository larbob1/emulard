# Emulard

**An experimental project working toward playing compatible console games on a PC.**

Emulard builds on [VIctory](https://github.com/fxceless/victory-fork) and is working to improve game compatibility, graphics and performance on Windows and Linux through Wine/Proton.

> **Early development:** Emulard is not ready for everyday gaming. There is no stable, ready-to-install release yet. Some games may fail to launch, show incorrect graphics, run slowly or crash.

## Download and install the Linux preview

[Download the production branch ZIP](https://github.com/larbob1/emulard/archive/refs/heads/production.zip). Extract it, open a terminal in the extracted folder, and run:

```sh
bash install.sh
```

The installer adds `~/.local/bin/emulard` for your user. If you've already installed Emulard, run `bash install.sh --upgrade`. To install somewhere else, pass `--prefix /path/to/directory`.

Launch Emulard with the folder containing your own `game_scarlett_master.exe`.

```sh
~/.local/bin/emulard "/path/to/game folder"
```

On first run, Emulard downloads and verifies VIctory-NVIDIA, Microsoft DXC, GE-Proton and Valve's Steam Linux Runtime 4 from their distributors. It includes bubblewrap through the Valve runtime and runs without a Steam client or account. The game directory is mounted read-only.

Use an x86-64 Linux desktop with Python 3, Bash, GNU tar with gzip and xz support, a working Vulkan driver, and support for unprivileged namespaces. Initial downloads total about 787 MiB. The installed dependencies and initial Proton prefix use about 2.6 GiB before compiling shaders. The launcher requires at least 10 GiB free on the state drive at launch and while running. State defaults to `~/.local/share/emulard` (or `$XDG_DATA_HOME/emulard`). To put dependencies, caches and logs on another drive, pass `--state "/path/to/launcher state"` each time.

Run `emulard --setup` to download the runtime before selecting a game, `emulard --check "/path/to/game folder"` to verify the read-only mount, or add `--preload` to a normal launch to compile shaders before starting. `emulard --help` lists all options.

Gameplay performance and compatibility remain experimental. The 8 GB VRAM and 16 GB RAM profile is a tuning target.

## What can it do today?

| Feature | Current status |
| --- | --- |
| Windows | Experimental |
| Linux (Wine/Proton) | Experimental |
| Game graphics | Incomplete; compatibility varies |
| Performance | Approximately 2–3 FPS in an early Proton gameplay test (reported by the project owner) |
| 30 FPS gameplay | Goal, not yet verified |
| Linux launcher installer | Available on the production branch |

Our first major goal is **30 FPS with correct graphics and responsive controls**. An early Proton gameplay test reached approximately 2–3 FPS. This is a reported result, not a standardized benchmark or a guarantee that other systems will work.

## Getting started

If you just want to try Emulard, start here:

Follow the Linux installation steps above or read the [beginner's testing guide](docs/GETTING-STARTED.md) for other development builds.

You need a compatible 64-bit PC, a working graphics driver, and your own legally available game files to test. A particular GPU or amount of RAM does not guarantee compatibility. Emulard's downloads contain launcher components only.

## Frequently asked questions

**Can I download an installer and start playing?**

The production branch has a Linux installer for testing. It sets up the launcher automatically. The game may still run slowly, show incorrect graphics or crash.

**Which games work?**  
There will only be one.

**Does it run on Linux?**  
Experimental tests use Wine or Proton to run a Windows-target runtime. A native Linux version is not available.

**Is it already running at 30 FPS?**  
No. That is the current development target, and it must be confirmed through real gameplay tests.

**How can I help?**  
If you're comfortable testing, report crashes, missing graphics and performance using the [testing guide](docs/GETTING-STARTED.md). Please do not upload game files, keys or raw private logs.

## Project links

[Getting started](docs/GETTING-STARTED.md) · [Report a problem](https://github.com/larbob1/emulard/issues) · [30 FPS roadmap](docs/ROADMAP-30FPS.md) · [Developer documentation](docs/README.md)

Emulard is an independent project and is not affiliated with any console manufacturer. See the developer guide and upstream source notices for licensing and attribution.
