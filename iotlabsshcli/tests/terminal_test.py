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

"""Test the output of the commands on a terminal, and elsewhere."""

import json
from collections.abc import Callable, Iterator
from io import StringIO
from typing import Any
from unittest.mock import patch

from pytest import MonkeyPatch, fixture, mark

from iotlabsshcli.parser import open_linux_parser


class Terminal(StringIO):
    """A terminal."""

    def isatty(self) -> bool:
        return True


Output = Callable[..., str]


@fixture(name="output")
def _output(monkeypatch: MonkeyPatch) -> Iterator[Output]:
    """What iotlab-ssh writes on a terminal without colors, or on another output."""
    monkeypatch.setenv("TERM", "dumb")
    monkeypatch.setattr("iotlabcli.auth.get_user_credentials", lambda *_: ("jdoe", "secret"))
    monkeypatch.setattr("iotlabcli.parser.common.sites_list", lambda: ["saclay", "grenoble"])
    monkeypatch.setattr(
        "iotlabcli.rest.Api.get_experiment_info",
        lambda *_: {"items": [{"network_address": "a8-1.saclay.iot-lab.info"}]},
    )

    with patch("iotlabsshcli.open_linux.OpenLinuxSsh") as ssh:

        def run(args: list[str], results: dict[str, list[str]], stdout: StringIO) -> str:
            ssh.return_value.run.return_value = results
            ssh.return_value.wait.return_value = results
            with patch("sys.stdout", stdout):
                open_linux_parser.main(["-i", "123", *args])
            return stdout.getvalue()

        yield run


def _hosts(names: str) -> list[str]:
    """Hosts of Saclay."""
    return [f"{name}.saclay.iot-lab.info" for name in names.split()]


RESULTS = {"0": _hosts("node-a8-1 node-a8-2 node-a8-4"), "1": _hosts("node-a8-3")}


@mark.parametrize(
    "command, results, expected",
    [
        ("run-cmd", RESULTS, "3 done    saclay,a8,1-2+4\n1 failed  saclay,a8,3\n"),
        ("wait-for-boot", RESULTS, "3 success  saclay,a8,1-2+4\n1 failed   saclay,a8,3\n"),
        # the names of the -l option: without node- for the nodes that have a gateway
        (
            "run-cmd",
            {"0": _hosts("node-rpi3-1 jetson-nano-1 node-custom-7")},
            "3 done  saclay,jetson-nano,1\n        saclay,node-custom,7\n        saclay,rpi3,1\n",
        ),
        # on the SSH frontends
        ("run-cmd", {"0": ["saclay.iot-lab.info"]}, "1 done  saclay.iot-lab.info\n"),
    ],
    ids=["run-cmd", "wait-for-boot", "names", "frontend"],
)
def test_terminal(output: Output, command: str, results: Any, expected: str) -> None:
    """Test the nodes per result, as they are given to the -l option."""
    args = [command] + (["test"] if command == "run-cmd" else [])
    shown = output(args, results, Terminal())
    assert [line.rstrip() for line in shown.splitlines()] == expected.splitlines()


@mark.parametrize(
    "args, stdout",
    [
        (["run-cmd", "test"], StringIO()),
        (["run-cmd", "test", "--json"], Terminal()),
        (["--json", "run-cmd", "test"], Terminal()),
    ],
    ids=["pipe", "json", "json before the command"],
)
def test_json(output: Output, args: list[str], stdout: StringIO) -> None:
    """Test the JSON of the scripts, the names of the hosts in it."""
    assert json.loads(output(args, RESULTS, stdout)) == {"run-cmd": RESULTS}


def test_query(output: Output) -> None:
    """Test --jmespath and --format on a terminal, as in a pipe."""
    args = ["--jmespath", '"run-cmd"."1"', "--format", '" ".join', "run-cmd", "test"]
    assert output(args, RESULTS, Terminal()) == "node-a8-3.saclay.iot-lab.info\n"
