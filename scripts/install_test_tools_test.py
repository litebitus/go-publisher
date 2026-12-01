import io
import json
import os
import stat
import subprocess
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

import install_test_tools as installer


def tar_with_binary(path, member_name, content=b"#!/bin/sh\necho mock\n"):
    with tarfile.open(path, "w:gz") as archive:
        info = tarfile.TarInfo(member_name)
        info.size = len(content)
        info.mode = 0o755
        archive.addfile(info, io.BytesIO(content))


def zip_with_binary(path, member_name, content=b"#!/bin/sh\necho mock\n"):
    with zipfile.ZipFile(path, "w") as archive:
        info = zipfile.ZipInfo(member_name)
        info.external_attr = (stat.S_IFREG | 0o755) << 16
        archive.writestr(info, content)


def copying_fetch(fetched_urls):
    def fetch(url, destination):
        fetched_urls.append(url)
        Path(destination).write_bytes(Path(url).read_bytes())

    return fetch


class InstallTestToolsTest(unittest.TestCase):
    def setUp(self):
        self.work = tempfile.TemporaryDirectory()
        self.work_dir = Path(self.work.name)
        self.tools_dir = self.work_dir / "tools"
        (self.tools_dir / "bin").mkdir(parents=True)
        self.fetched_urls = []

    def tearDown(self):
        self.work.cleanup()

    def mock_tool(self, archive, tool_format, binaries, sha256=None):
        return {
            "version": "1.2.3",
            "format": tool_format,
            "binaries": binaries,
            "platforms": {
                "linux-arm64": {
                    "url": str(archive),
                    "sha256": sha256 or installer.file_sha256(archive),
                }
            },
        }

    def install(self, tool):
        installer.install_downloaded_tool(
            self.tools_dir,
            "mock-tool",
            tool,
            "linux-arm64",
            fetch=copying_fetch(self.fetched_urls),
        )

    def test_a_tar_tool_is_unpacked_and_its_launcher_runs_it_from_its_own_directory(self):
        archive = self.work_dir / "mock.tar.gz"
        tar_with_binary(archive, "mock-dir/mock-binary", b'#!/bin/sh\ndirname "$0"\n')

        self.install(self.mock_tool(archive, "tar", {"mock-binary": "*/mock-binary"}))

        output = subprocess.run(
            [self.tools_dir / "bin" / "mock-binary"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout
        self.assertEqual(output.strip(), str(self.tools_dir / "mock-tool-1.2.3" / "mock-dir"))

    def test_a_tool_installed_at_its_version_is_not_downloaded_again(self):
        archive = self.work_dir / "mock.tar.gz"
        tar_with_binary(archive, "mock-binary")
        tool = self.mock_tool(archive, "tar", {"mock-binary": "**/mock-binary"})

        self.install(tool)
        self.install(tool)

        self.assertEqual(self.fetched_urls, [str(archive)])

    def test_a_zip_tool_keeps_its_binary_executable(self):
        archive = self.work_dir / "mock.zip"
        zip_with_binary(archive, "mock-dir/mock-binary")

        self.install(self.mock_tool(archive, "zip", {"mock-binary": "*/mock-binary"}))

        self.assertTrue(os.access(self.tools_dir / "bin" / "mock-binary", os.X_OK))

    def test_a_binary_tool_is_copied_under_its_binary_name(self):
        download = self.work_dir / "mock-binary-linux-arm64"
        download.write_bytes(b"#!/bin/sh\necho mock\n")

        self.install(self.mock_tool(download, "binary", {"mock-binary": "mock-binary"}))

        self.assertTrue(os.access(self.tools_dir / "bin" / "mock-binary", os.X_OK))

    def test_a_download_with_another_checksum_is_refused_and_not_installed(self):
        archive = self.work_dir / "mock.tar.gz"
        tar_with_binary(archive, "mock-binary")
        tool = self.mock_tool(archive, "tar", {"mock-binary": "**/mock-binary"}, sha256="0" * 64)

        with self.assertRaisesRegex(installer.ToolInstallError, "has SHA-256"):
            self.install(tool)
        self.assertFalse((self.tools_dir / "mock-tool-1.2.3").exists())

    def test_a_binary_pattern_matching_two_files_is_refused(self):
        archive = self.work_dir / "mock.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            for name in ("first/mock-binary", "second/mock-binary"):
                info = tarfile.TarInfo(name)
                tar.addfile(info, io.BytesIO(b""))

        with self.assertRaisesRegex(installer.ToolInstallError, "must match one file"):
            self.install(self.mock_tool(archive, "tar", {"mock-binary": "**/mock-binary"}))

    def test_a_platform_without_a_download_is_refused(self):
        archive = self.work_dir / "mock.tar.gz"
        tar_with_binary(archive, "mock-binary")
        tool = self.mock_tool(archive, "tar", {"mock-binary": "**/mock-binary"})

        with self.assertRaisesRegex(installer.ToolInstallError, "has no download for darwin-amd64"):
            installer.install_downloaded_tool(self.tools_dir, "mock-tool", tool, "darwin-amd64")

    def test_a_uv_tool_is_installed_once_into_its_own_directory_and_linked(self):
        commands = []
        tool = {"version": "1.2.3", "format": "uv_tool"}
        tool_dir = self.tools_dir / "mock-tool-1.2.3"

        def run(command, check, env):
            commands.append((command, env))
            (tool_dir / "bin").mkdir(parents=True)
            (tool_dir / "bin" / "mock-tool").write_text("#!/bin/sh\necho mock-tool\n")
            installer.make_executable(tool_dir / "bin" / "mock-tool")

        installer.install_uv_tool(self.tools_dir, "mock-tool", tool, run=run)
        installer.install_uv_tool(self.tools_dir, "mock-tool", tool, run=run)

        self.assertEqual(len(commands), 1)
        command, environment = commands[0]
        self.assertEqual(command[1:], ["tool", "install", "--force", "mock-tool==1.2.3"])
        self.assertEqual(environment["UV_TOOL_BIN_DIR"], str(tool_dir / "bin"))
        self.assertEqual(environment["UV_PYTHON_INSTALL_DIR"], str(tool_dir / "python"))
        output = subprocess.run(
            [self.tools_dir / "bin" / "mock-tool"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout
        self.assertEqual(output, "mock-tool\n")

    def test_each_tools_install_is_listed_with_whether_it_is_installed(self):
        archive = self.work_dir / "mock.tar.gz"
        tar_with_binary(archive, "mock-binary")
        tools = {
            "mock-tool": self.mock_tool(archive, "tar", {"mock-binary": "**/mock-binary"}),
            "mock-other": {"version": "4.5.6", "format": "uv_tool"},
        }
        self.install(tools["mock-tool"])

        installs = installer.tool_installs(tools, self.tools_dir, "linux-arm64")

        self.assertEqual(
            installs,
            [
                {
                    "tool": "mock-tool",
                    "version": "1.2.3",
                    "platform": "linux-arm64",
                    "directory": str(self.tools_dir / "mock-tool-1.2.3"),
                    "installed": True,
                },
                {
                    "tool": "mock-other",
                    "version": "4.5.6",
                    "platform": "linux-arm64",
                    "directory": str(self.tools_dir / "mock-other-4.5.6"),
                    "installed": False,
                },
            ],
        )


class MachinePlatformTest(unittest.TestCase):
    def test_platform_names_follow_go(self):
        self.assertEqual(installer.machine_platform("Darwin", "arm64"), "darwin-arm64")
        self.assertEqual(installer.machine_platform("Linux", "aarch64"), "linux-arm64")
        self.assertEqual(installer.machine_platform("Linux", "x86_64"), "linux-amd64")

    def test_an_unpinned_platform_is_refused(self):
        with self.assertRaisesRegex(installer.ToolInstallError, "no test tools are pinned"):
            installer.machine_platform("Windows", "x86_64")


class FetchWithAttemptsTest(unittest.TestCase):
    def test_a_failed_download_is_tried_again(self):
        attempts = []

        def open_url(url, timeout):
            attempts.append(url)
            if len(attempts) == 1:
                raise OSError("mock expired link")
            return io.BytesIO(b"mock content")

        with tempfile.TemporaryDirectory() as work:
            destination = Path(work) / "download"
            installer.fetch_with_attempts("mock-url", destination, open_url=open_url, wait=lambda _: None)
            self.assertEqual(destination.read_bytes(), b"mock content")
        self.assertEqual(len(attempts), 2)

    def test_a_download_failing_every_attempt_is_an_error(self):
        def open_url(url, timeout):
            raise OSError("mock expired link")

        with tempfile.TemporaryDirectory() as work:
            with self.assertRaisesRegex(installer.ToolInstallError, "after 3 attempts"):
                installer.fetch_with_attempts(
                    "mock-url", Path(work) / "download", open_url=open_url, wait=lambda _: None
                )


class PinnedToolsFileTest(unittest.TestCase):
    def test_every_downloaded_tool_pins_each_platform_with_a_checksum(self):
        tools = json.loads((Path(__file__).parent / "test-tools.json").read_text())
        for tool_name, tool in tools.items():
            if tool["format"] == "uv_tool":
                continue
            platforms = tool["platforms"]
            expected = {"any"} if "any" in platforms else {
                "darwin-arm64",
                "darwin-amd64",
                "linux-arm64",
                "linux-amd64",
            }
            self.assertEqual(set(platforms), expected, tool_name)
            for download in platforms.values():
                self.assertRegex(download["sha256"], "^[0-9a-f]{64}$", tool_name)
                self.assertIn(tool["version"], download["url"], tool_name)


if __name__ == "__main__":
    unittest.main()
