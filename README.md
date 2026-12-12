# Ikari Warriors for the Sega Genesis / Mega Drive

> ***Unofficial fan project.** This project is not affiliated with, endorsed by, or sponsored by SNK, Elite Systems or SEGA. This repository contains no game data: no disk image, graphics, music or sound. You must supply your own copy of the Amiga game disk and build the ROM on your own computer. Please do not share the ROM you build.*

## About the project

*Ikari Warriors* is a fantastic arcade game, but it was designed to eat quarters. Its brutal difficulty was fine in the arcades, but at home it can get in the way of the fun. 

The **Amiga version** is often regarded as the best home conversion: it looks remarkably close to the arcade original, and its difficulty is better ***balanced for home play***, making it a much more enjoyable experience.

But computer games in 1987 came with compromises. The game was controlled with one-button computer joysticks, and disk loading between screens meant that the title screen, high-score table and attract mode were reduced to bare essentials. Two of the arcade's music tracks were also missing.

This project takes the Amiga version as its foundation, preserving what made it great while restoring missing arcade features and adding some long overdue improvements! Some of the highlights include:

- **Modern controls:** Full support for 3-button and 6-button Genesis controllers, including a Xeno Crisis-style twin-stick control scheme.
- **Enhanced resolution:** The playfield now uses the Genesis' full 224-line vertical resolution, up from 192 lines in the Amiga version. This 17% increase brings it much closer to the arcade's 256-line playfield, without changing game logic or gameplay.
- **Great performance:** The game runs at a rock solid 60 fps and it plays at the original Amiga PAL speed, so you get modern smoothness without changing how the game feels. Input lag is reduced from 2 frames to 1!
- **Two soundtracks:** Includes both the Amiga soundtrack and the complete arcade soundtrack (via MD+), with two arcade tracks that were missing on Amiga.
- **Arcade presentation:** The arcade's intro animations, its high-score table and a fully featured attract mode.
- **Amiga bug fixes:** Fixes for well-known bugs in the original Amiga game.

For the full list, see [Detailed feature list](#detailed-feature-list).

## How to build

### What you need

| File | Required? | What it provides |
|---|---|---|
| Amiga disk image `Ikari Warriors (1988)(Elite)[cr Flashtro][f 680x0 Flashtro][t +12 Flashtro].adf`, 901,120 bytes, SHA-1 `13bc8fe4c35ed69cb55c651da21989ee593d4209` | Yes | The game graphics, level, sounds, music, pictures and text |
| Arcade ROM set `ikari.zip`: MAME's `ikari` set, "Ikari Warriors (US JAMMA)" | Optional | The arcade text font (the Amiga font is used without it) and the five arcade tracks for MD+ (which also needs MAME, see your system's section below). Split, merged and older sets all work. The other versions of the game (US set 1 and 2, US No Continues, Japan) do not work for MD+ on their own. The build checks the files inside by checksum; the list is in [`byo/README_BYO.md`](byo/README_BYO.md#arcade-rom-set-ikarizip) |
| A Genesis ROM containing the Sega logo: Altered Beast (USA, Europe), Forgotten Worlds (World) v1.1 or Rambo III (World) v1.1 | Optional | The Sega logo animation at power-on. Without it, the logo screen is about two seconds of black |

The build checks every file you give it and tells you if one is not the expected version: the Amiga disk image by its SHA-1, the files inside `ikari.zip` by their checksums (the font ROM always, and with MD+ all the files MAME needs), and the Sega logo in the Genesis ROM byte for byte. A Genesis ROM without the logo is reported and the build goes on with a black logo screen.

### Set up your build folder

1.  Download the latest release ZIP from this repository's Releases page and unzip it.
2.  Put your Amiga disk image, and `ikari.zip` and the Sega ROM zip if you have them, in the unzipped folder.
3.  Open a terminal in the unzipped folder, then follow the section below for your system.

### Pick where you'll build

Choose the section that matches your computer, or use Docker if you have it.

-   [**Docker**](#docker): The easiest option if you already have Docker. Nothing else is installed on your computer: Python, Java, MAME and the build tools are all in the image.
-   [**macOS**](#macos): Needs Python, a Java JDK, and MAME for MD+.
-   [**Windows**](#windows): Needs Python, a Java JDK, and MAME for MD+.
-   [**Ubuntu**](#ubuntu): Needs Python with numpy, SciPy and Pillow, a Java JDK, and MAME for MD+.

The build scripts use the programs already on your computer. If one is missing, the script shows the exact command that would install it and asks before running it; nothing is installed without your yes. If you say no, you can run the command yourself, or install from the download page, and run the script again.

### Docker

Your files are read from the folder you mount, and the ROM is written there too.

Open a terminal in the unzipped folder (on Windows, use PowerShell: in File Explorer, click the address bar, type `powershell` and press Enter). Build the image once:

``` sh
docker build --platform linux/amd64 -t ikari-md .
```

Then build the ROM (the same command works on macOS, Linux and Windows PowerShell). Replace `YOUR_DISK.adf` with the correct filename:

``` sh
docker run --rm --platform linux/amd64 -v "${PWD}:/data" ikari-md "/data/YOUR_DISK.adf" --arcade /data/ikari.zip --sega "/data/Altered Beast (USA, Europe).zip" --out /data/ikari.md
```

With arcade music, add `--mdplus`:

``` sh
docker run --rm --platform linux/amd64 -v "${PWD}:/data" ikari-md "/data/YOUR_DISK.adf" --arcade /data/ikari.zip --sega "/data/Altered Beast (USA, Europe).zip" --out /data/ikari.md --mdplus
```

The image is the Intel / AMD (amd64) one on every computer; on Apple Silicon and other ARM computers Docker runs it through emulation, with the same result. The base image is pinned by digest, and the Ubuntu packages come from the Ubuntu 24.04 archive, which only gets bug and security fixes. Each image records the exact package versions it got. If you're interested, you can read them like this:

``` sh
docker run --rm --platform linux/amd64 --entrypoint cat ikari-md /etc/ikari-versions
```

The `.dockerignore` keeps your disk images, ROMs and zip files out of the image. Even so, do not share an image built from a folder containing those files.

Then [check the result](#check-the-result).

### macOS

**What it needs:** Python 3.9 or newer, a Java JDK (version 8 or newer), and for MD+, MAME (tested with 0.261 and 0.289). If one is missing and you have [Homebrew](https://brew.sh), the script shows the command and asks before running it:

``` sh
brew install python
brew install openjdk
brew install mame
```

Download pages: [python.org](https://www.python.org/downloads/) · [adoptium.net](https://adoptium.net/) · [MAME for macOS](https://formulae.brew.sh/formula/mame)

numpy, SciPy and Pillow come from your Python if it already has them. Otherwise the script asks, then installs them from PyPI into a `.venv` folder inside the build folder, not into your system (delete `.venv` to remove it). To do that yourself, run these in the build folder:

``` sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Open Terminal, type `cd ` (with a space after it), drag the unzipped folder into the Terminal window and press Enter. Then run the following command (replace `YOUR_DISK.adf` with the correct filename):

``` sh
./build_mac.sh "YOUR_DISK.adf" --arcade ikari.zip --sega "Altered Beast (USA, Europe).zip"
```

With arcade music, add `--mdplus`:

``` sh
./build_mac.sh "YOUR_DISK.adf" --arcade ikari.zip --sega "Altered Beast (USA, Europe).zip" --mdplus
```

Then [check the result](#check-the-result).

### Windows

**What it needs:** Python 3.9 or newer, a Java JDK (version 8 or newer), and for MD+, MAME (tested with 0.261 and 0.289). If one is missing, the script shows the `winget` command and asks before running it:

``` powershell
winget install -e --id Python.Python.3.12
winget install -e --id EclipseAdoptium.Temurin.21.JDK
winget install -e --id MAMEdev.MAME
```

Download pages: [python.org](https://www.python.org/downloads/) · [adoptium.net](https://adoptium.net/) · [mamedev.org](https://www.mamedev.org/)

numpy, SciPy and Pillow come from your Python if it already has them. Otherwise the script asks, then installs them from PyPI into a `.venv` folder inside the build folder, not into your system (delete `.venv` to remove it). To do that yourself, run these in the build folder:

``` powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Open PowerShell in the unzipped folder (in File Explorer, click the address bar, type `powershell` and press Enter), then run the following command (replace `YOUR_DISK.adf` with the correct filename):

``` powershell
powershell -ExecutionPolicy Bypass -File .\build_windows.ps1 -Disk "YOUR_DISK.adf" -Arcade ikari.zip -Sega "Altered Beast (USA, Europe).zip"
```

With arcade music, add `-MdPlus`. MAME installed with `winget` goes in `C:\MAME`, where the script finds it. If you unpacked MAME somewhere else, also add `-Mame "C:\path\to\mame.exe"`:

``` powershell
powershell -ExecutionPolicy Bypass -File .\build_windows.ps1 -Disk "YOUR_DISK.adf" -Arcade ikari.zip -Sega "Altered Beast (USA, Europe).zip" -MdPlus -Mame "C:\path\to\mame.exe"
```

If MAME is in `C:\MAME`, on the PATH, or in a folder named `mame` inside the unzipped folder, you can leave out `-Mame`.

`-ExecutionPolicy Bypass` allows this script to run under the default Windows execution policy.

Then [check the result](#check-the-result).

### Ubuntu

**What it needs:** Python 3.9 or newer with numpy, SciPy and Pillow, a Java JDK, and for MD+, MAME (tested with 0.261 and 0.289). If something is missing, the script shows the command and asks before running it:

``` sh
sudo apt-get install --no-install-recommends python3 python3-numpy python3-scipy python3-pil default-jdk-headless
sudo apt-get install --no-install-recommends mame
```

In your file manager, right-click inside the unzipped folder and choose "Open in Terminal" (or use `cd` to go to it). Then run the following command (replace `YOUR_DISK.adf` with the correct filename):

``` sh
bash build_linux.sh "YOUR_DISK.adf" --arcade ikari.zip --sega "Altered Beast (USA, Europe).zip"
```

With arcade music, add `--mdplus`:

``` sh
bash build_linux.sh "YOUR_DISK.adf" --arcade ikari.zip --sega "Altered Beast (USA, Europe).zip" --mdplus
```

Then [check the result](#check-the-result).

### Check the result

Every build prints the ROM's size (**786,432 bytes**) and its MD5. The ROM is named `ikari.md`. The `ikari_work` folder left by the build contains data extracted from your disk image; do not share it. The ROM should be the same on macOS, Windows and Linux, and in Docker. Its MD5 should be:
```
188a5d4d9685eefcbfa0b3a28d87df96
```

That MD5 is for a build with all three files: the disk image, `ikari.zip` and a Sega ROM. Without `ikari.zip` the text uses the Amiga font, and without a Sega ROM the logo screen is black, so the MD5 is different. The game is otherwise the same:

| Built with | MD5 |
|---|---|
| Disk image only | 32e96a7728d51e11b11fb478bd72066a |
| Disk image and `ikari.zip` | 48149e897b0276a295f5a19f768877ee |
| Disk image and Sega ROM | 62862b9bf5b6390c06c874ca369d3721 |

The three supported Sega ROMs give the same result, and `--mdplus` does not change the ROM.

With `--mdplus`, the five music files should be 12,719,660, 736,220, 2,838,908, 5,571,932 and 6,973,724 bytes. Their checksums can differ slightly between machines, so compare the sizes. The build lists the files and their sizes when it finishes.

## Detailed feature list

### Controls

-   **3-button pads:** Fire, Fire up (like NES Jackal or SMS The Ninja), and grenade each have their own button.
-   **6-button pads, twin-stick style:** Move with the D-pad and aim with X / Y / A / B; fire with C. Options include firing whenever an aim button is pushed, and auto-fire.
-   **Remappable controls:** Configure each player's buttons in Options. Mappings are saved in SRAM.

### Gameplay

-   **Smooth, responsive play:** The game runs at a rock solid 60 fps and it plays at the original Amiga PAL speed, so you get modern smoothness without changing how the game feels. Input lag is reduced from 2 frames to 1!
-   **Enhanced resolution:** The playfield now uses the Genesis' full 224-line vertical resolution, up from 192 lines in the Amiga version. This 17% increase brings it much closer to the arcade's 256-line playfield, without changing game logic or gameplay.
-   **Arcade-style lives and credits:** Each player starts with 3 lives (like the arcade) and 3 credits. The Amiga just gave each player a flat 7 lives.
-   **Drop-in co-op:** Player 2 can join at any time by pressing START on pad 2.
-   **More room in two-player games:** As in the arcade, the lead player can keep walking up the screen while their partner holds the scroll. In the Amiga version, the lead player could not move past the scroll line.

### Arcade presentation

-   The arcade **title sequence**, including animated IKARI reveal and WARRIORS slide-in, and the soldiers' muzzle flashes.
-   The arcade **level-start sequence**, with a screen wipe effect as the soldiers walk in from below.
-   The **BEST 10 high-score table** with name entry, saved to SRAM. Reset it in the Options menu.
-   A full **attract loop**: title, high scores, then demo gameplay.
-   **Choice of look:** In Options, you can also choose Amiga or arcade colors for the text and for the background of the high-score table and level-start screen.
-   An **overscan** setting to choose between the full picture and a cropped view for CRT displays.

### Sound

-   **Amiga music:** all three tracks (Main Theme, Game Over and Name Entry).
-   **Arcade music:** all five tracks (Main Theme, Game Over, Title Theme, Name Entry and Gate Battle) through MD+, which lets a Genesis game play CD-quality tracks. It works in RetroArch's Genesis Plus GX core and on flash carts that support it, such as the MegaSD and Mega EverDrive Pro. The Options screen has a MUSIC setting (Amiga or arcade). Without MD+, the game only uses the Amiga music.
-   Recreated **arcade sound effects** missing on the Amiga, including the plane dive in the cutscene and the tank boarding sound.
-   A **music test** and a **sound test** in Options.

### Amiga bug fixes

-   **Bazooka soldiers almost never fired.** The Amiga game's random number generator depends on where the video beam is when it is called. In this particular spot, the second chance roll failed every time. In our tests, three rocket soldiers on screen fired nothing in 2,100 game ticks. They now fire at the rate the game's own code asks for.
-   **The helicopter only shot in 2 of its 8 directions.** The same random-number issue caused this. It now picks from all eight directions.
-   **Shots could collide with nearby scenery.** Bullets fired vertically while standing next to scenery on the side of the screen could get hung up, even when the scenery wasn't directly in their path.
-   **Wall gunners.** Two gunners on the grey roof wall near the end could not shoot past the wall beneath them. They are now placed correctly and can fire in all directions.
-   **Corrupted tank graphics.** The Amiga disk's data has damaged frames. Driving the red tank up, down or diagonally displayed corruption. We rebuilt the frames from the blue tank's complete set, so now the tank looks right in all eight directions.
-   **Corrupted pixels.** More damaged bytes in the game's graphics data left black specks in the dirt and next to enemy soldiers' legs. These have been corrected.

## How the build works

The game is split into two parts. The **engine** is the game's code, already compiled and included in the release download's `engine/` folder. The **data block** (graphics, level, sounds, music, pictures and text) is created on your computer from your own original disk and ROMs by the scripts in `byo/` and placed into the engine's ROM at a fixed address, with the header checksum recomputed.

The tools read the data directly from your disk image and ROMs, so the repository holds only code and instructions, never game content. The engine is built by this repository's Build workflow. If you cloned the repository instead of downloading a release, see "Building the engine yourself" in `byo/README_BYO.md`, which also has more detail on the build.

## License

The code in this repository is under the [MIT License](LICENSE). The SGDK XGM2 sound driver and `xgm2tool.jar` in `THIRD_PARTY/` are by Stephane Dallongeville and are also MIT licensed; their license text is included there.

The games themselves, including their graphics, music and sounds, are not included and remain the property of their respective owners. You must supply your own copy of the Amiga disk. The arcade ROM set (`ikari.zip`) and the Genesis ROM with the Sega logo are optional, and you must supply your own copies of those too; nothing from them is included here.

## Credits

Original Amiga Game
- 68000 code by Mark Bullock, Neil Metcalfe
- Amignated by R. Frankish
- Graphics by P. Tattersall
- Music by J.C. Brooke

AI Assistance
- I built this port with Claude, Anthropic's AI assistant. The direction, play-testing, and porting decisions are mine. Claude wrote and debugged the code, build tools, and test scripts, and I reviewed and tested the results.
