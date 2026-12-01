"""Installs the pinned tools go-publisher's tests run into a tools directory.

Each tool in the tools file is downloaded for this machine's platform, checked
against its SHA-256, unpacked into <tools>/<tool>-<version>/ and given a
launcher in <tools>/bin/. A tool already unpacked at its version is not
downloaded again.
"""

import argparse
import hashlib
import json
import os
import platform
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

DOWNLOAD_ATTEMPTS = 3
DOWNLOAD_TIMEOUT_SECONDS = 120
INSTALLED_MARKER = ".installed"
ANY_PLATFORM = "any"

OS_NAMES = {"darwin": "darwin", "linux": "linux"}
ARCH_NAMES = {"arm64": "arm64", "aarch64": "arm64", "x86_64": "amd64", "amd64": "amd64"}


class ToolInstallError(Exception):
    pass


def machine_platform(system=None, machine=None):
    system = (system or platform.system()).lower()
    machine = (machine or platform.machine()).lower()
    if system not in OS_NAMES or machine not in ARCH_NAMES:
        raise ToolInstallError(f"no test tools are pinned for {system} on {machine}")
    return f"{OS_NAMES[system]}-{ARCH_NAMES[machine]}"


def platform_download(tool_name, tool, machine):
    platforms = tool["platforms"]
    download = platforms.get(machine) or platforms.get(ANY_PLATFORM)
    if download is None:
        raise ToolInstallError(f"{tool_name} {tool['version']} has no download for {machine}")
    return download


def fetch_with_attempts(
    url,
    destination,
    attempts=DOWNLOAD_ATTEMPTS,
    open_url=urllib.request.urlopen,
    wait=time.sleep,
):
    for attempt in range(1, attempts + 1):
        try:
            with open_url(url, timeout=DOWNLOAD_TIMEOUT_SECONDS) as response:
                with open(destination, "wb") as output:
                    shutil.copyfileobj(response, output)
            return
        except OSError as error:
            if attempt == attempts:
                raise ToolInstallError(
                    f"could not download {url} after {attempts} attempts: {error}"
                ) from error
            wait(attempt)


def file_sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as content:
        for block in iter(lambda: content.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def make_executable(path):
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def unpack_zip(archive, destination):
    with zipfile.ZipFile(archive) as zipped:
        for member in zipped.infolist():
            target = destination / member.filename
            if not target.resolve().is_relative_to(destination.resolve()):
                raise ToolInstallError(
                    f"the archive holds {member.filename}, outside its directory"
                )
            zipped.extract(member, destination)
            if (member.external_attr >> 16) & stat.S_IXUSR:
                make_executable(target)


def unpack(tool_name, tool, download, destination):
    tool_format = tool["format"]
    if tool_format == "binary":
        (binary_name,) = tool["binaries"].values()
        binary = destination / binary_name
        shutil.copyfile(download, binary)
        make_executable(binary)
    elif tool_format == "tar":
        with tarfile.open(download) as archive:
            archive.extractall(destination, filter="data")
    elif tool_format == "zip":
        unpack_zip(download, destination)
    elif tool_format == "makeself":
        subprocess.run(
            ["sh", str(download), "--noexec", "--quiet", "--target", str(destination)],
            check=True,
        )
    else:
        raise ToolInstallError(
            f"{tool_name} has a format the installer does not unpack: {tool_format}"
        )


def installed_binary(tool_dir, tool_name, pattern):
    matches = sorted(path for path in tool_dir.glob(pattern) if path.is_file())
    if len(matches) != 1:
        found = ", ".join(str(path.relative_to(tool_dir)) for path in matches) or "nothing"
        raise ToolInstallError(
            f"{tool_name}'s {pattern} must match one file in {tool_dir}; it matches {found}"
        )
    return matches[0]


def write_launcher(bin_dir, name, target):
    staged_launcher = bin_dir / f".{name}.launcher"
    staged_launcher.write_text(f'#!/bin/sh\nexec "{target}" "$@"\n')
    make_executable(staged_launcher)
    os.replace(staged_launcher, bin_dir / name)


def tool_directory(tools_dir, tool_name, tool):
    return tools_dir / f"{tool_name}-{tool['version']}"


def is_installed(tool_dir):
    return (tool_dir / INSTALLED_MARKER).exists()


def install_downloaded_tool(tools_dir, tool_name, tool, machine, fetch=fetch_with_attempts):
    tool_dir = tool_directory(tools_dir, tool_name, tool)
    if not is_installed(tool_dir):
        download = platform_download(tool_name, tool, machine)
        with tempfile.TemporaryDirectory(dir=tools_dir) as staging:
            staging_dir = Path(staging)
            archive = staging_dir / "download"
            fetch(download["url"], archive)
            actual_sha256 = file_sha256(archive)
            if actual_sha256 != download["sha256"]:
                raise ToolInstallError(
                    f"{tool_name} {tool['version']} from {download['url']} has SHA-256 "
                    f"{actual_sha256}, not {download['sha256']}"
                )
            unpacked = staging_dir / "unpacked"
            unpacked.mkdir()
            unpack(tool_name, tool, archive, unpacked)
            (unpacked / INSTALLED_MARKER).write_text(f"{tool_name} {tool['version']}\n")
            if tool_dir.exists():
                shutil.rmtree(tool_dir)
            os.replace(unpacked, tool_dir)
        print(f"installed {tool_name} {tool['version']}")
    for binary_name, pattern in tool["binaries"].items():
        write_launcher(
            tools_dir / "bin",
            binary_name,
            installed_binary(tool_dir, tool_name, pattern),
        )


def install_uv_tool(tools_dir, tool_name, tool, run=subprocess.run):
    tool_dir = tool_directory(tools_dir, tool_name, tool)
    if not is_installed(tool_dir):
        environment = dict(
            os.environ,
            UV_TOOL_DIR=str(tool_dir / "uv-tools"),
            UV_TOOL_BIN_DIR=str(tool_dir / "bin"),
            UV_PYTHON_INSTALL_DIR=str(tool_dir / "python"),
            UV_PYTHON_PREFERENCE="only-managed",
        )
        run(
            [
                str(tools_dir / "bin" / "uv"),
                "tool",
                "install",
                "--force",
                f"{tool_name}=={tool['version']}",
            ],
            check=True,
            env=environment,
        )
        (tool_dir / INSTALLED_MARKER).write_text(f"{tool_name} {tool['version']}\n")
        print(f"installed {tool_name} {tool['version']}")
    write_launcher(tools_dir / "bin", tool_name, tool_dir / "bin" / tool_name)


def tool_installs(tools, tools_dir, machine):
    return [
        {
            "tool": tool_name,
            "version": tool["version"],
            "platform": machine,
            "directory": str(tool_directory(tools_dir, tool_name, tool)),
            "installed": is_installed(tool_directory(tools_dir, tool_name, tool)),
        }
        for tool_name, tool in tools.items()
    ]


def install_tools(tools_file, tools_dir, machine):
    tools = json.loads(Path(tools_file).read_text())
    tools_dir = Path(tools_dir).resolve()
    (tools_dir / "bin").mkdir(parents=True, exist_ok=True)
    for tool_name, tool in tools.items():
        if tool["format"] == "uv_tool":
            install_uv_tool(tools_dir, tool_name, tool)
        else:
            install_downloaded_tool(tools_dir, tool_name, tool, machine)


def main(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tools-file", required=True)
    parser.add_argument("--into", required=True)
    parser.add_argument(
        "--list-installs",
        action="store_true",
        help="print each tool's install for this platform as JSON, installing nothing",
    )
    options = parser.parse_args(arguments)
    try:
        if options.list_installs:
            tools = json.loads(Path(options.tools_file).read_text())
            tools_dir = Path(options.into).resolve()
            print(json.dumps(tool_installs(tools, tools_dir, machine_platform())))
            return 0
        install_tools(options.tools_file, options.into, machine_platform())
    except (ToolInstallError, subprocess.CalledProcessError) as error:
        print(f"install-tools: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
