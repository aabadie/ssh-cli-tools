# -*- coding: utf-8 -*-

# This file is a part of IoT-LAB ssh-cli-tools
# Copyright (C) 2015 INRIA (Contact: admin@iot-lab.info)
# Contributor(s) : see AUTHORS file
#
# This software is governed by the CeCILL license under French law
# and abiding by the rules of distribution of free software.  You can  use,
# modify and/ or redistribute the software under the terms of the CeCILL
# license as circulated by CEA, CNRS and INRIA at the following URL
# http://www.cecill.info.
#
# As a counterpart to the access to the source code and  rights to copy,
# modify and redistribute granted by the license, users are provided only
# with a limited warranty  and the software's author,  the holder of the
# economic rights,  and the successive licensors  have only  limited
# liability.
#
# The fact that you are presently reading this means that you have had
# knowledge of the CeCILL license and that you accept its terms.

"""Tests for iotlabsshcli.open_linux package."""

import asyncio
import os
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import asyncssh
from pytest import CaptureFixture, fixture, mark, raises

from iotlabsshcli.open_linux import _nodes_grouped, run_script
from iotlabsshcli.sshlib import OpenLinuxSsh

from .open_linux_test import _GRENOBLE_NODES, _ROOT_NODES, _SACLAY_NODES


def _make_conn(exit_status: int = 0, stdout: str = "test", stderr: str = "") -> MagicMock:
    """Return a mock asyncssh connection usable as an async context manager."""
    run_result = MagicMock()
    run_result.exit_status = exit_status
    run_result.stdout = stdout
    run_result.stderr = stderr

    conn = MagicMock()
    conn.__aenter__ = AsyncMock(return_value=conn)
    conn.__aexit__ = AsyncMock(return_value=False)
    conn.run = AsyncMock(return_value=run_result)

    sftp = MagicMock()
    sftp.__aenter__ = AsyncMock(return_value=sftp)
    sftp.__aexit__ = AsyncMock(return_value=False)
    sftp.put = AsyncMock()
    sftp.makedirs = AsyncMock()
    conn.start_sftp_client = MagicMock(return_value=sftp)

    return conn


@mark.parametrize("run_on_frontend", [False, True])
def test_run(run_on_frontend: bool) -> None:
    """Test running commands on ssh nodes."""
    config_ssh = {"user": "username", "exp_id": 123}
    groups = _nodes_grouped(_ROOT_NODES)
    node_ssh = OpenLinuxSsh(config_ssh, groups, verbose=True)

    conn_ok = _make_conn(exit_status=0)
    conn_fail = _make_conn(exit_status=1)

    def connect_side_effect(host: str, **_: Any) -> MagicMock:
        return conn_ok if "saclay" in host else conn_fail

    with patch(
        "iotlabsshcli.sshlib.open_linux_ssh.asyncssh.connect",
        side_effect=connect_side_effect,
    ):
        ret = node_ssh.run("test", with_proxy=not run_on_frontend)

    if run_on_frontend:
        assert ret == {"0": ["saclay.iot-lab.info"], "1": ["grenoble.iot-lab.info"]}
    else:
        assert ret == {"0": _SACLAY_NODES, "1": _GRENOBLE_NODES}


def test_scp(tmp_path: Path) -> None:
    """Test copying a file to SSH frontend nodes."""
    source = tmp_path / "test_src"
    source.touch()
    config_ssh = {"user": "username", "exp_id": 123}
    groups = _nodes_grouped(_ROOT_NODES)
    node_ssh = OpenLinuxSsh(config_ssh, groups, verbose=True)

    conn = _make_conn()

    with patch(
        "iotlabsshcli.sshlib.open_linux_ssh.asyncssh.connect",
        return_value=conn,
    ):
        ret = node_ssh.scp(str(source), "test_dst")

    assert conn.start_sftp_client.call_count == 2
    assert set(ret["0"]) == {"saclay.iot-lab.info", "grenoble.iot-lab.info"}
    assert ret.get("1", []) == []
    # a file name alone: no directory to create
    conn.start_sftp_client.return_value.makedirs.assert_not_awaited()

    conn.start_sftp_client.return_value.put.side_effect = asyncssh.SFTPError(
        asyncssh.FX_FAILURE, "error"
    )
    with patch(
        "iotlabsshcli.sshlib.open_linux_ssh.asyncssh.connect",
        return_value=conn,
    ):
        ret = node_ssh.scp(str(source), "test_dst")

    assert set(ret["1"]) == {"saclay.iot-lab.info", "grenoble.iot-lab.info"}
    assert ret.get("0", []) == []


class _OpenServer(asyncssh.SSHServer):
    """An SSH server that lets everyone in, and go through it."""

    def begin_auth(self, username: str) -> bool:
        """No authentication, whoever the user is."""
        del username
        return False

    def connection_requested(self, *_: Any) -> bool:
        """The nodes are reached through the SSH frontend."""
        return True


class _LocalSsh(threading.Thread):
    """SSH frontend and nodes on the loopback.

    The files are copied in a directory, the commands are noted, not run.
    """

    def __init__(self, home: Path) -> None:
        super().__init__(daemon=True)
        self.home = home
        self.port = 0
        self.commands: list[str | None] = []
        self.term_types: set[str | None] = set()
        self._loop = asyncio.new_event_loop()
        self._ready = threading.Event()

    def _execute(self, process: asyncssh.SSHServerProcess) -> None:
        """Note a command and the type of its terminal, None without terminal."""
        self.commands.append(process.command)
        self.term_types.add(process.term_type)
        process.exit(0)

    def run(self) -> None:
        asyncio.set_event_loop(self._loop)
        server = self._loop.run_until_complete(
            asyncssh.listen(
                "127.0.0.1",
                0,
                server_host_keys=[asyncssh.generate_private_key("ssh-ed25519")],
                server_factory=_OpenServer,
                process_factory=self._execute,
                sftp_factory=lambda chan: asyncssh.SFTPServer(chan, chroot=str(self.home)),
            )
        )
        self.port = server.sockets[0].getsockname()[1]
        self._ready.set()
        self._loop.run_forever()
        server.close()
        self._loop.run_until_complete(server.wait_closed())
        self._loop.close()

    def __enter__(self) -> "_LocalSsh":
        self.start()
        assert self._ready.wait(10)
        return self

    def __exit__(self, *_: Any) -> None:
        self._loop.call_soon_threadsafe(self._loop.stop)
        self.join(10)


@fixture(name="local_ssh")
def _local_ssh(tmp_path: Path) -> Iterator[_LocalSsh]:
    """A real SSH server for all the hosts: a mock takes any path, any option."""
    home = tmp_path / "home"
    home.mkdir()
    connect = asyncssh.connect

    with _LocalSsh(home) as server:

        def local_connect(_: str, **kwargs: Any) -> Any:
            return connect("127.0.0.1", server.port, **kwargs)

        with patch(
            "iotlabsshcli.sshlib.open_linux_ssh.asyncssh.connect",
            side_effect=local_connect,
        ):
            yield server


def test_scp_creates_the_remote_directory(local_ssh: _LocalSsh, tmp_path: Path) -> None:
    """Test copying a file in a directory the SSH frontend does not have yet.

    The first copy of an account.
    """
    source = tmp_path / "firmware.elf"
    source.write_bytes(b"firmware")
    groups = {"saclay.iot-lab.info": ["node-a8-1.saclay.iot-lab.info"]}
    node_ssh = OpenLinuxSsh({"user": "username", "exp_id": 123}, groups)

    first = node_ssh.scp(str(source), "shared/.iotlabsshcli/firmware.elf")
    again = node_ssh.scp(str(source), "shared/.iotlabsshcli/firmware.elf")

    assert first == {"0": ["saclay.iot-lab.info"]}
    copied = local_ssh.home / "shared" / ".iotlabsshcli" / "firmware.elf"
    assert copied.read_bytes() == b"firmware"
    # the directory is there the next time
    assert again == first


@mark.parametrize("run_on_frontend", [False, True])
def test_run_script(local_ssh: _LocalSsh, tmp_path: Path, run_on_frontend: bool) -> None:
    """Test running a script: copied, made executable, started in a screen."""
    script = tmp_path / "script.sh"
    script.write_text("#!/bin/bash\n")
    site, node = "saclay.iot-lab.info", "node-a8-1.saclay.iot-lab.info"

    result = run_script(
        {"user": "username", "exp_id": 123}, [node], str(script), run_on_frontend=run_on_frontend
    )

    assert result == {"run-script": {"0": [site if run_on_frontend else node]}}
    assert (local_ssh.home / "shared" / ".iotlabsshcli" / "script.sh").exists()
    assert local_ssh.commands == [
        "chmod +x shared/.iotlabsshcli/script.sh",
        "screen -X -S username-123 quit",
        "source /etc/profile && screen -S username-123 "
        '-dm bash -c "shared/.iotlabsshcli/script.sh"',
    ]
    # without a terminal: it would end the script with the connection
    assert local_ssh.term_types == {None}


@mark.parametrize(
    "error", [asyncssh.ConnectionLost("lost"), OSError("refused"), asyncio.TimeoutError()]
)
def test_run_host_not_reached(error: Exception, tmp_path: Path) -> None:
    """Test that a host that cannot be reached is a failed one."""
    source = tmp_path / "test_src"
    source.touch()
    node_ssh = OpenLinuxSsh({"user": "username", "exp_id": 123}, _nodes_grouped(_SACLAY_NODES))

    with patch("iotlabsshcli.sshlib.open_linux_ssh.asyncssh.connect", side_effect=error):
        assert node_ssh.run("test") == {"1": _SACLAY_NODES}
        assert node_ssh.scp(str(source), "test_dst") == {"1": ["saclay.iot-lab.info"]}


def test_scp_local_file_error(tmp_path: Path) -> None:
    """Test that an error of the local file is not taken for a failed host."""
    node_ssh = OpenLinuxSsh({"user": "username", "exp_id": 123}, _nodes_grouped(_SACLAY_NODES))

    with patch(
        "iotlabsshcli.sshlib.open_linux_ssh.asyncssh.connect", return_value=_make_conn()
    ) as connect:
        with raises(FileNotFoundError):
            node_ssh.scp(str(tmp_path / "missing.elf"), "test_dst")

    connect.assert_not_called()


def _connect_to(hosts: dict[str, Any]) -> Any:
    """Patch the connections: the one of each host, or its error."""

    def connect(host: str, **_: Any) -> Any:
        conn = hosts.get(host, _make_conn())
        if isinstance(conn, Exception):
            raise conn
        return conn

    return patch("iotlabsshcli.sshlib.open_linux_ssh.asyncssh.connect", side_effect=connect)


def test_run_verbose(capsys: CaptureFixture[str]) -> None:
    """Test the output of the commands, each line with the name of its host."""
    ok, failed, off, slow = _SACLAY_NODES[:4]
    hosts = {
        ok: _make_conn(stdout="Linux\narmv7l\n"),
        failed: _make_conn(127, stdout="before\n", stderr="sh: nope: not found\n"),
        off: OSError("No route to host"),
        slow: asyncio.TimeoutError(),
    }
    config_ssh = {"user": "username", "exp_id": 123}
    expected = {"0": [ok], "1": [failed, off, slow]}

    with _connect_to(hosts):
        assert OpenLinuxSsh(config_ssh, _nodes_grouped(list(hosts))).run("test") == expected
        assert capsys.readouterr() == ("", "")

        node_ssh = OpenLinuxSsh(config_ssh, _nodes_grouped(list(hosts)), verbose=True)
        assert node_ssh.run("test") == expected

    out, err = capsys.readouterr()
    assert out.splitlines() == [f"[{ok}]\tLinux", f"[{ok}]\tarmv7l", f"[{failed}]\tbefore"]
    assert err.splitlines() == [
        f"[{failed}]\tsh: nope: not found",
        f"[{off}]\tNo route to host",
        f"[{slow}]\tTimeoutError",
    ]


def test_run_one_connection_to_the_frontend() -> None:
    """Test that the nodes of a site share the connection to its SSH frontend.

    An OpenSSH server refuses some connections when there are more than 10 at once.
    """
    node_ssh = OpenLinuxSsh({"user": "username", "exp_id": 123}, _nodes_grouped(_ROOT_NODES))

    with _connect_to({}) as connect:
        assert node_ssh.run("test") == {"0": sorted(_ROOT_NODES)}

    users = {call.args[0]: call.kwargs["username"] for call in connect.call_args_list}
    assert connect.call_count == len(users)
    assert users == {
        "saclay.iot-lab.info": "username",
        "grenoble.iot-lab.info": "username",
        **{node: "root" for node in _ROOT_NODES},
    }


def test_run_frontend_not_reached(capsys: CaptureFixture[str]) -> None:
    """Test that all the nodes behind an SSH frontend that refuses the user are failed."""
    node_ssh = OpenLinuxSsh(
        {"user": "username", "exp_id": 123}, _nodes_grouped(_ROOT_NODES), verbose=True
    )

    with _connect_to({"saclay.iot-lab.info": asyncssh.PermissionDenied("Permission denied")}):
        assert node_ssh.run("test") == {"0": _GRENOBLE_NODES, "1": _SACLAY_NODES}

    # once, with the name of the frontend
    assert capsys.readouterr().err == "[saclay.iot-lab.info]\tPermission denied\n"


def test_scp_verbose(capsys: CaptureFixture[str], tmp_path: Path) -> None:
    """Test that the reason of a failed copy is told."""
    source = tmp_path / "test_src"
    source.touch()
    site = "saclay.iot-lab.info"
    node_ssh = OpenLinuxSsh(
        {"user": "username", "exp_id": 123}, _nodes_grouped(_SACLAY_NODES), verbose=True
    )

    with _connect_to({site: asyncssh.PermissionDenied("Permission denied")}):
        assert node_ssh.scp(str(source), "test_dst") == {"1": [site]}

    assert capsys.readouterr() == ("", f"[{site}]\tPermission denied\n")


def test_wait_verbose(capsys: CaptureFixture[str]) -> None:
    """Test that the nodes that have not booted yet are not errors."""
    node = _SACLAY_NODES[0]
    node_ssh = OpenLinuxSsh(
        {"user": "username", "exp_id": 123}, _nodes_grouped([node]), verbose=True
    )
    answers = [OSError("Connection refused"), _make_conn(stdout=" 16:17 up 0 min\n")]

    def connect(host: str, **_: Any) -> Any:
        answer = answers.pop(0) if host == node else _make_conn()
        if isinstance(answer, Exception):
            raise answer
        return answer

    with patch("iotlabsshcli.sshlib.open_linux_ssh.asyncssh.connect", side_effect=connect):
        assert node_ssh.wait(120) == {"0": [node]}

    assert capsys.readouterr() == (f"[{node}]\t 16:17 up 0 min\n", "")


def test_wait_frontend_not_reached(capsys: CaptureFixture[str]) -> None:
    """Test that the nodes behind an SSH frontend that does not answer are failed in the end."""
    node_ssh = OpenLinuxSsh(
        {"user": "username", "exp_id": 123}, _nodes_grouped(_SACLAY_NODES), verbose=True
    )

    with _connect_to({"saclay.iot-lab.info": OSError("Connection refused")}) as connect:
        assert node_ssh.wait(1) == {"1": _SACLAY_NODES}

    # asked again until the end, without a message each time
    assert connect.call_count > 1
    assert capsys.readouterr() == ("", "")


def test_run_other_error() -> None:
    """Test that an error of the code is not taken for a failed host."""
    node_ssh = OpenLinuxSsh({"user": "username", "exp_id": 123}, _nodes_grouped(_SACLAY_NODES))
    conn = _make_conn()
    conn.run.side_effect = TypeError("unexpected keyword argument")

    with patch("iotlabsshcli.sshlib.open_linux_ssh.asyncssh.connect", return_value=conn):
        with raises(TypeError):
            node_ssh.run("test")


def test_run_with_ssh_key() -> None:
    """Test that a configured SSH_KEY is forwarded as client_keys."""
    config_ssh = {"user": "username", "exp_id": 123}
    groups = _nodes_grouped(_ROOT_NODES)
    node_ssh = OpenLinuxSsh(config_ssh, groups)

    conn = _make_conn(exit_status=0)

    with patch("iotlabsshcli.sshlib.open_linux_ssh.SSH_KEY", "~/.ssh/id_rsa"):
        with patch(
            "iotlabsshcli.sshlib.open_linux_ssh.asyncssh.connect",
            return_value=conn,
        ) as mock_connect:
            node_ssh.run("uptime")

    call_kwargs = mock_connect.call_args_list[0][1]
    assert "client_keys" in call_kwargs
    assert call_kwargs["client_keys"] == [os.path.expanduser("~/.ssh/id_rsa")]


def test_wait_all_boot() -> None:
    """Test waiting for ssh nodes to become available."""
    config_ssh = {"user": "username", "exp_id": 123}
    groups = _nodes_grouped(_ROOT_NODES)
    node_ssh = OpenLinuxSsh(config_ssh, groups, verbose=True)

    conn = _make_conn(exit_status=0)

    with patch(
        "iotlabsshcli.sshlib.open_linux_ssh.asyncssh.connect",
        return_value=conn,
    ):
        result = node_ssh.wait(120)

    assert result == {"0": sorted(_ROOT_NODES)}
