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

"""Tests for iotlabsshcli.parser.open_linux package."""

from io import StringIO
from typing import Any
from unittest.mock import Mock, patch

import jmespath

from iotlabsshcli._deprecated import _main as _deprecated_main
from iotlabsshcli._deprecated import open_a8_cli
from iotlabsshcli.parser import open_linux_parser

from .iotlabsshcli_mock import MainMock

# pylint: disable=too-many-public-methods
# pylint: disable=too-few-public-methods


class TestMainNodeParser(MainMock):
    """Test open-linux-cli main parser."""

    _nodes = [f"a8-{i}.saclay.iot-lab.info" for i in range(1, 6)]
    _root_nodes = [f"node-{node}" for node in _nodes]

    @patch("iotlabsshcli.open_linux.flash")
    @patch("iotlabcli.parser.common.list_nodes")
    def test_main_flash(self, list_nodes: Any, flash: Any) -> None:
        """Run the parser.node.main with update subparser function."""

        flash.return_value = {"result": "test"}
        list_nodes.return_value = self._nodes

        args = ["flash", "firmware.elf", "-l", "saclay,a8,1-5"]
        open_linux_parser.main(args)
        list_nodes.assert_called_with(self.api, 123, [self._nodes], None)
        flash.assert_called_with(
            {"user": "username", "exp_id": 123}, self._root_nodes, "firmware.elf", verbose=False
        )

        exp_info_res = {"items": [{"network_address": node} for node in self._nodes]}
        with patch.object(self.api, "get_experiment_info", Mock(return_value=exp_info_res)):
            list_nodes.return_value = []
            args = ["flash", "firmware.elf"]
            open_linux_parser.main(args)
            list_nodes.assert_called_with(self.api, 123, None, None)
            flash.assert_called_with(
                {"user": "username", "exp_id": 123},
                self._root_nodes,
                "firmware.elf",
                verbose=False,
            )

    @patch("iotlabsshcli.open_linux.reset")
    @patch("iotlabcli.parser.common.list_nodes")
    def test_main_reset(self, list_nodes: Any, reset: Any) -> None:
        """Run the parser.node.main with reset subparser function."""
        reset.return_value = {"result": "test"}
        list_nodes.return_value = self._nodes

        args = ["reset", "-l", "saclay,a8,1-5"]
        open_linux_parser.main(args)
        list_nodes.assert_called_with(self.api, 123, [self._nodes], None)
        reset.assert_called_with(
            {"user": "username", "exp_id": 123}, self._root_nodes, verbose=False
        )

        exp_info_res = {"items": [{"network_address": node} for node in self._nodes]}
        with patch.object(self.api, "get_experiment_info", Mock(return_value=exp_info_res)):
            list_nodes.return_value = []
            args = ["reset"]
            open_linux_parser.main(args)
            list_nodes.assert_called_with(self.api, 123, None, None)
            reset.assert_called_with(
                {"user": "username", "exp_id": 123}, self._root_nodes, verbose=False
            )

    @patch("iotlabsshcli.open_linux.wait_for_boot")
    @patch("iotlabcli.parser.common.list_nodes")
    def test_main_wait_for_boot(self, list_nodes: Any, wait_for_boot: Any) -> None:
        """Run the parser.node.main with wait-for-boot subparser function."""
        wait_for_boot.return_value = {"result": "test"}
        list_nodes.return_value = self._nodes

        args = ["wait-for-boot", "-l", "saclay,a8,1-5"]
        open_linux_parser.main(args)
        list_nodes.assert_called_with(self.api, 123, [self._nodes], None)
        wait_for_boot.assert_called_with(
            {"user": "username", "exp_id": 123}, self._root_nodes, max_wait=120, verbose=False
        )

        args = ["wait-for-boot", "--max-wait", "10", "-l", "saclay,a8,1-5"]
        open_linux_parser.main(args)
        list_nodes.assert_called_with(self.api, 123, [self._nodes], None)
        wait_for_boot.assert_called_with(
            {"user": "username", "exp_id": 123}, self._root_nodes, max_wait=10, verbose=False
        )

        exp_info_res = {"items": [{"network_address": node} for node in self._nodes]}
        with patch.object(self.api, "get_experiment_info", Mock(return_value=exp_info_res)):
            list_nodes.return_value = []
            args = ["wait-for-boot"]
            open_linux_parser.main(args)
            list_nodes.assert_called_with(self.api, 123, None, None)
            wait_for_boot.assert_called_with(
                {"user": "username", "exp_id": 123}, self._root_nodes, max_wait=120, verbose=False
            )

    @patch("iotlabsshcli.open_linux.run_script")
    @patch("iotlabcli.parser.common.list_nodes")
    def test_main_run_script(self, list_nodes: Any, run_script: Any) -> None:
        """Run the parser.node.main with run-script subparser function."""
        run_script.return_value = {"result": "test"}
        list_nodes.return_value = self._nodes

        args = ["run-script", "script.sh", "-l", "saclay,a8,1-5"]
        open_linux_parser.main(args)
        list_nodes.assert_called_with(self.api, 123, [self._nodes], None)
        run_script.assert_called_with(
            {"user": "username", "exp_id": 123},
            self._root_nodes,
            "script.sh",
            False,
            verbose=False,
        )

        args = ["run-script", "script.sh", "--frontend", "-l", "saclay,a8,1-5"]
        open_linux_parser.main(args)
        list_nodes.assert_called_with(self.api, 123, [self._nodes], None)
        run_script.assert_called_with(
            {"user": "username", "exp_id": 123}, self._root_nodes, "script.sh", True, verbose=False
        )

        exp_info_res = {"items": [{"network_address": node} for node in self._nodes]}
        with patch.object(self.api, "get_experiment_info", Mock(return_value=exp_info_res)):
            list_nodes.return_value = []
            args = ["run-script", "script.sh"]
            open_linux_parser.main(args)
            list_nodes.assert_called_with(self.api, 123, None, None)
            run_script.assert_called_with(
                {"user": "username", "exp_id": 123},
                self._root_nodes,
                "script.sh",
                False,
                verbose=False,
            )

    @patch("iotlabsshcli.open_linux.run_cmd")
    @patch("iotlabcli.parser.common.list_nodes")
    def test_main_run_cmd(self, list_nodes: Any, run_cmd: Any) -> None:
        """Run the parser.node.main with run-cmd subparser function."""
        run_cmd.return_value = {"result": "test"}
        list_nodes.return_value = self._nodes

        args = ["run-cmd", "uname -a", "-l", "saclay,a8,1-5"]
        open_linux_parser.main(args)
        list_nodes.assert_called_with(self.api, 123, [self._nodes], None)
        run_cmd.assert_called_with(
            {"user": "username", "exp_id": 123}, self._root_nodes, "uname -a", False, verbose=False
        )

        args = ["run-cmd", "uname -a", "--frontend", "-l", "saclay,a8,1-5"]
        open_linux_parser.main(args)
        list_nodes.assert_called_with(self.api, 123, [self._nodes], None)
        run_cmd.assert_called_with(
            {"user": "username", "exp_id": 123}, self._root_nodes, "uname -a", True, verbose=False
        )

        exp_info_res = {"items": [{"network_address": node} for node in self._nodes]}
        with patch.object(self.api, "get_experiment_info", Mock(return_value=exp_info_res)):
            list_nodes.return_value = []
            args = ["run-cmd", "uname -a"]
            open_linux_parser.main(args)
            list_nodes.assert_called_with(self.api, 123, None, None)
            run_cmd.assert_called_with(
                {"user": "username", "exp_id": 123},
                self._root_nodes,
                "uname -a",
                False,
                verbose=False,
            )

    @patch("iotlabsshcli.open_linux.copy_file")
    @patch("iotlabcli.parser.common.list_nodes")
    def test_main_copy_file(self, list_nodes: Any, copy_file: Any) -> None:
        """Run the parser.node.main with copy-file subparser function."""
        copy_file.return_value = {"result": "test"}
        list_nodes.return_value = self._nodes

        args = ["copy-file", "script.sh", "-l", "saclay,a8,1-5"]
        open_linux_parser.main(args)
        list_nodes.assert_called_with(self.api, 123, [self._nodes], None)
        copy_file.assert_called_with(
            {"user": "username", "exp_id": 123}, self._root_nodes, "script.sh", verbose=False
        )

        exp_info_res = {"items": [{"network_address": node} for node in self._nodes]}
        with patch.object(self.api, "get_experiment_info", Mock(return_value=exp_info_res)):
            list_nodes.return_value = []
            args = ["copy-file", "script.sh"]
            open_linux_parser.main(args)
            list_nodes.assert_called_with(self.api, 123, None, None)
            copy_file.assert_called_with(
                {"user": "username", "exp_id": 123}, self._root_nodes, "script.sh", verbose=False
            )

    def test_main_unknown_function(self) -> None:
        """Run the parser.node.main with an unknown function."""
        args = ["unknown-cmd"]
        self.assertRaises(SystemExit, open_linux_parser.main, args)

    @patch("iotlabcli.parser.common.list_nodes")
    def test_run_unknown_function(self, list_nodes: Any) -> None:
        """Run the parser.node.main with an unknown function."""
        list_nodes.return_value = self._nodes
        opts = open_linux_parser.parse_options().parse_args(["reset", "-l", "saclay,a8,1-5"])
        opts.command = "unknown-cmd"
        with self.assertRaisesRegex(ValueError, "Unknown command unknown-cmd"):
            open_linux_parser.open_linux_parse_and_run(opts)

    @patch("iotlabsshcli.open_linux.reset")
    @patch("iotlabcli.parser.common.list_nodes")
    @patch("iotlabcli.parser.common.print_result")
    def test_reset_jmespath(self, print_result: Any, list_nodes: Any, reset: Any) -> None:
        """Run reset subparser function with jmespath options."""
        reset.return_value = {"result": "test"}
        list_nodes.return_value = self._nodes

        args = ["--jmespath='test'", "--fmt='int'", "reset", "-l", "saclay,a8,1-5"]
        open_linux_parser.main(args)

        print_result.assert_called_once()
        args, _ = print_result.call_args
        self.assertEqual(len(args), 3)
        self.assertEqual(args[0], {"result": "test"})
        self.assertTrue(isinstance(args[1], jmespath.parser.ParsedResult))
        self.assertEqual(args[2], "int")

    @patch("iotlabsshcli.open_linux.reset")
    @patch("iotlabsshcli.open_linux.flash")
    @patch("iotlabcli.parser.common.list_nodes")
    @patch("iotlabcli.parser.common.print_result")
    def test_deprecated_parser(
        self, print_result: Any, list_nodes: Any, flash: Any, reset: Any
    ) -> None:
        """Run deprecated subparsers."""
        reset.return_value = flash.return_value = {"result": "test"}
        list_nodes.return_value = self._nodes

        # call deprecated subparser
        args = ["reset-m3", "-h"]
        self.assertRaises(SystemExit, open_linux_parser.main, args)

        args = ["flash-m3", "firmware.elf", "-l", "saclay,a8,1-5"]
        open_linux_parser.main(args)
        print_result.assert_called()
        args, _ = print_result.call_args
        self.assertEqual(len(args), 3)
        self.assertEqual(args[0], {"result": "test"})
        self.assertEqual(args[1], None)
        self.assertEqual(args[2], None)

        args = ["reset-m3", "-l", "saclay,a8,1-5"]
        open_linux_parser.main(args)
        print_result.assert_called()
        args, _ = print_result.call_args
        self.assertEqual(len(args), 3)
        self.assertEqual(args[0], {"result": "test"})
        self.assertEqual(args[1], None)
        self.assertEqual(args[2], None)

    @patch("iotlabsshcli.open_linux.run_cmd")
    def test_nodes_of_experiment(self, run_cmd: Any) -> None:
        """All the Linux nodes of the experiment, on the hosts of their Linux."""
        nodes = ["m3-1", "a8-1", "rpi3-2", "jetson-nano-1", "jetson-orin-3", "rpi4-1"]
        nodes += ["rpi5-1", "node-custom-7", "custom-4", "samr21-1"]
        exp_nodes = {
            "items": [{"network_address": f"{node}.saclay.iot-lab.info"} for node in nodes]
        }
        # an A8 or Raspberry Pi 3 node has the name of its gateway, the other
        # Linux nodes have no gateway
        hosts = ["node-a8-1", "node-rpi3-2", "jetson-nano-1", "jetson-orin-3", "rpi4-1"]
        hosts += ["rpi5-1", "node-custom-7"]
        run_cmd.return_value = {"run-cmd": {}}

        with patch.object(self.api, "get_experiment_info", Mock(return_value=exp_nodes)):
            with patch("sys.stderr", StringIO()) as stderr:
                open_linux_parser.main(["run-cmd", "test"])

        self.assertEqual(
            run_cmd.call_args[0][1], [f"{host}.saclay.iot-lab.info" for host in hosts]
        )
        self.assertEqual(stderr.getvalue(), "")

    @patch("iotlabsshcli.open_linux.run_cmd")
    def test_nodes_without_linux(self, run_cmd: Any) -> None:
        """Nodes without Linux given with -l: ignored, not without a word."""
        run_cmd.return_value = {"run-cmd": {}}

        with patch("sys.stderr", StringIO()) as stderr:
            open_linux_parser.main(["run-cmd", "test", "-l", "saclay,m3,1-2", "-l", "saclay,a8,1"])

        self.assertEqual(run_cmd.call_args[0][1], ["node-a8-1.saclay.iot-lab.info"])
        self.assertEqual(stderr.getvalue(), "Nodes without Linux ignored: 2\n")

    @patch("iotlabsshcli.open_linux.flash")
    @patch("iotlabsshcli.open_linux.reset")
    def test_nodes_with_co_microcontroller(self, reset: Any, flash: Any) -> None:
        """flash and reset: the nodes without gateway have no co-microcontroller."""
        reset.return_value = flash.return_value = {"result": {}}
        nodes = [f"{node}.saclay.iot-lab.info" for node in ("a8-1", "jetson-nano-1", "rpi3-1")]
        exp_nodes = {"items": [{"network_address": node} for node in nodes]}
        hosts = ["node-a8-1.saclay.iot-lab.info", "node-rpi3-1.saclay.iot-lab.info"]

        with patch.object(self.api, "get_experiment_info", Mock(return_value=exp_nodes)):
            with patch("sys.stderr", StringIO()) as stderr:
                open_linux_parser.main(["flash", "firmware.elf"])
                open_linux_parser.main(["reset"])
        self.assertEqual(flash.call_args[0][1], hosts)
        self.assertEqual(reset.call_args[0][1], hosts)
        self.assertEqual(stderr.getvalue(), "")

        selected = ["-l", "saclay,a8,1", "-l", "saclay,jetson-nano,1"]
        with patch("sys.stderr", StringIO()) as stderr:
            open_linux_parser.main(["reset", *selected])
        self.assertEqual(reset.call_args[0][1], hosts[:1])
        self.assertEqual(stderr.getvalue(), "Nodes without a co-microcontroller ignored: 1\n")

        flash.reset_mock()
        with patch("sys.stderr", StringIO()) as stderr:
            args = ["flash", "firmware.elf", "-l", "saclay,jetson-orin,1"]
            self.assertRaises(SystemExit, open_linux_parser.main, args)
        self.assertIn(
            "error: No node with a co-microcontroller selected in experiment 123",
            stderr.getvalue(),
        )
        flash.assert_not_called()

    @patch("iotlabsshcli.open_linux.run_cmd")
    def test_no_linux_node(self, run_cmd: Any) -> None:
        """An error when the command has no node to run on."""
        exp_nodes = {"items": [{"network_address": "m3-1.saclay.iot-lab.info"}]}
        only_a8 = {"items": [{"network_address": "a8-1.saclay.iot-lab.info"}]}
        run_cmd.return_value = {"run-cmd": {}}
        for nodes, args in (
            (exp_nodes, []),
            (exp_nodes, ["-l", "saclay,m3,1"]),
            # not all the nodes when they are all excluded
            (only_a8, ["-e", "saclay,a8,1"]),
        ):
            with patch.object(self.api, "get_experiment_info", Mock(return_value=nodes)):
                with patch("sys.stderr", StringIO()) as stderr:
                    self.assertRaises(
                        SystemExit, open_linux_parser.main, ["run-cmd", "test", *args]
                    )
            self.assertIn(
                "error: No node with Linux selected in experiment 123", stderr.getvalue()
            )
        run_cmd.assert_not_called()

    def test_user_position(self) -> None:
        """-u and -p before the sub-command, after it, or not given."""
        parser = open_linux_parser.parse_options()
        user = ["-u", "jdoe", "-p", "secret"]
        for args in (user + ["reset"], ["reset"] + user, ["-u", "other"] + ["reset"] + user):
            opts = parser.parse_args(args)
            self.assertEqual((opts.username, opts.password), ("jdoe", "secret"), args)

        opts = parser.parse_args(["reset"])
        self.assertEqual((opts.username, opts.password), (None, None))

    @patch("iotlabsshcli._deprecated.deprecate_cmd")
    def test_open_a8_cli_entry_point(self, mock_deprecate: Any) -> None:
        """open_a8_cli entry point delegates to deprecate_cmd."""
        open_a8_cli()
        mock_deprecate.assert_called_once_with(_deprecated_main, "open-a8-cli", "iotlab-ssh")
