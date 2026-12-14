#!/usr/bin/env python3
"""Build the SketchUp Importer add-on for Blender on macOS or Windows.

Run this with a Python whose version (major.minor) matches the Python inside
your Blender, for example Python 3.13 for Blender 5.x. The compiled module only
loads in a Blender with that same Python version.

    python build.py path/to/SketchUpSDK [--blender PATH] [--install]

SketchUpSDK is the folder or .zip downloaded from https://developer.sketchup.com.
--blender points at Blender.app (macOS) or the Blender install folder (Windows);
it is used to check the Python version and, with --install, to find the
add-ons folder.

Needs: Cython and setuptools (pip install cython setuptools), and a C++
compiler (Xcode Command Line Tools on macOS, Visual Studio Build Tools on Windows).
"""

import argparse
import glob
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(ROOT, "build")
DIST = os.path.join(ROOT, "dist")
SYSTEM = platform.system()
PY_VERSION = f"{sys.version_info[0]}.{sys.version_info[1]}"
PY_TAG = f"{sys.version_info[0]}{sys.version_info[1]}"


def die(message):
    sys.exit(f"error: {message}")


def find_one(root, pattern):
    matches = glob.glob(os.path.join(root, "**", pattern), recursive=True)
    return matches[0] if matches else None


def unpack_sdk(path):
    if os.path.isfile(path) and path.lower().endswith(".zip"):
        target = os.path.join(BUILD, "sdk")
        if SYSTEM == "Darwin":
            # ditto keeps the symlinks inside .framework bundles; zipfile does not
            subprocess.run(["ditto", "-x", "-k", path, target], check=True)
        else:
            with zipfile.ZipFile(path) as z:
                z.extractall(target)
        return target
    if not os.path.isdir(path):
        die(f"SketchUp SDK not found: {path}")
    return path


def blender_python(blender):
    """Return (python executable, Blender version folder name) inside a Blender install."""
    if SYSTEM == "Darwin":
        pattern = os.path.join(blender, "Contents", "Resources", "*", "python", "bin", "python3.*")
    else:
        pattern = os.path.join(blender, "*", "python", "bin", "python.exe")
    found = [p for p in glob.glob(pattern) if os.path.isfile(p)]
    if not found:
        die(f"Blender's Python not found inside {blender}")
    exe = found[0]
    version_folder = os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(exe))))
    return exe, version_folder


def check_blender(blender):
    exe, version_folder = blender_python(blender)
    out = subprocess.run(
        [exe, "-c", "import sys; print(f'{sys.version_info[0]}.{sys.version_info[1]}')"],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    if out != PY_VERSION:
        die(f"Blender {version_folder} uses Python {out}, but this build runs on Python {PY_VERSION}. "
            f"Run build.py with Python {out}.")
    print(f"Blender {version_folder}: Python {out} matches")
    return version_folder


def macos_settings(sdk):
    framework = find_one(sdk, "SketchUpAPI.framework")
    if not framework:
        die("SketchUpAPI.framework not found in the SDK")
    sdk_dir = os.path.dirname(framework)
    binary = os.path.join(framework, "SketchUpAPI")
    archs = subprocess.run(["lipo", "-archs", binary], capture_output=True, text=True).stdout.split()
    machine = platform.machine()
    if machine not in archs:
        die(f"this SketchUp SDK is built for {', '.join(archs)}, not {machine}. "
            "Download an SDK version that supports this Mac.")
    os.environ["ARCHFLAGS"] = f"-arch {machine}"
    print(f"SketchUp SDK: {framework} ({', '.join(archs)})")
    return {
        "compile": ["-std=c++17", "-mmacosx-version-min=11.0", f"-F{sdk_dir}", "-Wno-deprecated-declarations"],
        "link": ["-mmacosx-version-min=11.0", f"-F{sdk_dir}", "-framework", "SketchUpAPI",
                 "-Wl,-rpath,@loader_path"],
        "include_dirs": [], "library_dirs": [], "libraries": [],
        "runtime": [framework], "arch": machine,
    }


def windows_settings(sdk):
    lib = find_one(sdk, "SketchUpAPI.lib")
    header = find_one(sdk, os.path.join("SketchUpAPI", "slapi.h"))
    if not lib or not header:
        die("SketchUpAPI.lib or the SketchUpAPI headers were not found in the SDK")
    lib_dir = os.path.dirname(lib)
    include_dir = os.path.dirname(os.path.dirname(header))
    dlls = glob.glob(os.path.join(lib_dir, "*.dll"))
    if not any(os.path.basename(d).lower() == "sketchupapi.dll" for d in dlls):
        die(f"SketchUpAPI.dll not found next to {lib}")
    print(f"SketchUp SDK: {lib_dir}")
    return {
        "compile": ["/Zp8", "/std:c++17", "/EHsc"], "link": [],
        "include_dirs": [include_dir], "library_dirs": [lib_dir], "libraries": ["SketchUpAPI"],
        "runtime": dlls, "arch": platform.machine().lower(),
    }


def compile_module(settings):
    try:
        from Cython.Build import cythonize
        from setuptools import Distribution, Extension
        from setuptools.command.build_ext import build_ext
    except ImportError:
        die("Cython and setuptools are needed: pip install cython setuptools")

    extension = Extension(
        "sketchup",
        [os.path.join(ROOT, "sketchup.pyx")],
        language="c++",
        include_dirs=[ROOT, *settings["include_dirs"]],
        library_dirs=settings["library_dirs"],
        libraries=settings["libraries"],
        extra_compile_args=settings["compile"],
        extra_link_args=settings["link"],
    )
    modules = cythonize([extension], compiler_directives={"language_level": "3"},
                        build_dir=os.path.join(BUILD, "cython"), quiet=True)
    command = build_ext(Distribution({"name": "sketchup", "ext_modules": modules}))
    command.build_lib = os.path.join(BUILD, "lib")
    command.build_temp = os.path.join(BUILD, "temp")
    command.ensure_finalized()
    command.run()
    built = command.get_outputs()[0]
    print(f"Compiled: {os.path.basename(built)}")
    return built


def assemble(module, settings):
    addon = os.path.join(BUILD, "addon", "sketchup_importer")
    shutil.copytree(os.path.join(ROOT, "sketchup_importer"), addon,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    shutil.copy2(module, addon)
    for item in settings["runtime"]:
        target = os.path.join(addon, os.path.basename(item))
        if os.path.isdir(item):
            shutil.copytree(item, target, symlinks=True)
        else:
            shutil.copy2(item, target)
    if SYSTEM == "Darwin":
        subprocess.run(["xattr", "-cr", addon], check=False)
    return addon


def make_zip(addon, settings):
    os.makedirs(DIST, exist_ok=True)
    name = f"sketchup_importer_{'macos' if SYSTEM == 'Darwin' else 'windows'}_{settings['arch']}_py{PY_TAG}.zip"
    path = os.path.join(DIST, name)
    if os.path.exists(path):
        os.remove(path)
    if SYSTEM == "Darwin":
        # ditto keeps the framework's symlinks intact
        subprocess.run(["ditto", "-c", "-k", "--norsrc", "--noextattr", "--noqtn", "--keepParent", addon, path],
                       check=True)
    else:
        parent = os.path.dirname(addon)
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            for folder, _, files in os.walk(addon):
                for f in files:
                    full = os.path.join(folder, f)
                    z.write(full, os.path.relpath(full, parent))
    print(f"Built: {path}")
    return path


def install(addon, version_folder):
    if SYSTEM == "Darwin":
        base = os.path.expanduser(f"~/Library/Application Support/Blender/{version_folder}")
    else:
        base = os.path.join(os.environ["APPDATA"], "Blender Foundation", "Blender", version_folder)
    dest = os.path.join(base, "scripts", "addons", "sketchup_importer")
    if os.path.exists(dest):
        shutil.rmtree(dest)
    shutil.copytree(addon, dest, symlinks=True)
    print(f"Installed: {dest}")
    print("Enable it in Blender: Edit > Preferences > Add-ons > SketchUp Importer")


def main():
    parser = argparse.ArgumentParser(description="Build the SketchUp Importer add-on for Blender.")
    parser.add_argument("sdk", help="SketchUp SDK folder or .zip")
    parser.add_argument("--blender", help="Blender.app (macOS) or Blender install folder (Windows)")
    parser.add_argument("--install", action="store_true", help="install into Blender's add-ons folder")
    args = parser.parse_args()

    if SYSTEM not in ("Darwin", "Windows"):
        die("the SketchUp SDK is only published for macOS and Windows, so the add-on can only be built there")
    if args.install and not args.blender:
        die("--install needs --blender to know which Blender version to install into")

    version_folder = check_blender(args.blender) if args.blender else None
    if os.path.exists(BUILD):
        shutil.rmtree(BUILD)
    os.makedirs(BUILD)

    sdk = unpack_sdk(args.sdk)
    settings = macos_settings(sdk) if SYSTEM == "Darwin" else windows_settings(sdk)
    module = compile_module(settings)
    addon = assemble(module, settings)
    make_zip(addon, settings)
    if args.install:
        install(addon, version_folder)


if __name__ == "__main__":
    main()
