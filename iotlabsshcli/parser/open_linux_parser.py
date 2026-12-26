# -*- coding:utf-8 -*-
"""iotlabsshcli parser for Open Linux nodes cli."""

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

import argparse
import sys
from typing import Any

from iotlabcli import auth, helpers, rest
from iotlabcli.helpers import deprecate_warn_cmd
from iotlabcli.parser import common, views
from iotlabcli.parser.common import _get_experiment_nodes_list

import iotlabsshcli.open_linux

# The Linux nodes, known by their names. The one of an A8 or Raspberry Pi 3 node
# is the name of its gateway: its Linux is on node-<name>, with a
# co-microcontroller. The other nodes have neither, their Linux has their name
# (node-custom-<id> without another one)
NODES_WITH_GATEWAY = ("a8-", "rpi3-")
NODES_WITHOUT_GATEWAY = ("jetson-", "rpi4-", "rpi5-", "node-")
CO_MICROCONTROLLER_COMMANDS = ("flash", "reset", "flash-m3", "reset-m3")


def _shared_options(default: str | None = None) -> argparse.ArgumentParser:
    """Options accepted before and after the name of the sub-command."""
    parser = argparse.ArgumentParser(add_help=False, argument_default=default)
    common.add_auth_arguments(parser, False)
    parser.add_argument("-v", "--version", action="version", version=iotlabsshcli.__version__)
    return parser


def parse_options() -> argparse.ArgumentParser:
    """Parse command line option."""
    # We create top level parser
    parser = argparse.ArgumentParser(
        parents=[_shared_options()],
    )
    # An option not given after the name of the sub-command has no value there:
    # a default one would replace the value given before
    parent_parser = _shared_options(argparse.SUPPRESS)

    common.add_expid_arg(parser)
    common.add_output_formatter(parser)

    subparsers = parser.add_subparsers(dest="command")
    subparsers.required = True  # needed for python 3.

    # pylint: disable=super-with-arguments
    class DeprecateHelpFormatter(argparse.HelpFormatter):
        """Add drepecated help formatter"""

        def add_usage(self, usage, actions, groups, prefix=None) -> None:  # type: ignore[override]
            # self._prog = iotlab-ssh flash-m3 | reset-m3
            old_cmd = self._prog.split()[-1]
            new_cmd = old_cmd.split("-")[0]
            deprecate_warn_cmd(old_cmd, new_cmd, 20)
            return super(DeprecateHelpFormatter, self).add_usage(usage, actions, groups, prefix)

    update_parser = subparsers.add_parser(
        "flash", parents=[parent_parser], help="Flash node's co-microcontroller"
    )
    update_parser.add_argument("firmware", help="firmware path.")
    # nodes list or exclude list
    common.add_nodes_selection_list(update_parser)

    # reset parser
    reset_parser = subparsers.add_parser(
        "reset", parents=[parent_parser], help="Reset node's co-microcontroller"
    )
    # nodes list or exclude list
    common.add_nodes_selection_list(reset_parser)

    # wait-for-boot parser
    boot_parser = subparsers.add_parser(
        "wait-for-boot", parents=[parent_parser], help="Waits until Linux nodes have boot"
    )
    boot_parser.add_argument(
        "--max-wait",
        type=int,
        default=120,
        help="Maximum waiting delay for nodes boot (in seconds)",
    )
    # nodes list or exclude list
    common.add_nodes_selection_list(boot_parser)

    # run-script parser
    run_script_parser = subparsers.add_parser(
        "run-script", parents=[parent_parser], help="Run a script in background on Linux nodes"
    )
    run_script_parser.add_argument("script", help="script path.")
    run_script_parser.add_argument(
        "--frontend", action="store_true", help="Execution on SSH frontend"
    )
    # nodes list or exclude list
    common.add_nodes_selection_list(run_script_parser)

    # run-cmd parser
    run_cmd_parser = subparsers.add_parser(
        "run-cmd", parents=[parent_parser], help="Run a command on Linux nodes"
    )
    run_cmd_parser.add_argument("cmd", help="Command")
    run_cmd_parser.add_argument(
        "--frontend", action="store_true", help="Execution on SSH frontend"
    )
    # nodes list or exclude list
    common.add_nodes_selection_list(run_cmd_parser)

    # copy-file parser
    copy_file_parser = subparsers.add_parser(
        "copy-file",
        parents=[parent_parser],
        help="Copy file on SSH frontend directory (~/shared/.iotlabsshcli)",
    )
    copy_file_parser.add_argument("file_path", help="File path")
    # nodes list or exclude list
    common.add_nodes_selection_list(copy_file_parser)

    parser.add_argument("--verbose", action="store_true", help="Set verbose output")

    # update-m3 parser
    help_msg = "DEPRECATED: use flash subcommand instead"
    update_m3_parser = subparsers.add_parser(
        "flash-m3", help=help_msg, parents=[parent_parser], formatter_class=DeprecateHelpFormatter
    )
    update_m3_parser.add_argument("firmware", help="firmware path.")
    # nodes list or exclude list
    common.add_nodes_selection_list(update_m3_parser)

    # reset-m3 parser
    help_msg = "DEPRECATED: use reset subcommand instead"
    reset_m3_parser = subparsers.add_parser(
        "reset-m3", help=help_msg, parents=[parent_parser], formatter_class=DeprecateHelpFormatter
    )
    # nodes list or exclude list
    common.add_nodes_selection_list(reset_m3_parser)

    common.add_json_to_commands(subparsers.choices.values())

    return parser


def _nodes_results(answer: dict[str, dict[str, list[str]]]) -> common.RenderableType:
    """What a person sees: the nodes per result, as they are given to -l."""
    ((command, results),) = answer.items()
    with_gateway = tuple(f"node-{name}" for name in NODES_WITH_GATEWAY)
    nodes = {
        code: [
            host.removeprefix("node-") if host.startswith(with_gateway) else host for host in hosts
        ]
        for code, hosts in results.items()
    }
    return views.nodes_results(nodes, "success" if command == "wait-for-boot" else "done")


def _hosts(api: rest.Api, exp_id: int, opts: argparse.Namespace) -> list[str]:
    """Hosts of the nodes a command is for, by default all the ones of the experiment."""
    names, needed = NODES_WITH_GATEWAY + NODES_WITHOUT_GATEWAY, "Linux"
    if opts.command in CO_MICROCONTROLLER_COMMANDS:
        names, needed = NODES_WITH_GATEWAY, "a co-microcontroller"

    selected = common.list_nodes(api, exp_id, opts.nodes_list, opts.exclude_nodes_list)
    if opts.nodes_list is None and opts.exclude_nodes_list is None:
        selected = _get_experiment_nodes_list(api, exp_id)

    nodes = [node for node in selected if node.startswith(names)]
    if not nodes:
        raise ValueError(f"No node with {needed} selected in experiment {exp_id}")
    if opts.nodes_list is not None and len(nodes) < len(selected):
        ignored = len(selected) - len(nodes)
        print(f"Nodes without {needed} ignored: {ignored}", file=sys.stderr)
    return [f"node-{node}" if node.startswith(NODES_WITH_GATEWAY) else node for node in nodes]


def open_linux_parse_and_run(opts: argparse.Namespace) -> dict[str, Any]:
    """Parse namespace 'opts' object."""
    user, passwd = auth.get_user_credentials(opts.username, opts.password)
    api = rest.Api(user, passwd)
    exp_id = helpers.get_current_experiment(api, opts.experiment_id)

    config_ssh = {"user": user, "exp_id": exp_id}

    nodes = _hosts(api, exp_id, opts)

    opts.view = _nodes_results
    command = opts.command
    res = None
    if command == "reset":
        res = iotlabsshcli.open_linux.reset(config_ssh, nodes, verbose=opts.verbose)
    elif command == "flash":
        res = iotlabsshcli.open_linux.flash(config_ssh, nodes, opts.firmware, verbose=opts.verbose)
    elif command == "wait-for-boot":
        res = iotlabsshcli.open_linux.wait_for_boot(
            config_ssh, nodes, max_wait=opts.max_wait, verbose=opts.verbose
        )
    elif command == "run-script":
        res = iotlabsshcli.open_linux.run_script(
            config_ssh, nodes, opts.script, opts.frontend, verbose=opts.verbose
        )
    elif command == "run-cmd":
        res = iotlabsshcli.open_linux.run_cmd(
            config_ssh, nodes, opts.cmd, opts.frontend, verbose=opts.verbose
        )
    elif command == "copy-file":
        res = iotlabsshcli.open_linux.copy_file(
            config_ssh, nodes, opts.file_path, verbose=opts.verbose
        )
    if command == "reset-m3":
        deprecate_warn_cmd("reset-m3", "reset", 7)
        res = iotlabsshcli.open_linux.reset(config_ssh, nodes, verbose=opts.verbose)
    elif command == "flash-m3":
        deprecate_warn_cmd("flash-m3", "flash", 7)
        res = iotlabsshcli.open_linux.flash(config_ssh, nodes, opts.firmware, verbose=opts.verbose)

    if res is None:
        raise ValueError(f"Unknown command {command}")

    return res


def main(args: list[str] | None = None) -> None:
    """Open Linux SSH cli parser."""
    args = args or sys.argv[1:]  # required for easy testing.
    parser = parse_options()
    common.main_cli(open_linux_parse_and_run, parser, args)
