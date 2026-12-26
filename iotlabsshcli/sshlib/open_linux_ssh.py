# -*- coding:utf-8 -*-
"""iotlabsshcli package implementing a ssh lib using asyncssh."""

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

import asyncio
import os
import sys
import time
from typing import Any, TextIO

import asyncssh


def _cleanup_result(result: dict[str, list[str]]) -> dict[str, list[str]]:
    """Remove empty list from result.

    >>> _cleanup_result({ '0': [], '1': []})
    {}
    >>> _cleanup_result({ '0': [1, 2, 3], '1': []})
    {'0': [1, 2, 3]}
    >>> _cleanup_result({ '0': [], '1': [1, 2, 3]})
    {'1': [1, 2, 3]}
    >>> sorted(_cleanup_result({ '0': [1, 2, 3], '1': [4, 5, 6]}).items())
    [('0', [1, 2, 3]), ('1', [4, 5, 6])]
    """
    key_to_del = []
    for key, value in result.items():
        if value == []:
            key_to_del.append(key)
    for key in key_to_del:
        del result[key]

    return result


def _extend_result(
    result: dict[str, list[str]], new_result: dict[str, list[str]]
) -> dict[str, list[str]]:
    """Extend result dictionnary values with new result
    dictionnary values

    >>> result = {'0': [], '1': []}
    >>> result == _extend_result(
    ...    { '0': [], '1': []}, { '0': [], '1': []})
    True

    >>> result = {'0': ['node-a8-1.saclay.iot-lab.info'],
    ...           '1': []}
    >>> result == _extend_result({ '0': [], '1': []},
    ...    { '0': ['node-a8-1.saclay.iot-lab.info'], '1': []})
    True

    >>> result = {'0': ['node-a8-1.saclay.iot-lab.info',
    ...                 'node-a8-2.saclay.iot-lab.info'],
    ...           '1': ['node-a8-3.saclay.iot-lab.info']}
    >>> result == _extend_result(
    ...    { '0': ['node-a8-1.saclay.iot-lab.info'], '1': []},
    ...    { '0': ['node-a8-2.saclay.iot-lab.info'],
    ...      '1': ['node-a8-3.saclay.iot-lab.info']})
    True

    >>> result = {'0': ['node-a8-1.saclay.iot-lab.info',
    ...                 'node-a8-2.saclay.iot-lab.info'],
    ...           '1': ['node-a8-3.saclay.iot-lab.info']}
    >>> result ==_extend_result(
    ...    { '0': ['node-a8-1.saclay.iot-lab.info',
    ...            'node-a8-2.saclay.iot-lab.info'],
    ...      '1': ['node-a8-3.saclay.iot-lab.info']},
    ...    { '0': [], '1': ['node-a8-3.saclay.iot-lab.info']})
    True

    >>> result =  {'0': ['node-a8-1.saclay.iot-lab.info',
    ...                  'node-a8-2.saclay.iot-lab.info',
    ...                  'node-a8-3.saclay.iot-lab.info'],
    ...            '1': []}
    >>> result == _extend_result(
    ...    { '0': ['node-a8-1.saclay.iot-lab.info',
    ...            'node-a8-2.saclay.iot-lab.info'],
    ...      '1': ['node-a8-3.saclay.iot-lab.info']},
    ...    { '0': ['node-a8-3.saclay.iot-lab.info'], '1': []})
    True
    """
    result["0"] = sorted(list(set(result["0"] + new_result["0"])))
    result["1"] = sorted(list(set(result["1"]) - set(new_result["0"])))
    result["1"] = sorted(list(set(result["1"]) | set(new_result["1"])))
    return result


def _check_all_nodes_processed(result: dict[str, list[str]]) -> bool:
    """Verify all nodes are successful or failed.

    >>> _check_all_nodes_processed({ 'saclay': [], 'grenoble': []})
    True
    >>> _check_all_nodes_processed(
    ...    { 'saclay': ['node-a8-1.saclay.iot-lab.info'],
    ...      'grenoble': []})
    False
    >>> _check_all_nodes_processed(
    ...    { 'saclay': ['node-a8-1.saclay.iot-lab.info'],
    ...      'grenoble': ['node-a8-10.grenoble.iot-lab.info']})
    False
    """
    return not any(result.values())


# library uses SSH agent for authentication if no key is provided.
# As we don't have SSH agent launched on the SSH frontend server by
# default, we pass the key directly
SSH_KEY = "~/.ssh/id_rsa" if os.getenv("IOT_LAB_FRONTEND_FQDN") else None

# errors of a host that cannot be reached, or that refuses the connection
# (asyncio.TimeoutError is an OSError since Python 3.11 only)
CONNECTION_ERRORS = (asyncssh.Error, OSError, asyncio.TimeoutError)


class OpenLinuxSsh:
    """Implement SSH API using asyncssh."""

    def __init__(
        self, config_ssh: dict[str, Any], groups: dict[str, list[str]], verbose: bool = False
    ) -> None:
        self.config_ssh = config_ssh
        self.groups = groups
        self.verbose = verbose

    def _show(self, host: str, text: str, file: TextIO | None = None) -> None:
        """With verbose, print each line after the name of its host."""
        if self.verbose:
            for line in text.splitlines():
                print(f"[{host}]\t{line}", file=file)

    def _show_error(self, host: str, error: BaseException) -> None:
        """With verbose, tell why a host is a failed one."""
        self._show(host, str(error) or type(error).__name__, sys.stderr)

    def run(self, command: str, with_proxy: bool = True) -> dict[str, list[str]]:
        """Run ssh command on nodes, optionally through a proxy."""
        result = {"0": [], "1": []}
        for site, hosts in self.groups.items():
            proxy_host = site if with_proxy else None
            run_hosts = hosts if with_proxy else [site]
            result_cmd = asyncio.run(self._run_command(command, run_hosts, proxy_host=proxy_host))
            result = _extend_result(result, result_cmd)
        return _cleanup_result(result)

    def scp(self, src: str, dst: str) -> dict[str, list[str]]:
        """Copy file to SSH frontend via SFTP."""
        # an error of the local file is raised, it is not the one of a host
        with open(src, "rb"):
            pass
        result = {"0": [], "1": []}
        for site in self.groups:
            try:
                asyncio.run(self._copy_file(site, src, dst))
                result["0"].append(site)
            except CONNECTION_ERRORS as error:
                self._show_error(site, error)
                result["1"].append(site)
        return _cleanup_result(result)

    def wait(self, max_wait: int) -> dict[str, list[str]]:
        """Wait for requested Linux nodes until they boot."""
        result = {"0": [], "1": []}
        start_time = time.time()
        groups = self.groups.copy()
        while start_time + max_wait > time.time() and not _check_all_nodes_processed(groups):
            for site, hosts in groups.copy().items():
                # the errors are the ones of nodes that have not booted yet
                result_cmd = asyncio.run(
                    self._run_command("uptime", hosts, proxy_host=site, show_errors=False)
                )
                groups[site] = result_cmd["1"]
                groups = _cleanup_result(groups)
                result = _extend_result(result, result_cmd)
        return _cleanup_result(result)

    def _connect_kwargs(self, timeout: int = 10) -> dict[str, Any]:
        kwargs = {"known_hosts": None, "connect_timeout": timeout}
        if SSH_KEY:
            kwargs["client_keys"] = [os.path.expanduser(SSH_KEY)]
        return kwargs

    async def _run_command(
        self,
        command: str,
        hosts: list[str],
        proxy_host: str | None = None,
        timeout: int = 10,
        show_errors: bool = True,
    ) -> dict[str, list[str]]:
        user = self.config_ssh["user"]
        ck = self._connect_kwargs(timeout)
        if proxy_host is None:
            outcomes = await self._run_on_hosts(command, hosts, username=user, **ck)
        else:
            # one connection to the SSH frontend for all the nodes: it refuses
            # some of them when they are many at once (MaxStartups of OpenSSH)
            try:
                async with asyncssh.connect(proxy_host, username=user, **ck) as tunnel:
                    outcomes = await self._run_on_hosts(
                        command, hosts, username="root", tunnel=tunnel, **ck
                    )
            except CONNECTION_ERRORS as error:
                if show_errors:
                    self._show_error(proxy_host, error)
                return {"0": [], "1": list(hosts)}

        result = {"0": [], "1": []}
        for host, outcome in zip(hosts, outcomes):
            if isinstance(outcome, CONNECTION_ERRORS):
                if show_errors:
                    self._show_error(host, outcome)
                result["1"].append(host)
            elif isinstance(outcome, BaseException):
                raise outcome
            else:
                self._show(host, outcome.stdout)
                self._show(host, outcome.stderr, sys.stderr)
                result["0" if outcome.exit_status == 0 else "1"].append(host)
        return result

    @staticmethod
    async def _run_on_hosts(
        command: str, hosts: list[str], **kwargs: Any
    ) -> list[asyncssh.SSHCompletedProcess | BaseException]:
        """Result of a command on each host, or the error of its connection."""

        async def run_on_host(host: str) -> asyncssh.SSHCompletedProcess:
            async with asyncssh.connect(host, **kwargs) as conn:
                return await conn.run(command)

        return await asyncio.gather(*map(run_on_host, hosts), return_exceptions=True)

    async def _copy_file(self, site: str, src: str, dst: str) -> None:
        ck = self._connect_kwargs()
        async with asyncssh.connect(site, username=self.config_ssh["user"], **ck) as conn:
            async with conn.start_sftp_client() as sftp:
                # put() does not create the directory of the remote file
                directory = os.path.dirname(dst)
                if directory:
                    await sftp.makedirs(directory, exist_ok=True)
                await sftp.put(src, dst)
