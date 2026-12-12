# SPDX-License-Identifier: BSD-2-Clause
""" Tests for the build module. """

# Copyright (C) 2020, 2026 embedded brains GmbH & Co. KG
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

import shutil
from pathlib import Path

import pytest

from specitems import (ItemCache, SpecYAMLFormatter, item_is_enabled,
                       verify_specification_format)
from specware import gather_build_files
from specware.build import _Variables

from .util import create_item_cache


def test_build(tmpdir):
    item_cache = create_item_cache(tmpdir, "spec-build")

    build_config = {}
    build_config["arch"] = "foo"
    build_config["bsp"] = "bar"
    build_config["enabled-set"] = ["A"]

    base = Path(__file__).parent.absolute()
    build_config["base-directory-map"] = [{
        "source": str(base / "spec-build"),
        "target": str(base / "files")
    }]
    build_config["build-uids"] = ["/g"]
    files = gather_build_files(build_config, item_cache)
    assert files == [
        "stu", "jkl", "a/b/c/d.h", "mno", "objoptdepx.c", "o2i", "o2s", "abc",
        "def", "ts.c", "tc.c", "tc-b.c", "tc-clock-gettime.c",
        "tc-clock-nanosleep.c", "tc-barrier-performance.c", "a", "b", "ghi",
        "th"
    ]
    assert build_config["enabled-set"] == ["A"]
    files = gather_build_files(build_config, item_cache, test_header=False)
    assert files == [
        "stu", "jkl", "a/b/c/d.h", "mno", "objoptdepx.c", "o2i", "o2s", "abc",
        "def", "ts.c", "tc.c", "tc-b.c", "tc-clock-gettime.c",
        "tc-clock-nanosleep.c", "tc-barrier-performance.c", "a", "b", "ghi"
    ]
    build_config["arch"] = None
    build_config["bsp"] = None
    files = gather_build_files(build_config, item_cache, test_header=False)
    assert files == [
        "ts.c", "tc.c", "tc-b.c", "tc-clock-gettime.c", "tc-clock-nanosleep.c",
        "tc-barrier-performance.c", "a", "b", "ghi"
    ]


def test_build_path_prefix(tmpdir):
    item_cache = create_item_cache(tmpdir, "spec-build-prefix")
    top = Path(tmpdir) / "top"
    (top / "sub" / "inside").mkdir(parents=True)
    (top / "sub" / "inc").mkdir()
    (top / "sub" / "inc" / "inc.h").touch()
    base = Path(__file__).parent.absolute()
    build_config = {
        "arch":
        "foo",
        "bsp":
        "bar",
        "base-directory-map": [{
            "source": str(base / "spec-build-prefix"),
            "target": str(top)
        }],
        "build-uids": ["/g"],
        "bsp-extension":
        "/ext",
        "enabled-set": [],
        "top-directory":
        str(top)
    }
    files = gather_build_files(build_config, item_cache)
    assert files == [
        "sub/subdir.c", "sub/ts.c", "sub/sg.h", "sub/inc/inc.h", "sub/bsp.c",
        "top-extra", "sub/th"
    ]
    (top / "sub" / "inside").rmdir()
    files = gather_build_files(build_config, item_cache, test_header=False)
    assert files == [
        "sub/ts.c", "sub/sg.h", "sub/inc/inc.h", "sub/bsp.c", "top-extra"
    ]
    build_config["build-uids"] = ["/sg", "/g"]
    files = gather_build_files(build_config, item_cache)
    assert files == [
        "ts.c", "sg.h", "sub/ts.c", "sub/sg.h", "sub/inc/inc.h", "sub/bsp.c",
        "top-extra", "th", "sub/th"
    ]
    build_config["bsp"] = "cycle"
    with pytest.raises(ValueError, match="depends on the extension"):
        gather_build_files(build_config, item_cache)
    build_config["bsp"] = "bar"
    build_config["build-uids"] = ["/g", "/g"]
    files = gather_build_files(build_config, item_cache)
    assert files[-3:] == ["sub/bsp.c", "top-extra", "sub/th"]
    assert files.count("sub/th") == 1
    build_config["build-uids"] = ["/g"]
    build_config["enabled-set"] = ["NOEXT"]
    files = gather_build_files(build_config, item_cache)
    assert files == ["bsp.c", "top-extra"]
    build_config["enabled-set"] = []
    build_config["build-uids"] = ["/g", "/g2"]
    with pytest.raises(ValueError, match="more than one extension"):
        gather_build_files(build_config, item_cache)
    build_config["build-uids"] = ["/optx", "/g3"]
    with pytest.raises(ValueError, match="default values of the options"):
        gather_build_files(build_config, item_cache)
    build_config["arch"] = None
    build_config["bsp"] = None
    assert gather_build_files(build_config, item_cache) == []


def test_build_path_prefix_without_map(tmpdir, monkeypatch):
    item_cache = create_item_cache(tmpdir, "spec-build-prefix")
    top = Path(tmpdir) / "top"
    (top / "sub" / "inc").mkdir(parents=True)
    (top / "sub" / "inc" / "inc.h").touch()
    monkeypatch.chdir(top)
    build_config = {
        "arch": None,
        "bsp": None,
        "base-directory-map": [],
        "build-uids": ["/g"],
        "enabled-set": [],
        "top-directory": str(top)
    }
    files = gather_build_files(build_config, item_cache, test_header=False)
    assert files == ["sub/ts.c", "sub/sg.h", "sub/inc/inc.h", "top-extra"]


def test_build_operators(tmpdir, monkeypatch):
    item_cache = create_item_cache(tmpdir, "spec-build-ops")
    build_config = {
        "arch": None,
        "bsp": None,
        "base-directory-map": [],
        "build-uids": ["/g"],
        "enabled-set": ["A"],
        "top-directory": str(Path(__file__).parent.absolute())
    }
    files = gather_build_files(build_config, item_cache, test_header=False)
    assert files == ["dir.c", "file.c", "eq.c", "eqlist.c", "cond.c"]
    build_config["top-directory"] = str(tmpdir)
    files = gather_build_files(build_config, item_cache, test_header=False)
    assert files == ["eq.c", "eqlist.c", "cond.c"]
    del build_config["top-directory"]
    monkeypatch.chdir(Path(__file__).parent)
    files = gather_build_files(build_config, item_cache, test_header=False)
    assert files == ["dir.c", "file.c", "eq.c", "eqlist.c", "cond.c"]


def test_build_variables():
    variables = _Variables({"B": "b"}, ["A"])
    assert list(variables) == ["B"]
    assert len(variables) == 1
    assert variables["A"] == "1"
    assert variables["B"] == "b"
    assert variables["C"] == "0"


def test_build_action_format(tmpdir):
    spec_dir = Path(tmpdir) / "spec"
    shutil.copytree(Path(__file__).parent / "spec-build-format", spec_dir)
    item_cache = create_item_cache(tmpdir, str(spec_dir))
    formatter = SpecYAMLFormatter(clang_format_path="clang-format",
                                  clang_format_style={},
                                  indent_lists=False)
    status = verify_specification_format(item_cache, formatter=formatter)
    assert status.critical == 0
    assert status.error == 0
    hex_actions = (spec_dir / "hex.yml").read_text(encoding="utf-8")
    assert """actions:
- get-integer: null
- assert-aligned: 0x00001000
- assert-eq: 0x00004000
- assert-ge: 0x00001000
- assert-gt: 0x00000000
- assert-in-set:
  - 0x00001000
  - 0x00002000
- assert-le: 0x00010000
- assert-lt: 0x00020000
- assert-ne: 0x00003000
- format-and-define: null
""" in hex_actions
    assert "  value: 0x00004000\n" in hex_actions
    dec_actions = (spec_dir / "dec.yml").read_text(encoding="utf-8")
    assert """actions:
- get-integer: null
- assert-aligned: 16
- assert-eq: true
- assert-ge: 1
- assert-in-set:
  - 16
  - abc
- assert-le: ABC
- format-and-define: null
""" in dec_actions
    assert "  value: 32\n" in dec_actions
