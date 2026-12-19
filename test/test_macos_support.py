import importlib.machinery
import importlib.util
import os
import pathlib
import shlex
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


def load_script_module(name: str):
    path = REPO_ROOT / name
    loader = importlib.machinery.SourceFileLoader(f"codeback_test_{name}", str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


connect_mod = load_script_module("connect")
agyback_mod = load_script_module("agyback")
codeback_mod = load_script_module("codeback")
cursorback_mod = load_script_module("cursorback")
devinback_mod = load_script_module("devinback")
zedback_mod = load_script_module("zedback")


MACOS_NETSTAT_SAMPLE = """Active Internet connections (including servers)
Proto Recv-Q Send-Q  Local Address                                 Foreign Address                               (state)
tcp4       0      0  127.0.0.1.56789                               *.*                                           LISTEN
tcp6       0      0  ::1.56790                                     *.*                                           LISTEN
tcp46      0      0  *.22                                          *.*                                           LISTEN
tcp6       0      0  2409:8a00:183f:79d0:d1b5:8a8f:cbcd:eb62.56791 2620:1ec:4a::32.443                           ESTABLISHED
tcp4       0      0  *.*                                           *.*                                           CLOSED
"""

LINUX_SS_SAMPLE = """State   Recv-Q  Send-Q   Local Address:Port   Peer Address:Port  Process
LISTEN  0       128            0.0.0.0:22          0.0.0.0:*
LISTEN  0       128          127.0.0.1:56789       0.0.0.0:*
LISTEN  0       128               [::]:56790          [::]:*
"""

LINUX_NETSTAT_SAMPLE = """Active Internet connections (only servers)
Proto Recv-Q Send-Q Local Address           Foreign Address         State
tcp        0      0 0.0.0.0:22              0.0.0.0:*               LISTEN
tcp        0      0 127.0.0.1:56789         0.0.0.0:*               LISTEN
tcp6       0      0 :::56790                :::*                    LISTEN
"""


class ConnectTests(unittest.TestCase):
    def test_parse_used_ports_across_macos_and_linux(self):
        self.assertEqual(
            connect_mod.parse_used_ports(MACOS_NETSTAT_SAMPLE),
            {22, 56789, 56790, 56791},
        )
        self.assertEqual(
            connect_mod.parse_used_ports(LINUX_SS_SAMPLE),
            {22, 56789, 56790},
        )
        self.assertEqual(
            connect_mod.parse_used_ports(LINUX_NETSTAT_SAMPLE),
            {22, 56789, 56790},
        )

    def test_allocate_remote_reverse_port_skips_used_ports_on_macos(self):
        completed = subprocess.CompletedProcess(
            args=["ssh"], returncode=0, stdout=MACOS_NETSTAT_SAMPLE, stderr=""
        )
        with mock.patch.object(connect_mod.subprocess, "run", return_value=completed) as run_mock:
            port = connect_mod.allocate_remote_reverse_port("mac-mini")

        self.assertEqual(port, 56792)
        called_cmd = run_mock.call_args[0][0]
        self.assertEqual(called_cmd[:2], ["ssh", "mac-mini"])
        self.assertIn("netstat -anl -p tcp", called_cmd[2])

    def test_allocate_remote_reverse_port_raises_on_ssh_failure(self):
        failed = subprocess.CompletedProcess(
            args=["ssh"], returncode=255, stdout="", stderr="Permission denied"
        )
        with mock.patch.object(connect_mod.subprocess, "run", return_value=failed):
            with self.assertRaises(RuntimeError):
                connect_mod.allocate_remote_reverse_port("bad-host", "alice")

    def test_connect_on_macos_without_x11_or_wayland_envvars(self):
        clean_env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": os.environ.get("HOME", "/tmp")}
        fake_pubkey = connect_mod.CodeBackLocalED25519PubKey("ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAItest")

        with mock.patch.dict(connect_mod.os.environ, clean_env, clear=True):
            with mock.patch.object(connect_mod, "allocate_remote_reverse_port", return_value=56789):
                with mock.patch.object(connect_mod, "gather_local_ssh_pubkeys", return_value=(None, fake_pubkey, None)):
                    with mock.patch.object(connect_mod.os, "execvpe") as exec_mock:
                        connect_mod.connect_and_set_auto_reverse_port("linux-box")

        exe, argv, env = exec_mock.call_args[0]
        self.assertEqual(exe, "ssh")
        self.assertEqual(argv[:4], ["ssh", "-R", "56789:localhost:22", "linux-box"])
        self.assertIn("-oSendEnv=CODEBACK_REVERSE_PORT", argv)
        self.assertIn("-oSendEnv=CODEBACK_SOURCE_ADDR", argv)
        self.assertIn("-oSendEnv=CODEBACK_LOCAL_USER", argv)
        self.assertIn("-oSendEnv=CODEBACK_LOCAL_ED25519_PUBKEY", argv)
        self.assertNotIn("-oSendEnv=CODEBACK_XAUTHORITY", argv)
        self.assertNotIn("-oSendEnv=CODEBACK_XDISPLAY", argv)
        self.assertNotIn("-oSendEnv=CODEBACK_WAYLAND_DISPLAY", argv)
        self.assertEqual(env["CODEBACK_REVERSE_PORT"], "56789")
        self.assertEqual(env["CODEBACK_SOURCE_ADDR"], "linux-box")
        self.assertEqual(env["CODEBACK_LOCAL_USER"], connect_mod.DEFAULT_USERNAME)

    def test_connect_on_linux_with_x11_and_wayland_envvars(self):
        linux_env = {
            "PATH": "/usr/bin:/bin",
            "XAUTHORITY": "/home/david/.Xauthority",
            "DISPLAY": ":0",
            "WAYLAND_DISPLAY": "wayland-0",
        }
        with mock.patch.dict(connect_mod.os.environ, linux_env, clear=True):
            with mock.patch.object(connect_mod, "allocate_remote_reverse_port", return_value=56795):
                with mock.patch.object(connect_mod, "gather_local_ssh_pubkeys", return_value=(None, None, None)):
                    with mock.patch.object(connect_mod.os, "execvpe") as exec_mock:
                        connect_mod.connect_and_set_auto_reverse_port("mac-studio", "davxu")

        _, argv, env = exec_mock.call_args[0]
        self.assertEqual(argv[:4], ["ssh", "-R", "56795:localhost:22", "davxu@mac-studio"])
        self.assertIn("-oSendEnv=CODEBACK_XAUTHORITY", argv)
        self.assertIn("-oSendEnv=CODEBACK_XDISPLAY", argv)
        self.assertIn("-oSendEnv=CODEBACK_WAYLAND_DISPLAY", argv)
        self.assertEqual(env["CODEBACK_XAUTHORITY"], "/home/david/.Xauthority")
        self.assertEqual(env["CODEBACK_XDISPLAY"], ":0")
        self.assertEqual(env["CODEBACK_WAYLAND_DISPLAY"], "wayland-0")


class BackScriptsTests(unittest.TestCase):
    def test_editors_reuse_explicit_ssh_destination(self):
        host = "david-zenbook.local"
        target = f"david@{host}"
        folder = pathlib.Path("/home/david/my project")
        launchers = (
            (agyback_mod, agyback_mod.back_trigger_antigravity_ide),
            (codeback_mod, codeback_mod.back_trigger_vscode),
            (cursorback_mod, cursorback_mod.back_trigger_cursor),
            (devinback_mod, devinback_mod.back_trigger_devin_desktop),
            (zedback_mod, zedback_mod.back_trigger_zeditor),
        )
        for connect_args in ((target,), (host, "david")):
            with self.subTest(connect_args=connect_args):
                with (
                    mock.patch.object(connect_mod, "DEFAULT_USERNAME", "davxu"),
                    mock.patch.object(connect_mod, "allocate_remote_reverse_port", return_value=56789),
                    mock.patch.object(connect_mod, "gather_local_ssh_pubkeys", return_value=()),
                    mock.patch.object(connect_mod.os, "execvpe") as connect_ssh,
                ):
                    connect_mod.connect_and_set_auto_reverse_port(*connect_args)

                _, connect_command, session_env = connect_ssh.call_args.args
                self.assertEqual(connect_command[3], target)
                for mod, launch in launchers:
                    with self.subTest(editor=mod.__name__):
                        with (
                            mock.patch.dict(mod.os.environ, session_env, clear=True),
                            mock.patch.object(mod, "adjust_ssh_known_hosts"),
                            mock.patch.object(mod.subprocess, "run") as reverse_ssh,
                        ):
                            launch(folder, mod.ParsedEnvVars(), None)

                        command = reverse_ssh.call_args.args[0]
                        self.assertEqual(command[:4], ["ssh", "davxu@localhost", "-p", "56789"])
                        editor_args = shlex.split(command[4])
                        if mod is zedback_mod:
                            self.assertEqual(editor_args[-1], f"ssh://{target}/{folder}")
                        else:
                            self.assertEqual(editor_args[-3:], ["--remote", f"ssh-remote+{target}", str(folder)])

    def test_parsed_envvars_handles_macos_client_without_display_vars(self):
        env = {
            "CODEBACK_SOURCE_ADDR": "devbox",
            "CODEBACK_REVERSE_PORT": "56789",
            "CODEBACK_LOCAL_USER": "davxu",
        }
        for mod in (agyback_mod, codeback_mod, cursorback_mod, devinback_mod, zedback_mod):
            with mock.patch.dict(mod.os.environ, env, clear=True):
                parsed = mod.ParsedEnvVars()
                self.assertIsNone(parsed.xauthority)
                self.assertIsNone(parsed.xdisplay)
                self.assertIsNone(parsed.wayland_display)
                self.assertEqual(parsed.source_addr, "devbox")
                self.assertEqual(parsed.reverse_port, "56789")
                self.assertEqual(parsed.local_user, "davxu")
                self.assertEqual(mod.resolve_target_username(None, parsed), "davxu")
                self.assertEqual(mod.resolve_target_username("custom", parsed), "custom")

    def test_parsed_envvars_treats_legacy_null_wayland_as_none(self):
        env = {
            "CODEBACK_SOURCE_ADDR": "devbox",
            "CODEBACK_REVERSE_PORT": "56789",
            "CODEBACK_XAUTHORITY": "/home/u/.Xauthority",
            "CODEBACK_XDISPLAY": ":1",
            "CODEBACK_WAYLAND_DISPLAY": "NULL",
        }
        with mock.patch.dict(codeback_mod.os.environ, env, clear=True):
            parsed = codeback_mod.ParsedEnvVars()
            self.assertEqual(parsed.xauthority, "/home/u/.Xauthority")
            self.assertEqual(parsed.xdisplay, ":1")
            self.assertIsNone(parsed.wayland_display)

    def test_remote_launch_command_executes_candidate_with_spaces_in_sh_and_zsh(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = pathlib.Path(tmpdir)
            app_bin = tmp_path / "Applications" / "Visual Studio Code.app" / "Contents" / "Resources" / "app" / "bin" / "code"
            app_bin.parent.mkdir(parents=True)
            out_file = tmp_path / "captured.txt"
            app_bin.write_text(
                "#!/bin/sh\n"
                f'printf "%s\\n" "$DISPLAY" "$XAUTHORITY" "$WAYLAND_DISPLAY" "$@" > "{out_file}"\n'
            )
            app_bin.chmod(app_bin.stat().st_mode | stat.S_IXUSR)

            folder_arg = "/home/david/my 'quoted' project"
            cmd_str = codeback_mod.format_remote_launch_command(
                [("XAUTHORITY", None), ("DISPLAY", ":0"), ("WAYLAND_DISPLAY", "NULL")],
                ["/nonexistent/code", "$HOME/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code"],
                ["code"],
                ["-n", "--remote", "ssh-remote+linux-box", folder_arg],
                "codeback",
            )

            for shell_bin in ("/bin/sh", "/bin/zsh"):
                if not pathlib.Path(shell_bin).exists():
                    continue
                if out_file.exists():
                    out_file.unlink()
                proc_env = {"HOME": str(tmp_path), "PATH": "/usr/bin:/bin"}
                res = subprocess.run([shell_bin, "-c", cmd_str], env=proc_env, capture_output=True, text=True)
                self.assertEqual(res.returncode, 0, msg=f"{shell_bin} stderr: {res.stderr}")
                lines = out_file.read_text().splitlines()
                self.assertEqual(lines, [":0", "", "", "-n", "--remote", "ssh-remote+linux-box", folder_arg])

    def test_remote_launch_command_omits_env_prefix_when_no_display_vars(self):
        cmd_str = codeback_mod.format_remote_launch_command(
            [("XAUTHORITY", None), ("DISPLAY", None), ("WAYLAND_DISPLAY", None)],
            ["/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code"],
            ["code"],
            ["-n", "--remote", "ssh-remote+box", "/tmp/proj"],
            "codeback",
        )
        self.assertTrue(cmd_str.startswith("sh -c "))
        self.assertNotIn("WAYLAND_DISPLAY", cmd_str)

    def test_remote_launch_command_returns_127_when_missing(self):
        cmd_str = zedback_mod.format_remote_launch_command(
            [],
            ["/definitely/missing/zed"],
            ["definitely_missing_zed_bin"],
            ["-n", "ssh://box//tmp"],
            "zedback",
        )
        res = subprocess.run(["/bin/sh", "-c", cmd_str], env={"PATH": "/usr/bin:/bin"}, capture_output=True, text=True)
        self.assertEqual(res.returncode, 127)
        self.assertIn("zedback: could not find executable", res.stderr)

    def test_agyback_uses_antigravity_ide_candidates(self):
        env = {
            "CODEBACK_SOURCE_ADDR": "linux-box",
            "CODEBACK_REVERSE_PORT": "56789",
            "CODEBACK_LOCAL_USER": "davxu",
        }
        with mock.patch.dict(agyback_mod.os.environ, env, clear=True):
            parsed = agyback_mod.ParsedEnvVars()
            with mock.patch.object(agyback_mod, "adjust_ssh_known_hosts"):
                with mock.patch.object(
                    agyback_mod.subprocess,
                    "run",
                    return_value=subprocess.CompletedProcess(args=["ssh"], returncode=0),
                ) as run_mock:
                    rc = agyback_mod.back_trigger_antigravity_ide(
                        pathlib.Path("/home/david/repo"), parsed, None
                    )
        self.assertEqual(rc, 0)
        ssh_cmd = run_mock.call_args[0][0]
        self.assertEqual(ssh_cmd[:4], ["ssh", "davxu@localhost", "-p", "56789"])
        self.assertIn("/Applications/Antigravity IDE.app/Contents/Resources/app/bin/antigravity-ide", ssh_cmd[4])
        self.assertIn("/usr/bin/antigravity-ide", ssh_cmd[4])
        self.assertEqual(agyback_mod.FALLBACK_NAMES, ["antigravity-ide"])
        self.assertIn("agyback: could not find executable", ssh_cmd[4])

    def test_devinback_next_uses_next_candidates(self):
        env = {
            "CODEBACK_SOURCE_ADDR": "mac-mini",
            "CODEBACK_REVERSE_PORT": "56789",
            "CODEBACK_LOCAL_USER": "david",
            "CODEBACK_XDISPLAY": ":0",
        }
        with mock.patch.dict(devinback_mod.os.environ, env, clear=True):
            parsed = devinback_mod.ParsedEnvVars()
            with mock.patch.object(devinback_mod, "adjust_ssh_known_hosts"):
                with mock.patch.object(
                    devinback_mod.subprocess,
                    "run",
                    return_value=subprocess.CompletedProcess(args=["ssh"], returncode=0),
                ) as run_mock:
                    rc = devinback_mod.back_trigger_devin_desktop(
                        pathlib.Path("/Users/davxu/proj"), parsed, None, use_next=True
                    )
        self.assertEqual(rc, 0)
        ssh_cmd = run_mock.call_args[0][0]
        self.assertEqual(ssh_cmd[:4], ["ssh", "david@localhost", "-p", "56789"])
        self.assertIn("devin-desktop-next", ssh_cmd[4])
        self.assertIn("DISPLAY=:0", ssh_cmd[4])

    def test_zedback_uses_zed_scheme_and_macos_candidates(self):
        env = {
            "CODEBACK_SOURCE_ADDR": "linux-box",
            "CODEBACK_REVERSE_PORT": "56789",
            "CODEBACK_LOCAL_USER": "davxu",
        }
        with mock.patch.dict(zedback_mod.os.environ, env, clear=True):
            parsed = zedback_mod.ParsedEnvVars()
            with mock.patch.object(zedback_mod, "adjust_ssh_known_hosts"):
                with mock.patch.object(
                    zedback_mod.subprocess,
                    "run",
                    return_value=subprocess.CompletedProcess(args=["ssh"], returncode=0),
                ) as run_mock:
                    rc = zedback_mod.back_trigger_zeditor(
                        pathlib.Path("/home/david/repo"), parsed, None
                    )
        self.assertEqual(rc, 0)
        ssh_cmd = run_mock.call_args[0][0]
        self.assertEqual(ssh_cmd[:4], ["ssh", "davxu@localhost", "-p", "56789"])
        self.assertIn("/Applications/Zed.app/Contents/MacOS/cli", ssh_cmd[4])
        self.assertIn("ssh://linux-box//home/david/repo", ssh_cmd[4])

    def test_adjust_ssh_known_hosts_creates_dir_and_writes_normalized_keys(self):
        env = {
            "CODEBACK_SOURCE_ADDR": "devbox",
            "CODEBACK_REVERSE_PORT": "56789",
            "CODEBACK_LOCAL_ED25519_PUBKEY": "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAItest user@mac",
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            kh_path = pathlib.Path(tmpdir) / ".ssh" / "known_hosts"
            with mock.patch.dict(codeback_mod.os.environ, env, clear=True):
                parsed = codeback_mod.ParsedEnvVars()
                codeback_mod.adjust_ssh_known_hosts(parsed, known_host_file_path=kh_path, do_backup=False)
            content = kh_path.read_text()
            self.assertEqual(content, "[localhost]:56789 ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAItest\n")


if __name__ == "__main__":
    unittest.main()
