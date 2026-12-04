# SPDX-License-Identifier: BSD-2-Clause
""" Tests for the command line interfaces. """

# Copyright (C) 2025, 2026 embedded brains GmbH & Co. KG
#
# Redistribution and use in source and binary forms, with or without
# modification, are permitted provided that the following conditions
# are met:
# 1. Redistributions of source code must retain the above copyright
#    notice, this list of conditions and the following disclaimer.
# 2. Redistributions in binary form must reproduce the above copyright
#    notice, this list of conditions and the following disclaimer in the
#    documentation and/or other materials provided with the distribution.
#
# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
# AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
# IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
# ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE
# LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR
# CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
# SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
# INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
# CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
# ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
# POSSIBILITY OF SUCH DAMAGE.

# REUSE-IgnoreStart

import contextlib
import os
import shutil
from pathlib import Path

import pytest

import specware

from specware.cliexport import cliexport
from specware.cliexportheader import cliexportheader

from specware.clifind import clifind
from specware.cliview import cliview

from .util import get_and_clear_log

_FILES = Path(__file__).parent.absolute() / "files"
_FAKE_CLANG_FORMAT = _FILES / "clang-format"
_FAKE_CLANG_FORMAT_FAIL = _FILES / "clang-format-fail"
_FAKE_CLANG_FORMAT_UNAVAILABLE = _FILES / "clang-format-unavailable"


def _create_specview_yml(tmpdir,
                         domains: str = "{}",
                         spec_rtems: Path | None = None):
    base = Path(__file__).parent.absolute()
    spec_build = base / "spec-build"
    if spec_rtems is None:
        spec_rtems = base / "spec-rtems"
    config_file = Path(tmpdir) / "specitems.yml"
    with open(config_file, "w", encoding="utf-8") as out:
        out.write(f"""SPDX-License-Identifier: CC-BY-SA-4.0 OR BSD-2-Clause
copyrights:
- Copyright (C) 2026 embedded brains GmbH & Co. KG
enabled-by: true
inline-items:
- data:
    directory: https://doc
  uid: /pkg/doc
item-cache:
  cache-directory: cache
  paths:
  - {spec_build}
  - {spec_rtems}
  resolve-proxies: true
links: []
tasks:
- accepted-licenses: []
  domains: {domains}
  enabled: []
  item-level-interfaces: []
  license: BSD-2-Clause
  option-expressions:
  - expression: ( ${{.:/option-name}} == TRUE )
    pattern: CPU_.*
  - expression: defined(${{.:/option-name}})
    pattern: .*
  task-name: interface
  task-type: interface
- accepted-licenses: []
  enabled: []
  groups:
  - directives-target: directives.rst
    group: /if/group
    introduction-target: introduction.rst
  license: CC-BY-SA-4.0
  target-document-uid: /ref/rfc9293
  task-name: interface-documentation
  task-type: interface-documentation
  types:
    domains: []
    groups: []
    target: types.rst
- documentation-accepted-licenses: []
  documentation-license: CC-BY-SA-4.0
  doxygen-accepted-licenses: []
  doxygen-license: BSD-2-Clause
  doxygen-target: appl-config.h
  enabled-documentation: []
  enabled-source: []
  groups:
  - target: acfg.rst
    uid: /if/group-general
  target-document-uid: /ref/rfc9293
  task-name: appl-config
  task-type: appl-config
- accepted-licenses: []
  base-directory-map:
  - source: {spec_build}
    target: {tmpdir}
  - source: {spec_rtems}
    target: {tmpdir}
  license: BSD-2-Clause
  option-expressions:
  - expression: ( ${{.:/option-name}} == TRUE )
    pattern: CPU_.*
  - expression: defined(${{.:/option-name}})
    pattern: .*
  task-name: validation
  task-type: validation
- accepted-licenses: []
  documents:
  - header: Glossary
    md-source-paths: []
    rest-source-paths: []
    target: glossary.md
  license: CC-BY-SA-4.0
  project-groups:
  - /glossary-general
  project-header: Glossary
  project-target: project-glossary.md
  task-name: glossary
  task-type: glossary
- accepted-licenses:
  - CC-BY-SA-4.0
  groups:
  - /glossary-general
  license: BSD-2-Clause
  page-name: Glossary
  page-title: Glossary
  target: glossary.h
  task-name: doxygen-glossary
  task-type: doxygen-glossary
- accepted-licenses: []
  hierarchy-subsection-name: Specification Item Hierarchy
  hierarchy-text: 'The specification item types have the following hierarchy:

    '
  ignore: ^$
  item-types-subsection-name: Specification Item Types
  label-prefix: SpecType
  license: CC-BY-SA-4.0
  root-type-uid: /spec/root
  section-label-prefix: ReqEng
  section-name: Specification Items
  target: items.rst
  task-name: spec-documentation
  task-type: spec-documentation
  value-types-subsection-name: Specification Attribute Sets and Value Types
- arch: foo
  base-directory-map:
  - source: {spec_build}
    target: {tmpdir}
  - source: {spec_rtems}
    target: {tmpdir}
  bsp: bar
  build-uids:
  - /g
  enabled-set:
  - A
  task-name: build
  task-type: build
type: tool-config
""")
    return str(config_file)


def test_cliexport(tmpdir):
    config_file = _create_specview_yml(tmpdir)
    exit_code = cliexport(["command", "--config-file", config_file])
    assert exit_code == 0
    exit_code = cliexport(["command", "--config-file", config_file, "tc.c"])
    assert exit_code == 0
    exit_code = cliexport([
        "command", "--config-file", config_file, "--no-code",
        "--no-documentation", "--format=myst"
    ])
    assert exit_code == 0
    exit_code = cliexport([
        "command", "--config-file", config_file,
        "--no-application-configuration-code", "--no-interface-code",
        "--no-validation-code", "--format=rest"
    ])
    assert exit_code == 0


def test_cliexport_format_code(tmpdir, caplog):
    config_file = _create_specview_yml(tmpdir)
    exit_code = cliexport([
        "command", "--config-file", config_file, "--format-code",
        f"--clang-format-path={_FAKE_CLANG_FORMAT}",
        "--clang-format-style=llvm"
    ])
    assert exit_code == 0

    # The C language files are formatted and the assumed file name is the
    # target file path
    for name in ["tc.c", "ts.c", "th"]:
        target = Path(tmpdir) / name
        assert target.read_text(encoding="utf-8").splitlines()[0] == (
            f"/* fake clang-format: style=llvm filename={target} */")
    for name in ["appl-config.h", "glossary.h"]:
        target = Path(tmpdir) / name
        assert target.read_text(encoding="utf-8").splitlines()[0] == (
            f"/* fake clang-format: style=llvm filename={name} */")

    # The documentation files are not formatted
    for name in ["directives.rst", "acfg.rst", "glossary.md"]:
        target = Path(tmpdir) / name
        assert "fake clang-format" not in target.read_text(encoding="utf-8")

    exit_code = cliexport([
        "command", "--config-file", config_file, "--format-code",
        f"--clang-format-path={_FAKE_CLANG_FORMAT_FAIL}"
    ])
    assert exit_code == 1
    assert "the clang-format tool failed with exit status 1: " \
        "fake clang-format cannot format this" in get_and_clear_log(caplog)

    exit_code = cliexport([
        "command", "--config-file", config_file, "--format-code",
        f"--clang-format-path={_FAKE_CLANG_FORMAT_UNAVAILABLE}"
    ])
    assert exit_code == 1
    assert (f"cannot run the clang-format tool "
            f"'{_FAKE_CLANG_FORMAT_UNAVAILABLE}': it failed with exit "
            f"status 1: fake clang-format is unavailable"
            in get_and_clear_log(caplog))

    exit_code = cliexport([
        "command", "--config-file", config_file, "--format-code",
        "--clang-format-path=there-is-no-such-clang-format"
    ])
    assert exit_code == 1
    assert ("cannot run the clang-format tool "
            "'there-is-no-such-clang-format': [Errno 2] "
            "No such file or directory" in get_and_clear_log(caplog))


def _add_two_interface_tasks(config_file: str) -> None:
    with open(config_file, "r", encoding="utf-8") as src:
        text = src.read()
    task = text[text.index("- accepted-licenses: []\n  domains:"
                           ):text.index("  task-type: interface\n") +
                len("  task-type: interface\n")]
    task = task.replace("domains: {}", "domains: {/if/domain: out}")
    text = text.replace(
        "tasks:\n", "tasks:\n" + task +
        task.replace("task-name: interface", "task-name: interface-2"), 1)
    with open(config_file, "w", encoding="utf-8") as dst:
        dst.write(text)


def test_cliexport_rejects_a_domain_of_two_tasks(tmpdir, caplog):
    config_file = _create_specview_yml(tmpdir)
    _add_two_interface_tasks(config_file)
    exit_code = cliexport(["command", "--config-file", config_file])
    assert exit_code == 1
    assert ("the interface tasks interface, interface-2 map the domain "
            "/if/domain") in get_and_clear_log(caplog)
    assert not os.path.exists(os.path.join(tmpdir, "out"))
    config_file = _create_specview_yml(tmpdir, "{/if/domain: out}")
    exit_code = cliexport([
        "command", "--config-file", config_file, "--no-code",
        "--no-documentation"
    ])
    assert exit_code == 0


def test_cliexportheader(tmpdir, caplog):
    config_file = _create_specview_yml(tmpdir, "{/if/domain: out}")
    exit_code = cliexportheader([
        "command", "--config-file", config_file, "/if/header-empty", "header.h"
    ])
    assert exit_code == 0
    config_file = _create_specview_yml(tmpdir)
    exit_code = cliexportheader([
        "command", "--config-file", config_file, "/if/header-empty", "header.h"
    ])
    assert exit_code == 1
    assert ("no interface task maps the domain /if/domain of "
            "/if/header-empty") in get_and_clear_log(caplog)
    _add_two_interface_tasks(config_file)
    exit_code = cliexportheader([
        "command", "--config-file", config_file, "/if/header-empty", "header.h"
    ])
    assert exit_code == 1
    assert ("the interface tasks interface, interface-2 map the domain "
            "/if/domain of /if/header-empty") in get_and_clear_log(caplog)


def test_cliexportheader_format_code(tmpdir, caplog):
    config_file = _create_specview_yml(tmpdir, "{/if/domain: out}")
    header = Path(tmpdir) / "header.h"
    exit_code = cliexportheader([
        "command", "--config-file", config_file, "--format-code",
        f"--clang-format-path={_FAKE_CLANG_FORMAT}", "/if/header-empty",
        str(header)
    ])
    assert exit_code == 0
    assert header.read_text(encoding="utf-8").splitlines()[0] == (
        f"/* fake clang-format: style=file filename={header} */")

    exit_code = cliexportheader([
        "command", "--config-file", config_file, "--format-code",
        f"--clang-format-path={_FAKE_CLANG_FORMAT_FAIL}", "/if/header-empty",
        str(header)
    ])
    assert exit_code == 1
    assert "the clang-format tool failed" in get_and_clear_log(caplog)

    exit_code = cliexportheader([
        "command", "--config-file", config_file, "--format-code",
        "--clang-format-path=there-is-no-such-clang-format",
        "/if/header-empty",
        str(header)
    ])
    assert exit_code == 1
    assert "cannot run the clang-format tool" in get_and_clear_log(caplog)


def test_clifind(tmpdir):
    config_file = _create_specview_yml(tmpdir)
    clifind(["command", "--config-file", config_file, "th"])


REGISTERS = """# <offset|-> NAME <width> [xN @stride] [locator]
# <offset> [+N @stride] -> <uid>
# <bits> NAME props kind =reset [lo,hi] unit ~scale NAME=v,NAME=lo..hi,NAME=v|v
# a run gives the bits of its first index, NAME[<first>..<last>] and @<stride>
inner size 16
0x0 CNT 32
  31:0 VALUE r uint =undefined
main size 256 Vendor Manual DS123
0x0 CTRL0 32 table 66, p. 123
  0 EN rw bool =0 OFF=0,ON=1
  3:1 MODE r enum =external A=0,B=1..2,C=4|6
  11:4 GAIN rw int =0 [-100,100] decibel_steps ~value+1
  13:12 BAD1 rw ~?
  15:14 BAD2 rw ~?
  17:16 BAD3 rw ~?
  19:18 BAD4 rw ~?
  20 CLR w1c
  21 SPARE
0x4 CTRL1 32 table 66, p. 123
0x8 STAT 32 x4 @0x4
  0 BUSY r bool
  5:4 CH[1..6] @2 rw
  31:28 P[0..2] @-4 r
  1 SMP r bool
0x40 -> /reg/inner
0x80 +4 @0x10 -> /reg/inner
0xc0 +2 @? -> /reg/nosize
- UNPLACED 32
  31:0 RSV reserved
nosize
0x0 ONLY 32
  3:0 ANY rw
---
16 fields, 9 without kind
"""


def _create_registers_yml(tmpdir):
    base = Path(__file__).parent.absolute()
    config_file = Path(tmpdir) / "registers.yml"
    with open(config_file, "w", encoding="utf-8") as out:
        out.write(f"""SPDX-License-Identifier: CC-BY-SA-4.0 OR BSD-2-Clause
copyrights:
- Copyright (C) 2026 embedded brains GmbH & Co. KG
enabled-by: true
item-cache:
  cache-directory: cache
  paths:
  - {base / "spec-build"}
  - {base / "spec-rtems"}
  - {base / "spec-registers"}
  resolve-proxies: true
links: []
tasks: []
type: tool-config
""")
    return str(config_file)


def test_cliview_registers(tmpdir, capsys):
    config_file = _create_registers_yml(tmpdir)
    cliview([
        "command", "--config-file", config_file, "--filter=registers",
        "/reg/group", "/reg/group"
    ])
    assert capsys.readouterr().out == REGISTERS


def _create_view_inspection_yml(tmpdir, directories):
    base = Path(__file__).parent.absolute()
    config_file = Path(tmpdir) / "view-inspection.yml"
    with open(config_file, "w", encoding="utf-8") as out:
        out.write(f"""SPDX-License-Identifier: CC-BY-SA-4.0 OR BSD-2-Clause
copyrights:
- Copyright (C) 2026 embedded brains GmbH & Co. KG
enabled-by: true
item-cache:
  cache-directory: cache
  paths:
  - {base / "spec-view-inspection"}
  resolve-proxies: true
links: []
{directories}tasks: []
type: tool-config
""")
    return str(config_file)


VIEW_INSPECTION = """/req/root (type=requirement/non-functional/design, not-validated)
  /val/inspected (type=validation/by-inspection, role=validation, \
not-validated)
    {}
  /val/missing (type=validation/by-inspection, role=validation, \
not-validated)
    /val/missing has no inspected scope
"""


def test_cliview_inspection(tmpdir, capsys):
    base = Path(__file__).parent.absolute()
    config_file = _create_view_inspection_yml(
        tmpdir, f"""reference-directories:
  /ref/source: {base / "inspection-source"}
""")
    cliview(["command", "--config-file", config_file])
    assert capsys.readouterr().out == VIEW_INSPECTION.format(
        "NOT BASELINED /ref/source file a.c: no digest is recorded")
    config_file = _create_view_inspection_yml(tmpdir, "")
    cliview(["command", "--config-file", config_file, "--validated=no"])
    assert capsys.readouterr().out == VIEW_INSPECTION.format(
        "NOT CHECKED /ref/source file a.c: the directory of /ref/source is "
        "not present")


def _create_view_host_yml(tmpdir):
    base = Path(__file__).parent.absolute()
    config_file = Path(tmpdir) / "view-host.yml"
    with open(config_file, "w", encoding="utf-8") as out:
        out.write(f"""SPDX-License-Identifier: CC-BY-SA-4.0 OR BSD-2-Clause
copyrights:
- Copyright (C) 2026 embedded brains GmbH & Co. KG
enabled-by: true
item-cache:
  cache-directory: cache
  paths:
  - {base / "spec-view-host"}
  resolve-proxies: true
links: []
tasks: []
type: tool-config
""")
    return str(config_file)


VIEW_HOST = """/req/root (type=requirement/non-functional/design, not-validated)
  /if/domain (type=interface/domain, role=requirement-refinement)
    /if/header (type=interface/header-file, role=interface-placement, \
not-validated)
      /if/a-define (type=interface/define, role=interface-placement, \
not-validated)
      /if/derived (type=interface/register-block, role=register-block-host, \
identifier=Derived, register-block-group=Derived, style=default, not-validated)
      /if/host-define (type=interface/define, role=interface-host, \
not-validated)
      /if/member (type=interface/register-block, role=register-block-host, \
style=zephyr, not-validated)
  /if/group (type=interface/group, role=requirement-refinement, not-validated)
    /if/a-define (type=interface/define, role=interface-ingroup, not-validated)
    /if/derived (type=interface/register-block, role=interface-group-member, \
not-validated)
    /if/header (type=interface/header-file, role=interface-ingroup, \
not-validated)
      /if/a-define (type=interface/define, role=interface-placement, \
not-validated)
      /if/derived (type=interface/register-block, role=register-block-host, \
identifier=Derived, register-block-group=Derived, style=default, not-validated)
      /if/host-define (type=interface/define, role=interface-host, \
not-validated)
      /if/member (type=interface/register-block, role=register-block-host, \
style=zephyr, not-validated)
    /if/host-define (type=interface/define, role=interface-ingroup, \
not-validated)
    /if/member (type=interface/register-block, role=interface-group-member, \
not-validated)
"""

REGISTERS_HOST = """derived
0x0 A 32
  0 EN rw
0x4 B 32
  7:0 G rw
0x8 C 32
  31 S rw
member
0x0 M 32
  15:0 V rw
---
4 fields, 4 without kind
"""

REGISTERS_DERIVED = """derived
0x0 A 32
  0 EN rw
0x4 B 32
  7:0 G rw
0x8 C 32
  31 S rw
---
3 fields, 3 without kind
"""


def test_cliview_register_block_host(tmpdir, capsys):
    config_file = _create_view_host_yml(tmpdir)
    cliview(["command", "--config-file", config_file])
    assert capsys.readouterr().out == VIEW_HOST
    legend = "".join(f"{line}\n" for line in REGISTERS.splitlines()[:4])
    for uid in ("/if/header", "/if/group"):
        cliview([
            "command", "--config-file", config_file, "--filter=registers", uid
        ])
        assert capsys.readouterr().out == legend + REGISTERS_HOST
    cliview([
        "command", "--config-file", config_file, "--filter=registers",
        "/if/derived"
    ])
    assert capsys.readouterr().out == legend + REGISTERS_DERIVED


ACTION_STATS = """conds combos   runs    dup   skip item
    5     10     10      0      0 /req/clock-gettime
   11    192     92     84     16 /req/clock-nanosleep
"""


def test_cliview_action_stats(tmpdir, capsys):
    config_file = _create_specview_yml(tmpdir)
    cliview(["command", "--config-file", config_file, "--filter=action-stats"])
    assert capsys.readouterr().out == ACTION_STATS
    cliview([
        "command", "--config-file", config_file,
        "--filter=action-table-show-skip", "/req/clock-nanosleep"
    ])
    # The table names every combination which a lower map index runs.
    assert capsys.readouterr().out.count("Duplicate") == 84


def test_cliview(tmpdir):
    config_file = _create_specview_yml(tmpdir)
    cliview(["command", "--config-file", config_file])
    cliview(["command", "--config-file", config_file, "--validated=no"])
    cliview(["command", "--config-file", config_file, "--validated=yes"])
    cliview([
        "command", "--config-file", config_file, "--filter=action-table",
        "/req/clock-gettime"
    ])
    cliview([
        "command", "--config-file", config_file, "--filter=action-list",
        "/req/clock-gettime"
    ])
    cliview([
        "command", "--config-file", config_file, "--filter=action-table",
        "/req/clock-nanosleep"
    ])
    cliview([
        "command", "--config-file", config_file, "--filter=action-table",
        "--format=commonmark", "/req/clock-nanosleep"
    ])
    cliview([
        "command", "--config-file", config_file,
        "--filter=action-compact-table", "/req/clock-nanosleep"
    ])
    cliview([
        "command", "--config-file", config_file,
        "--filter=action-compact-table", "--format=commonmark",
        "/req/clock-nanosleep"
    ])
    cliview([
        "command", "--config-file", config_file,
        "--filter=action-compact-table", "--format=myst",
        "/req/clock-nanosleep"
    ])
    cliview([
        "command", "--config-file", config_file, "--filter=action-list",
        "/req/clock-nanosleep"
    ])
    cliview(["command", "--config-file", config_file, "--filter=action-stats"])
    cliview([
        "command", "--config-file", config_file,
        "--filter=action-table-show-skip", "/req/clock-nanosleep"
    ])
    cliview([
        "command", "--config-file", config_file,
        "--filter=action-table-show-skip", "--format=myst",
        "/req/clock-nanosleep"
    ])
    cliview(["command", "--config-file", config_file, "--filter=orphan"])
    cliview(
        ["command", "--config-file", config_file, "--filter=no-validation"])
    cliview(["command", "--config-file", config_file, "--filter=api"])
    cliview(["command", "--config-file", config_file, "--filter=design"])
    cliview(["command", "--config-file", config_file, "--filter=types"])
    cliview(["command", "--config-file", config_file, "--filter=build"])


def test_cliview_no_validation(tmpdir, capsys):
    config_file = _create_specview_yml(tmpdir)
    cliview(
        ["command", "--config-file", config_file, "--filter=no-validation"])
    assert capsys.readouterr().out == """/req/root
  /constraint/terminate
  /glossary-empty
  /if/domain
  /req/api
    /if/group
      /if/errno
      /if/errno-header
  /req/group
    /req/group-2
      /req/group-3
        /req/mem-catch-snd
      /req/signal-count
        /req/signal-number
    /req/mem-catch-snd
    /req/unpushed-data
"""


def test_cliview_no_enforcement(tmpdir, capsys):
    config_file = _create_specview_yml(tmpdir)
    cliview(
        ["command", "--config-file", config_file, "--filter=no-enforcement"])
    assert capsys.readouterr().out == """/constraint/bad
/constraint/constant-not-pre-qualified
"""


def _spec_rtems(*names):
    base = Path(__file__).parent.absolute() / "spec-rtems"
    return [str(base.joinpath(*name.split("/"))) for name in names]


def test_cliexport_items(tmpdir):
    config_file = _create_specview_yml(tmpdir)

    # A test case is associated with its test source file only.
    exit_code = cliexport(["command", "--config-file", config_file] +
                          _spec_rtems("val/tc.yml"))
    assert exit_code == 0
    assert os.path.exists(os.path.join(tmpdir, "tc.c"))
    assert not os.path.exists(os.path.join(tmpdir, "ts.c"))
    assert not os.path.exists(os.path.join(tmpdir, "appl-config.h"))

    # Documentation is not exported if a target is present.
    assert not os.path.exists(os.path.join(tmpdir, "items.rst"))

    # A target file and a specification item file combine.
    exit_code = cliexport(["command", "--config-file", config_file, "ts.c"] +
                          _spec_rtems("val/tc.yml"))
    assert exit_code == 0
    assert os.path.exists(os.path.join(tmpdir, "ts.c"))

    # An interface item selects its header file.  The interface domain is
    # not configured in this test, so no header file is written.
    exit_code = cliexport(["command", "--config-file", config_file] +
                          _spec_rtems("if/errno.yml"))
    assert exit_code == 0

    # An application configuration option regenerates the Doxygen header file.
    exit_code = cliexport(["command", "--config-file", config_file] +
                          _spec_rtems("if/disable-newlib-reentrancy.yml"))
    assert exit_code == 0
    assert os.path.exists(os.path.join(tmpdir, "appl-config.h"))
    assert not os.path.exists(os.path.join(tmpdir, "acfg.rst"))
    assert not os.path.exists(os.path.join(tmpdir, "glossary.h"))

    # A glossary term regenerates the Doxygen glossary page.
    exit_code = cliexport(["command", "--config-file", config_file] +
                          _spec_rtems("glossary/api.yml"))
    assert exit_code == 0
    assert os.path.exists(os.path.join(tmpdir, "glossary.h"))


def test_cliexport_items_without_association(tmpdir):
    config_file = _create_specview_yml(tmpdir)

    # A glossary term is associated with no source file at all.
    exit_code = cliexport(["command", "--config-file", config_file] +
                          _spec_rtems("glossary-empty.yml"))
    assert exit_code == 0
    assert not os.path.exists(os.path.join(tmpdir, "tc.c"))
    assert not os.path.exists(os.path.join(tmpdir, "appl-config.h"))

    # The code generation is disabled.
    exit_code = cliexport(
        ["command", "--config-file", config_file, "--no-code"] +
        _spec_rtems("val/tc.yml"))
    assert exit_code == 0
    assert not os.path.exists(os.path.join(tmpdir, "tc.c"))

    # The interface and application configuration code generation is disabled.
    exit_code = cliexport([
        "command", "--config-file", config_file, "--no-interface-code",
        "--no-application-configuration-code"
    ] + _spec_rtems("if/disable-newlib-reentrancy.yml"))
    assert exit_code == 0
    assert not os.path.exists(os.path.join(tmpdir, "appl-config.h"))


def test_cliexport_unknown_item(tmpdir, caplog):
    config_file = _create_specview_yml(tmpdir)
    unknown = os.path.join(tmpdir, "unknown.yml")

    exit_code = cliexport(["command", "--config-file", config_file, unknown])
    assert exit_code == 1
    assert get_and_clear_log(caplog) == (
        "ERROR no specification item is associated with the file "
        f"'{os.path.realpath(unknown)}'")
    assert not os.path.exists(os.path.join(tmpdir, "tc.c"))


def test_cliexport_proxy_item(tmpdir):
    spec = Path(tmpdir) / "spec"
    shutil.copytree(Path(__file__).parent / "spec-rtems", spec)
    for name in ("proxy", "proxy-empty"):
        (spec / "val" / f"{name}.yml").write_text(
            """SPDX-License-Identifier: CC-BY-SA-4.0 OR BSD-2-Clause
copyrights:
- Copyright (C) 2026 embedded brains GmbH & Co. KG
enabled-by: false
links: []
type: proxy
""",
            encoding="utf-8")
    tc = spec / "val" / "tc.yml"
    tc.write_text(tc.read_text(encoding="utf-8").replace(
        "\nlinks: []\n", "\nlinks:\n- role: proxy-member\n  uid: proxy\n", 1),
                  encoding="utf-8")
    config_file = _create_specview_yml(tmpdir, spec_rtems=spec)

    # A proxy item without a member is associated with no source file.
    exit_code = cliexport([
        "command", "--config-file", config_file,
        str(spec / "val" / "proxy-empty.yml")
    ])
    assert exit_code == 0
    assert not os.path.exists(os.path.join(tmpdir, "tc.c"))

    # A proxy item selects the files of its members.
    exit_code = cliexport([
        "command", "--config-file", config_file,
        str(spec / "val" / "proxy.yml")
    ])
    assert exit_code == 0
    assert os.path.exists(os.path.join(tmpdir, "tc.c"))
    assert not os.path.exists(os.path.join(tmpdir, "ts.c"))


def test_cliexport_item_via_symlink(tmpdir):
    config_file = _create_specview_yml(tmpdir)
    link = Path(tmpdir) / "tc-link.yml"
    link.symlink_to(_spec_rtems("val/tc.yml")[0])

    exit_code = cliexport(["command", "--config-file", config_file, str(link)])
    assert exit_code == 0
    assert os.path.exists(os.path.join(tmpdir, "tc.c"))


def test_cliexport_item_via_two_paths(tmpdir):
    config_file = _create_specview_yml(tmpdir)
    real = _spec_rtems("val/tc.yml")[0]
    link = Path(tmpdir) / "tc-link.yml"
    link.symlink_to(real)

    # The same item reached through its real path and through a symbolic link
    # resolves to one UID.
    exit_code = cliexport(
        ["command", "--config-file", config_file, real,
         str(link)])
    assert exit_code == 0
    assert os.path.exists(os.path.join(tmpdir, "tc.c"))


def test_cliexport_gives_each_documentation_file_its_own_copyrights(tmpdir):
    config_file = _create_specview_yml(tmpdir)
    exit_code = cliexport(
        ["command", "--config-file", config_file, "--no-code"])
    assert exit_code == 0
    introduction = (Path(tmpdir) /
                    "introduction.rst").read_text(encoding="utf-8")
    types = (Path(tmpdir) / "types.rst").read_text(encoding="utf-8")
    assert "Copyright (C) 2021 embedded brains GmbH & Co. KG" in introduction
    assert "Copyright" not in types


_EXTRA_TASK_TYPE = {
    "SPDX-License-Identifier":
    "CC-BY-SA-4.0 OR BSD-2-Clause",
    "copyrights": ["Copyright (C) 2026 embedded brains GmbH & Co. KG"],
    "enabled-by":
    True,
    "links": [{
        "role": "spec-member",
        "uid": "root"
    }, {
        "role": "spec-refinement",
        "spec-key": "task-type",
        "spec-value": "extra",
        "uid": "tool-task"
    }],
    "spec-description":
    None,
    "spec-example":
    None,
    "spec-info": {
        "dict": {
            "attributes": {
                "count": {
                    "description": "It shall be a count.\n",
                    "spec-type": "int"
                }
            },
            "description": "This set of attributes specifies an extra task.\n",
            "mandatory-attributes": "all"
        }
    },
    "spec-name":
    "Tool Extra Task",
    "spec-type":
    "tool-task-extra",
    "type":
    "spec"
}


class _EntryPoint:

    def __init__(self, load_types) -> None:
        self._load_types = load_types

    def load(self):
        return self._load_types


def _create_config_with_extra_task(tmpdir) -> str:
    config_file = _create_specview_yml(tmpdir)
    with open(config_file, "r", encoding="utf-8") as src:
        text = src.read()
    text = text.replace(
        "tasks:\n", "tasks:\n- count: 1\n  task-name: extra\n"
        "  task-type: extra\n", 1)
    with open(config_file, "w", encoding="utf-8") as dst:
        dst.write(text)
    return config_file


def test_cliexport_verifies_the_tasks_of_installed_packages(
        tmpdir, caplog, monkeypatch):
    config_file = _create_config_with_extra_task(tmpdir)
    argv = [
        "command", "--config-file", config_file, "--no-code",
        "--no-documentation"
    ]
    exit_code = cliexport(argv)
    assert exit_code == 1
    log = get_and_clear_log(caplog)
    assert ("unknown subtype for key 'task-type' for type 'tool-task': "
            "extra") in log
    assert f"the configuration file {config_file} is invalid" in log

    def _entry_points(group):
        assert group == "specitems_type_provider.plugins"
        return [
            _EntryPoint(specware.load_specware_types),
            _EntryPoint(lambda: {"/spec/tool-task-extra": _EXTRA_TASK_TYPE})
        ]

    monkeypatch.setattr("importlib.metadata.entry_points", _entry_points)
    exit_code = cliexport(argv)
    assert exit_code == 0


def test_clifind_reports_a_missing_config_file(tmpdir):
    config_file = os.path.join(tmpdir, "missing.yml")
    with pytest.raises(SystemExit) as err:
        clifind(["command", "--config-file", config_file, "th"])
    assert "missing.yml" in str(err.value)


# REUSE-IgnoreEnd
