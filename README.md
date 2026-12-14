# SketchUp Importer for Blender

Import native SketchUp (`.skp`) files straight into Blender, with materials, textures, components and scene cameras. No SketchUp licence or export step needed.

Builds for **macOS (Apple Silicon and Intel)** and **Windows**, from one script.

## Platform support

| Platform | Supported | Notes |
| --- | --- | --- |
| macOS, Apple Silicon | Yes | Tested with Blender 5.2 and SketchUp SDK 2027 |
| macOS, Intel | Yes | Needs a SketchUp SDK version that includes Intel (`x86_64`) libraries |
| Windows, 64-bit | Yes | Build with Visual Studio Build Tools |
| Linux | No | Trimble does not publish the SketchUp SDK for Linux, so the importer cannot run there |

The compiled add-on works with the Blender version whose Python it was built against. For example, Blender 5.x uses Python 3.13, so build with Python 3.13.

## What you need

1. **Blender**, version 4.2 or newer.
2. **The SketchUp SDK** for your operating system. It is free from [developer.sketchup.com](https://developer.sketchup.com) after signing in with a Trimble account. The SDK is not included in this repository: its use is covered by Trimble's developer terms.
3. **Python** with the same major.minor version as your Blender's Python, plus Cython and setuptools.
4. **A C++ compiler**:
   - macOS: Xcode Command Line Tools (`xcode-select --install`)
   - Windows: [Visual Studio Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/) with the "Desktop development with C++" workload

To find Blender's Python version, open Blender's Python console and run `import sys; sys.version`.

## Build

### macOS

```bash
brew install python@3.13
python3.13 -m venv .venv
source .venv/bin/activate
pip install cython setuptools
python build.py ~/Downloads/SDK_Mac.zip --blender /Applications/Blender.app
```

### Windows (PowerShell)

```powershell
py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1
pip install cython setuptools
python build.py C:\Downloads\SDK_WIN_x64.zip --blender "C:\Program Files\Blender Foundation\Blender 5.2"
```

The add-on is written to `dist/`, for example `dist/sketchup_importer_macos_arm64_py313.zip`.

Add `--install` to copy it straight into Blender's add-ons folder as well.

`--blender` is optional. When given, the script checks that your Python version matches Blender's before building.

## Install in Blender

1. Open Blender, then **Edit → Preferences → Add-ons**.
2. Use the menu at the top right, choose **Install from Disk…**, and pick the zip from `dist/`.
3. Search for "SketchUp" and tick **SketchUp Importer** to enable it.

## Use

**File → Import → Import Sketchup Scene (.skp)**, then pick your file.

The import panel has options for importing scenes as cameras, merging coplanar faces, and how components are handled.

## Troubleshooting

- **"this SketchUp SDK is built for …, not …"**: the SDK you downloaded does not include libraries for your Mac's chip. Download a version that does.
- **"Blender … uses Python X, but this build runs on Python Y"**: create the virtual environment with the Python version the message names.
- **The add-on fails to load in Blender**: make sure you installed the zip built for your operating system and Blender's Python version.
- **Some groups import in the wrong place**: groups with several stacked transformations can import incorrectly. Exploding and regrouping them in SketchUp usually fixes it.

## Credits and license

The importer was written by Martijn Berger, Sanjay Mehta, Arindam Mondal, Peter Kirkham and contributors.

This version adds the cross-platform `build.py` (December 2026).

Licensed under the GNU General Public License, version 3 or later. See [LICENSE](LICENSE).
