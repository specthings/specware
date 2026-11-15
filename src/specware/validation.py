# SPDX-License-Identifier: BSD-2-Clause
""" Provides methods to generate C language validation tests. """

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

# pylint: disable=too-many-lines

import itertools
import math
import functools
import os
import logging
import re
from typing import Any, Iterable, Optional

from specitems import (ClangFormatter, ContentContext, Item, ItemCache,
                       ItemGetValueContext, ItemMapper, create_unique_link,
                       get_value_plural, parse_attribute_path)

from .build import get_build_base_directory
from .contentc import (CContent, CInclude, enabled_by_to_exp,
                       OptionExpressionMapper, OptionExpressions,
                       GenericContent, get_integer_type, get_value_compound,
                       get_value_params, get_value_doxygen_group,
                       get_value_doxygen_function, get_value_unspecified_type)
from .rtems import is_export_affected
from .transitionmap import TransitionMap

_CaseToSuite = dict[str, list["_TestItem"]]


def _get_spec(ctx: ItemGetValueContext) -> Any:
    return ctx.item.spec


def _get_test_context_instance(ctx: ItemGetValueContext) -> Any:
    return f"{ctx.item.ident}_Instance"


def _get_test_context_type(ctx: ItemGetValueContext) -> Any:
    return f"{ctx.item.ident}_Context"


def _get_test_ident(ctx: ItemGetValueContext) -> Any:
    return ctx.item.ident


def _get_test_run(ctx: ItemGetValueContext) -> Any:
    return f"{ctx.item.ident}_Run"


def _get_test_suite_name(ctx: ItemGetValueContext) -> Any:
    return ctx.item.ident


class _Mapper(ItemMapper):

    def __init__(self, item: Item):
        super().__init__(item)
        self._step = 0
        self.add_default_get_value("spec", _get_spec)
        self.add_get_value("glossary/term:/plural", get_value_plural)
        self.add_get_value("interface/function:/name",
                           get_value_doxygen_function)
        self.add_get_value("interface/function:/params/name", get_value_params)
        self.add_get_value("interface/group:/name", get_value_doxygen_group)
        self.add_get_value("interface/macro:/name", get_value_doxygen_function)
        self.add_get_value("interface/macro:/params/name", get_value_params)
        self.add_get_value("interface/struct:/name", get_value_compound)
        self.add_get_value("interface/union:/name", get_value_compound)
        self.add_get_value("interface/unspecified-function:/name",
                           get_value_doxygen_function)
        self.add_get_value("interface/unspecified-struct:/name",
                           get_value_unspecified_type)
        self.add_get_value("interface/unspecified-union:/name",
                           get_value_unspecified_type)
        self.add_get_value("memory-benchmark:/test-suite-name",
                           _get_test_suite_name)
        self.add_get_value(
            "requirement/functional/action:/test-context-instance",
            _get_test_context_instance)
        self.add_get_value("requirement/functional/action:/test-context-type",
                           _get_test_context_type)
        self.add_get_value("requirement/functional/action:/test-ident",
                           _get_test_ident)
        self.add_get_value("requirement/functional/action:/test-run",
                           _get_test_run)
        self.add_get_value(
            "requirement/functional/fatal-error:/test-suite-name",
            _get_test_suite_name)
        self.add_get_value("runtime-measurement-test:/test-context-type",
                           _get_test_context_type)
        self.add_get_value("test-case:/step", self._get_step)
        self.add_get_value("test-case:/test-context-instance",
                           _get_test_context_instance)
        self.add_get_value("test-case:/test-context-type",
                           _get_test_context_type)
        self.add_get_value("test-case:/test-ident", _get_test_ident)
        self.add_get_value("test-case:/test-run", _get_test_run)
        self.add_get_value("test-suite:/test-suite-name", _get_test_suite_name)

    @property
    def steps(self):
        """ The count of test steps. """
        return self._step

    def reset(self):
        """ Resets the test step counter. """
        self._step = 0

    def _get_step(self, ctx: ItemGetValueContext) -> Any:
        if ctx.args is None:
            inc = 1
        else:
            inc = int(ctx.args)
        step = self._step
        self._step = step + inc
        if ctx.args is None:
            return str(step)
        return f"Accounts for {inc} test plan steps"


def _add_ingroup(content: CContent, items: list["_TestItem"]) -> None:
    content.add_ingroup([item.ident for item in items])


_CTX = re.compile(r"(^|\W)ctx(\W|$)")


class _TestItem:
    """ A test item with a default implementation for test cases. """

    # pylint: disable=too-many-public-methods
    def __init__(self, item: Item, formatter: Optional[ClangFormatter] = None):
        self.item = item
        self._args: dict[str, list[str]] = {}
        self._context = f"{self.ident}_Context"
        self._mapper = _Mapper(item)
        self._formatter = formatter

    def __getitem__(self, key: str):
        return self.item[key]

    @property
    def uid(self) -> str:
        """ Is the item UID. """
        return self.item.uid

    @property
    def ident(self) -> str:
        """ Is the test identifier. """
        return self.item.ident

    @property
    def context(self) -> str:
        """ Is the test case context type. """
        return self._context

    @property
    def name(self) -> str:
        """ Is the name. """
        return self.item.spec

    @property
    def includes(self) -> list[str]:
        """ Is the list of includes. """
        return self.item["test-includes"]

    @property
    def local_includes(self) -> list[str]:
        """ Is the list of local includes. """
        return self.item["test-local-includes"]

    @property
    def brief(self) -> str:
        """ Is the substituted brief description. """
        return self.substitute_text(self["test-brief"])

    @property
    def description(self) -> str:
        """ Is the substituted description. """
        return self.substitute_text(self["test-description"])

    def substitute_code(self, text: Optional[str], prefix: str = "") -> str:
        """
        Perform a variable substitution for code with an optional prefix.
        """
        return self._mapper.substitute(text, prefix=prefix)

    def substitute_text(self, text: Optional[str], prefix: str = "") -> str:
        """
        Perform a variable substitution for text with an optional prefix.
        """
        return self._mapper.substitute(text, prefix=prefix)

    def add_test_case_description(self, content: CContent,
                                  test_case_to_suites: _CaseToSuite) -> None:
        """ Add the test case description. """
        with content.defgroup_block(self.ident, self.name):
            test_suites = test_case_to_suites[self.uid]
            _add_ingroup(content, test_suites)
            content.add_brief_description(self.brief)
            content.wrap(self.description)
            self.add_test_case_action_description(content)
            content.add("@{")

    def add_test_case_action_description(self, content: CContent) -> None:
        """ Add the test case action description. """
        actions = self["test-actions"]
        if actions:
            content.add("This test case performs the following actions:")
            for action in actions:
                content.wrap(self.substitute_text(action["action-brief"]),
                             initial_indent="- ")
                for check in action["checks"]:
                    content.wrap(self.substitute_text(check["brief"]),
                                 initial_indent="  - ",
                                 subsequent_indent="    ")

    def _add_test_case_actions(self,
                               content: CContent) -> tuple[CContent, bool]:
        actions = content.fragment()
        ctx_overall_unused = True
        for index, action in enumerate(self["test-actions"]):
            body = content.fragment()
            body.text_width -= len(body.tab)
            code = self.substitute_text(action["action-code"])
            body.add(code)
            ctx_unused = _CTX.search(code) is None
            for check in action["checks"]:
                with body.comment_block():
                    body.wrap(self.substitute_text(check["brief"]))
                code = self.substitute_text(check["code"])
                body.append(code)
                ctx_unused = ctx_unused and _CTX.search(code) is None
            ctx_overall_unused = ctx_overall_unused and ctx_unused
            method = f"{self.ident}_Action_{index}"
            if self.context == "void" or ctx_unused:
                args = []
                params = []
            else:
                args = ["ctx"]
                params = [f"{self.context} *ctx"]
            actions.gap = False
            actions.call_function(None, method, args)
            with content.doxygen_block():
                content.add_brief_description(
                    self.substitute_text(action["action-brief"]))
            content.gap = False
            with content.function("static void", method, params):
                content.append(body)
        return actions, ctx_overall_unused

    def _get_run_params(self, header: Optional[dict[str, Any]]) -> list[str]:
        if not header:
            return []
        return [
            self.substitute_text(param["specifier"],
                                 f"test-header/run-params[{index}]")
            for index, param in enumerate(header["run-params"])
        ]

    def add_header_body(self, content: CContent, header: dict[str,
                                                              Any]) -> None:
        """ Add the test header body. """
        content.add(self.substitute_code(header["code"]))
        with content.doxygen_block():
            content.add_brief_description("Runs the parameterized test case.")
            content.add_param_description(header["run-params"])
        content.gap = False
        content.declare_function("void", f"{self.ident}_Run",
                                 self._get_run_params(header))

    def add_support_method(self, content: CContent, key: str,
                           name: str) -> str:
        """ Add the support method to the content. """
        info = self[key]
        if not info:
            return "NULL"
        content.add_description_block(
            self.substitute_text(info["brief"]),
            self.substitute_text(info["description"]))
        code = self.substitute_code(info["code"])
        if _CTX.search(code) is None:
            params = []
            args = []
        else:
            params = [f"{self.context} *ctx"]
            args = ["ctx"]
        method = f"{self.ident}_{name}"
        with content.function("static void", method, params):
            content.append(code)
        self._args[method] = args
        return method

    def add_wrapped_method(self,
                           content: CContent,
                           key: str,
                           name: str,
                           mandatory_code: Optional[GenericContent] = None,
                           optional_code: Optional[GenericContent] = None,
                           ret: str = "void",
                           extra_params: Optional[list[str]] = None,
                           extra_args: Optional[list[str]] = None) -> str:
        """ Add the wrapped method to the content. """
        # pylint: disable=too-many-arguments
        # pylint: disable=too-many-positional-arguments
        # pylint: disable=too-many-locals

        info = self[key]
        if not info and not mandatory_code:
            return "NULL"
        if extra_params is None:
            extra_params = []
        if extra_args is None:
            extra_args = []
        method = f"{self.ident}_{name}"
        ctx_unused = True
        unused_args: list[str] = []
        if info:
            content.add_description_block(
                self.substitute_text(info["brief"]),
                self.substitute_text(info["description"]))
            code = self.substitute_code(info["code"])
            ctx_unused = _CTX.search(code) is None
            if ctx_unused:
                params = []
                args = []
            else:
                params = [f"{self.context} *ctx"]
                args = ["ctx"]
            for param, arg in zip(extra_params, extra_args):
                if re.search(f"(^|\\W){arg}(\\W|$)", code) is None:
                    unused_args.append(arg)
                else:
                    params.append(param)
                    args.append(arg)
            with content.function(f"static {ret}", method, params):
                content.append(code)
        body = content.fragment()
        body.append(mandatory_code)
        body.append(optional_code)
        ctx_unused = ctx_unused and _CTX.search(str(body)) is None
        if info:
            body.gap = False
            ret_2 = None if ret == "void" else "return"
            body.call_function(ret_2, method, args)
        wrap = f"{method}_Wrap"
        params = ["void *arg"] + extra_params
        with content.function(f"static {ret}", wrap, params):
            if ctx_unused:
                content.append("(void) arg;")
            else:
                content.append([f"{self.context} *ctx;", "", "ctx = arg;"])
            content.append([f"(void) {arg};" for arg in unused_args])
            content.append(body)
        return wrap

    def add_support_method_call(self, content: CContent, method: str) -> None:
        """ Add the method call to the content if the method is not NULL. """
        if method != "NULL":
            content.gap = False
            content.call_function(None, method, self._args[method])

    def add_function(self, content: CContent, key: str, name: str) -> None:
        """
        Add the function with the name to the content if there is one defined
        for the attribute key.
        """
        code = self[key]
        if code is not None:
            code = self.substitute_code(code)
            if _CTX.search(code) is None:
                args = []
                params = []
            else:
                args = ["ctx"]
                params = [f"{self.context} *ctx"]
            name = f"{self.ident}_{name}"
            self._args[name] = args
            with content.function("static void", name, params):
                content.append(code)

    def add_default_context_members(self, content: CContent) -> None:
        """ Add the default context members to the content """
        for param in self._get_run_params(self["test-header"]):
            content.add_description_block(
                "This member contains a copy of the corresponding "
                f"{self.ident}_Run() parameter.", None)
            content.add(f"{param.strip()};")

    def add_context(self, content: CContent) -> str:
        """ Add the context to the content. """
        content.add(self.substitute_code(self["test-context-support"]))
        default_members = content.fragment()
        with default_members.indent():
            self.add_default_context_members(default_members)
        if not self["test-context"] and not default_members:
            return "NULL"
        with content.doxygen_block():
            content.add_brief_description(
                f"Test context for {self.name} test case.")
        content.append("typedef struct {")
        gap = False
        with content.indent():
            for info in self["test-context"]:
                content.add_description_block(
                    self.substitute_text(info["brief"]),
                    self.substitute_text(info["description"]))
                content.add(self.substitute_code(f"{info['member'].strip()};"))
            gap = content.gap
        content.gap = gap
        content.add(default_members)
        content.append([
            f"}} {self.context};", "", f"static {self.context}",
            f"  {self.ident}_Instance;"
        ])
        return f"&{self.ident}_Instance"

    def generate_header(self, base_directory: str, header: dict[str, Any],
                        context: ContentContext) -> None:
        """ Generate the test header. """
        content = CContent(context.for_work(self.item.uid))
        content.register_license_and_copyrights_of_item(self.item)
        content.prepend_spdx_license_identifier()
        with content.file_block():
            content.add_ingroup([self.ident])
        content.add_copyrights_and_licenses()
        content.add_automatically_generated_warning()
        with content.header_guard(os.path.basename(header["target"])):
            content.add_includes(list(map(CInclude, header["includes"])))
            content.add_includes(list(map(CInclude, header["local-includes"])),
                                 local=True)
            with content.extern_c():
                with content.add_to_group(self.ident):
                    self.add_header_body(content, header)
        content.write(os.path.join(base_directory, header["target"]),
                      formatter=self._formatter)

    def _add_fixture(self, content: CContent, instance: str) -> Optional[str]:
        setup = self.add_wrapped_method(content, "test-setup", "Setup")
        stop = self.add_wrapped_method(content, "test-stop", "Stop")
        teardown = self.add_wrapped_method(content, "test-teardown",
                                           "Teardown")
        if all(ptr == "NULL" for ptr in [instance, setup, stop, teardown]):
            return None
        content.add([
            f"static T_fixture {self.ident}_Fixture = {{",
            f"  .setup = {setup},", f"  .stop = {stop},",
            f"  .teardown = {teardown},", "  .scope = NULL,",
            f"  .initial_context = {instance}", "};"
        ])
        return f"&{self.ident}_Fixture"

    def assign_run_params(self, content: CContent, header: dict[str,
                                                                Any]) -> None:
        """ Assigns the run parameters to the context.  """
        if header["run-params"]:
            content.add([f"ctx = &{self.ident}_Instance;"] + [
                f"ctx->{param['name']} = {param['name']};"
                for param in header["run-params"]
            ])

    def _add_fixture_node_and_remark(self, content: CContent,
                                     epilogue: CContent) -> None:
        content.add(f"static T_fixture_node {self.ident}_Node;")
        content.add([
            f"static T_remark {self.ident}_Remark = {{", "  .next = NULL,",
            f"  .remark = \"{self.ident}\"", "};"
        ])
        epilogue.call_function(None, "T_add_remark", [f"&{self.ident}_Remark"])
        epilogue.gap = False
        epilogue.add("T_pop_fixture();")

    def _add_runner_prologue_and_epilogue(self, content: CContent,
                                          prologue: CContent,
                                          epilogue: CContent, fixture: str,
                                          ctx_unused: bool) -> None:
        # pylint: disable=too-many-arguments
        # pylint: disable=too-many-positional-arguments
        header = self["test-header"]
        if self.context == "void" or (ctx_unused and not header["run-params"]):
            result = "(void)"
        else:
            prologue.add(f"{self.context} *ctx;")
            self.assign_run_params(prologue, header)
            result = "ctx ="
        if header["freestanding"]:
            prologue.call_function(result, "T_case_begin",
                                   [f"\"{self.ident}\"", fixture])
            epilogue.add("T_case_end();")
        else:
            prologue.call_function(result, "T_push_fixture",
                                   [f"&{self.ident}_Node", fixture])
            self._add_fixture_node_and_remark(content, epilogue)

    def generate(self, content: CContent, base_directory: str,
                 test_case_to_suites: _CaseToSuite,
                 _options: OptionExpressions) -> None:
        """ Generate the content. """
        # pylint: disable=too-many-locals
        self.add_test_case_description(content, test_case_to_suites)
        instance = self.add_context(content)
        content.add(self.substitute_code(self["test-support"]))
        fixture = self._add_fixture(content, instance)
        self._mapper.reset()
        actions, ctx_unused = self._add_test_case_actions(content)
        header = self["test-header"]
        prologue = content.fragment()
        epilogue = content.fragment()
        if header:
            self.generate_header(base_directory, header, content.context)
            ret = "void"
            name = f"{self.ident}_Run"
            params = self._get_run_params(header)
            if self._mapper.steps > 0 and not fixture:
                fixture = "&T_empty_fixture"
            if fixture:
                self._add_runner_prologue_and_epilogue(content, prologue,
                                                       epilogue, fixture,
                                                       ctx_unused)
            align = True
        else:
            ret = ""
            params = [f"{self.ident}"]
            if fixture:
                params.append(fixture)
                name = "T_TEST_CASE_FIXTURE"
            else:
                name = "T_TEST_CASE"
            if self.context != "void" and not ctx_unused:
                prologue.add([
                    f"{self.context} *ctx;", "", "ctx = T_fixture_context();"
                ])
            align = False
            with content.function_block(
                    f"void T_case_body_{self.ident}( void )"):
                pass
            content.gap = False
        with content.function(ret, name, params, align=align):
            content.add(prologue)
            if self._mapper.steps > 0:
                content.add(f"T_plan( {self._mapper.steps} );")
            content.add(actions)
            content.add(epilogue)
        content.add("/** @} */")


class _TestSuiteItem(_TestItem):
    """ A test suite item. """

    def generate(self, content: CContent, _base_directory: str,
                 _test_case_to_suites: _CaseToSuite,
                 _options: OptionExpressions) -> None:
        with content.defgroup_block(self.ident, self.name):
            group = self.item.parent("requirement-refinement")["identifier"]
            content.add(f"@ingroup {group}")
            content.add_brief_description(self.brief)
            content.wrap(self.description)
            content.add("@{")
        content.add(self.substitute_code(self["test-code"]))
        content.add("/** @} */")


class _FatalErrorItem(_TestItem):
    """ A fatal error item. """

    @property
    def includes(self) -> list[str]:
        """ Is the list of includes. """
        return list(
            set(self.item["test-includes"] + [
                "rtems.h", "rtems/bspIo.h", "rtems/sysinit.h",
                "rtems/test-info.h", "rtems/testopts.h", "rtems/score/atomic.h"
            ]))

    @property
    def local_includes(self) -> list[str]:
        """ Is the list of local includes. """
        return list(set(self.item["test-local-includes"] + ["tx-support.h"]))

    def generate(self, content: CContent, _base_directory: str,
                 _test_case_to_suites: _CaseToSuite,
                 _options: OptionExpressions) -> None:
        with content.defgroup_block(self.ident, self.name):
            group = self.item.parent("requirement-refinement")["identifier"]
            content.add(f"@ingroup {group}")
            content.add_brief_description(self.brief)
            content.wrap(self.description)
            content.add("@{")
        content.add("""
static void FatalErrorTestCase(
  rtems_fatal_source source,
  rtems_fatal_code   code
)
{""")
        with content.indent():
            content.append(self.substitute_code(self["test-case-code"]))
        content.add("}")
        content.add(self.substitute_code(self["test-support"]))
        content.add("""static rtems_fatal_source fatal_error_test_source;

static rtems_fatal_code fatal_error_test_code;""")
        content.gap = True
        content.add(f"T_TEST_CASE({self.ident})")
        content.append("""{
  FatalErrorTestCase( fatal_error_test_source, fatal_error_test_code );
}""")
        content.add(f"const char rtems_test_name[] = \"{self.ident}\";")
        content.add("""static char fatal_error_test_buffer[ 512 ];

static const T_action fatal_error_test_actions[] = {
  T_report_hash_sha256
};

static const T_config fatal_error_test_config = {
  .name = rtems_test_name,
  .buf = fatal_error_test_buffer,
  .buf_size = sizeof( fatal_error_test_buffer ),
  .putchar = rtems_put_char,
  .verbosity = RTEMS_TEST_VERBOSITY,
#if defined(CONFIGURE_APPLICATION_NEEDS_CLOCK_DRIVER)
  .now = T_now_clock,
#else
  .now = T_now_tick,
#endif
  .allocate = T_memory_allocate,
  .deallocate = T_memory_deallocate,
  .action_count = T_ARRAY_SIZE( fatal_error_test_actions ),
  .actions = fatal_error_test_actions
};

static bool fatal_error_test_initialized;

static void FatalErrorTestInitialize( void )
{
  if ( !fatal_error_test_initialized ) {
    fatal_error_test_initialized = true;
    rtems_test_begin( rtems_test_name, TEST_STATE );
    T_register();
    T_run_initialize( &fatal_error_test_config );
  }
}

static Atomic_Uint fatal_error_test_counter;

static void FatalErrorTestExtension(
  rtems_fatal_source source,
  bool always_set_to_false,
  rtems_fatal_code code
)
{
  rtems_fatal_code exit_code;

  (void) always_set_to_false;

  if ( source == RTEMS_FATAL_SOURCE_EXIT ) {
    return;
  }

  if (
    _Atomic_Fetch_add_uint(
      &fatal_error_test_counter,
      1,
      ATOMIC_ORDER_RELAXED
    ) != 0
  ) {
    return;
  }

  fatal_error_test_source = source;
  fatal_error_test_code = code;
  FatalErrorTestInitialize();
  T_make_runner();
  T_run_all();

  if ( T_run_finalize() ) {
    rtems_test_end( rtems_test_name );
    exit_code = 0;
  } else {
    exit_code = 1;
  }

  rtems_fatal( RTEMS_FATAL_SOURCE_EXIT, exit_code );
}

RTEMS_SYSINIT_ITEM(
  FatalErrorTestInitialize,
  RTEMS_SYSINIT_BSP_EARLY,
  RTEMS_SYSINIT_ORDER_FIRST
);

#if !defined(CONFIGURE_MAXIMUM_FILE_DESCRIPTORS)
#define CONFIGURE_MAXIMUM_FILE_DESCRIPTORS 0

#define CONFIGURE_APPLICATION_DISABLE_FILESYSTEM
#endif

#define CONFIGURE_DISABLE_NEWLIB_REENTRANCY

#ifdef FATAL_ERROR_TEST_INITIAL_EXTENSION
#define OPTIONAL_FATAL_ERROR_TEST_INITIAL_EXTENSION \\
  FATAL_ERROR_TEST_INITIAL_EXTENSION,
#else
#define OPTIONAL_FATAL_ERROR_TEST_INITIAL_EXTENSION
#endif

#define CONFIGURE_INITIAL_EXTENSIONS \\
  OPTIONAL_FATAL_ERROR_TEST_INITIAL_EXTENSION \\
  { .fatal = FatalInitialExtension }, \\
  { .fatal = FatalErrorTestExtension }

#if !defined(CONFIGURE_RTEMS_INIT_TASKS_TABLE)

#define CONFIGURE_IDLE_TASK_INITIALIZES_APPLICATION

#if !defined(CONFIGURE_IDLE_TASK_BODY)

#define CONFIGURE_IDLE_TASK_BODY IdleBody

void *IdleBody( uintptr_t ignored )
{
  (void) ignored;

  rtems_fatal( RTEMS_FATAL_SOURCE_EXIT, 1 );
}

#endif /* CONFIGURE_IDLE_TASK_BODY */

#endif /* CONFIGURE_IDLE_TASK_INITIALIZES_APPLICATION */

#define CONFIGURE_INIT

#include <rtems/confdefs.h>

/** @} */""")


_IdxToX = tuple[tuple[str, ...], ...]


def _to_enum(prefix: str, conditions: list[Any]) -> _IdxToX:
    return tuple(
        tuple([f"{prefix}_{condition['name']}"] + [
            f"{prefix}_{condition['name']}_{state['name']}"
            for state in condition["states"]
        ] + [f"{prefix}_{condition['name']}_NA"]) for condition in conditions)


def _get_representatives(state: dict[str, Any]) -> list[dict[str, Any]]:
    return state.get("representatives") or []


def _get_representative_count(state: dict[str, Any]) -> int:
    return max(1, len(_get_representatives(state)))


def _check_state(item: Item, kind: str, condition: dict[str, Any],
                 state: dict[str, Any]) -> None:
    name = (f"{kind}-condition state '{condition['name']}/{state['name']}' "
            f"of item '{item.uid}'")
    representatives = _get_representatives(state)
    if kind == "post" and representatives:
        raise ValueError(f"{name} shall have no representatives")
    if state["test-code"] is None and not representatives:
        raise ValueError(f"{name} shall have test code or representatives")


def _get_state_descriptions(state: dict[str, Any]) -> list[str]:
    representatives = _get_representatives(state)
    if not representatives:
        return [state["name"]]
    return [
        f"{state['name']}{representative['name']}"
        for representative in representatives
    ]


def _add_condition_enum(content: CContent, co_idx_to_enum: _IdxToX) -> None:
    for enum in co_idx_to_enum:
        content.add("typedef enum {")
        with content.indent():
            content.add(",\n".join(enum[1:]))
        content.add(f"}} {enum[0]};")


_MAX_REPRESENTATIVE_COUNT = 1024

_MAX_SCOPE_LENGTH = 128


def _skip_representative(_ctx: ItemGetValueContext) -> Any:
    """ Adds code to skip the current run of a representative. """
    return "ctx->Map.skip_rep = true;"


def _get_products(item: Item) -> list[list[int]]:
    names = [condition["name"] for condition in item["pre-conditions"]]
    groups = []
    seen: set[str] = set()
    for group_index, group in enumerate(
            item.get("representative-products") or []):
        prefix = f"representative product {group_index} of item '{item.uid}'"
        if len(group) < 2:
            raise ValueError(f"{prefix} shall name at least two "
                             "pre-conditions")
        for name in group:
            if name not in names:
                raise ValueError(
                    f"{prefix} names the unknown pre-condition '{name}'")
            if name in seen:
                raise ValueError(f"pre-condition '{name}' of item "
                                 f"'{item.uid}' is in more than one "
                                 "representative product")
            seen.add(name)
        groups.append([names.index(name) for name in group])
    return groups


def _check_limits(item: Item) -> None:
    for group_index, group in enumerate(_get_products(item)):
        count = math.prod(
            max(
                _get_representative_count(state)
                for state in item["pre-conditions"][member]["states"])
            for member in group)
        if count > _MAX_REPRESENTATIVE_COUNT:
            raise ValueError(
                f"representative product {group_index} of item "
                f"'{item.uid}' has up to {count} combinations, the limit is "
                f"{_MAX_REPRESENTATIVE_COUNT}")
    length = 0
    for condition in item["pre-conditions"]:
        for state in condition["states"]:
            count = _get_representative_count(state)
            if count > _MAX_REPRESENTATIVE_COUNT:
                raise ValueError(f"pre-condition state '{condition['name']}/"
                                 f"{state['name']}' of item '{item.uid}' has "
                                 f"{count} representatives, the limit is "
                                 f"{_MAX_REPRESENTATIVE_COUNT}")
        descriptions = [
            description for state in condition["states"]
            for description in _get_state_descriptions(state)
        ]
        for description in descriptions:
            if descriptions.count(description) > 1:
                raise ValueError(
                    f"pre-condition '{condition['name']}' of item "
                    f"'{item.uid}' names '{description}' more "
                    "than once in the scope")
        length += 1 + max(len(description) for description in descriptions)
    if length > _MAX_SCOPE_LENGTH:
        raise ValueError(f"the scope of item '{item.uid}' has up to {length} "
                         f"characters, the limit is {_MAX_SCOPE_LENGTH}")


class _ActionRequirementTestItem(_TestItem):
    """ An action requirement test item. """

    def __init__(self, item: Item, formatter: Optional[ClangFormatter] = None):
        super().__init__(item, formatter)
        self._mapper.add_get_value(("requirement/functional/action:"
                                    "/pre-conditions/states/test-code/skip"),
                                   self._skip_pre_condition)
        self._mapper.add_get_value(
            ("requirement/functional/action:/pre-conditions/states"
             "/representatives/test-code/skip"), _skip_representative)
        self._pre_co_skip: dict[int, bool] = {}
        self._pre_co_count = len(item["pre-conditions"])
        self._pre_co_idx_to_enum = _to_enum(f"{self.ident}_Pre",
                                            item["pre-conditions"])
        self._post_co_idx_to_enum = _to_enum(f"{self.ident}_Post",
                                             item["post-conditions"])
        self._pci = "pcs"
        self._pre_co_rep_counts = [[
            _get_representative_count(state) for state in condition["states"]
        ] for condition in item["pre-conditions"]]
        self._has_reps = any(
            _get_representatives(state) for condition in item["pre-conditions"]
            for state in condition["states"])
        _get_products(item)
        if self._has_reps:
            _check_limits(item)
        for kind in ["pre", "post"]:
            for condition in item[f"{kind}-conditions"]:
                for state in condition["states"]:
                    _check_state(item, kind, condition, state)

    @property
    def brief(self) -> str:
        """
        Is the substituted brief description.

        Without a test brief, the brief names the functions of the action
        requirement.
        """
        if self["test-brief"] is not None:
            return super().brief
        names = [
            self.substitute_text(f"${{{parent.uid}:/name}}")
            for parent in self.item.parents("interface-function")
        ]
        if not names:
            return "Tests the action requirement."
        if len(names) > 1:
            names = [", ".join(names[:-1]), names[-1]]
        return f"Tests the action requirement of {' and '.join(names)}."

    def _add_pre_condition_descriptions(self, content: CContent) -> None:
        for condition in self["pre-conditions"]:
            content.add("static const char * const "
                        f"{self.ident}_PreDesc_{condition['name']}[] = {{")
            with content.indent():
                content.add(",\n".join(
                    itertools.chain(
                        (f"\"{name}\"" for state in condition["states"]
                         for name in _get_state_descriptions(state)),
                        ["\"NA\""])))
            content.add("};")
        content.add("static const char * const * const "
                    f"{self.ident}_PreDesc[] = {{")
        with content.indent():
            content.add(",\n".join([
                f"{self.ident}_PreDesc_{condition['name']}"
                for condition in self["pre-conditions"]
            ] + ["NULL"]))
        content.add("};")
        if self._has_reps:
            self._add_representative_support(content)

    @property
    def _rep_total(self) -> int:
        return sum(sum(counts) + 1 for counts in self._pre_co_rep_counts)

    def _add_representative_enums(self, content: CContent) -> None:
        for co_idx, condition in enumerate(self["pre-conditions"]):
            for state_index, state in enumerate(condition["states"]):
                representatives = _get_representatives(state)
                if not representatives:
                    continue
                prefix = self._pre_co_idx_to_enum[co_idx][state_index + 1]
                content.add("typedef enum {")
                with content.indent():
                    content.add(",\n".join(
                        f"{prefix}_{representative['name']}"
                        for representative in representatives))
                content.add(f"}} {prefix}_Rep;")

    def _add_representative_accessors(self, content: CContent) -> None:
        for co_idx, condition in enumerate(self["pre-conditions"]):
            for state_index, state in enumerate(condition["states"]):
                if not _get_representatives(state):
                    continue
                prefix = self._pre_co_idx_to_enum[co_idx][state_index + 1]
                with content.function(f"static {prefix}_Rep",
                                      f"{prefix}_GetRepresentative",
                                      [f"const {self.context} *ctx"]):
                    content.add([
                        f"return ( {prefix}_Rep ) "
                        f"{self.ident}_GetRepresentative( ctx, {co_idx} );"
                    ])

    def _add_representative_support(self, content: CContent) -> None:
        self._add_representative_enums(content)
        offsets_of_conditions = []
        for counts in self._pre_co_rep_counts:
            offsets = list(itertools.accumulate(counts, initial=0))
            offsets.append(offsets[-1] + 1)
            offsets_of_conditions.append(offsets)
        integer_type = get_integer_type(
            max(offsets[-1] for offsets in offsets_of_conditions))
        for condition, offsets in zip(self["pre-conditions"],
                                      offsets_of_conditions):
            content.add(
                f"static const {integer_type} "
                f"{self.ident}_PreRepOffset_{condition['name']}[] = {{")
            with content.indent():
                content.wrap(", ".join(str(offset) for offset in offsets))
            content.add("};")
        content.add(f"static const {integer_type} * const "
                    f"{self.ident}_PreRepOffset[] = {{")
        with content.indent():
            content.add(",\n".join(
                f"{self.ident}_PreRepOffset_{condition['name']}"
                for condition in self["pre-conditions"]))
        content.add("};")
        with content.function("static size_t",
                              f"{self.ident}_GetRepresentativeCountOf",
                              [f"const {self.context} *ctx", "size_t index"]):
            content.add([
                f"const {integer_type} *offsets;",
                "size_t state;",
                "",
                f"offsets = {self.ident}_PreRepOffset[ index ];",
                "state = ctx->Map.pcs[ index ];",
                "",
                "return offsets[ state + 1 ] - offsets[ state ];",
            ])
        self._add_representative_selection(content)
        self._add_representative_accessors(content)
        self._add_representative_record(content, integer_type)

    def _add_representative_selection(self, content: CContent) -> None:
        groups = _get_products(self.item)
        count_of = f"{self.ident}_GetRepresentativeCountOf"
        for group_index, group in enumerate(groups):
            name = f"{self.ident}_GetProductCount_{group_index}"
            params = [f"const {self.context} *ctx"]
            with content.function("static size_t", name, params):
                content.add("return " +
                            " *\n  ".join(f"{count_of}( ctx, {member} )"
                                          for member in group) + ";")
        with content.function("static size_t",
                              f"{self.ident}_GetRepresentative",
                              [f"const {self.context} *ctx", "size_t index"]):
            if groups:
                content.add([
                    "size_t rep;", "size_t count;", "", "rep = ctx->Map.rep;"
                ])
                content.add_blank_line()
                content.add("switch ( index ) {")
                with content.indent():
                    for group_index, group in enumerate(groups):
                        for position, member in enumerate(group):
                            self._add_product_case(content, group_index, group,
                                                   position, member)
                    content.add("default:")
                    with content.indent():
                        content.append("break;")
                content.add("}")
                content.add_blank_line()
                content.call_function("count =", count_of, ["ctx", "index"])
                with content.condition("rep < count"):
                    content.add("return rep;")
            else:
                content.add("size_t count;")
                content.call_function("count =", count_of, ["ctx", "index"])
                with content.condition("ctx->Map.rep < count"):
                    content.add("return ctx->Map.rep;")
            content.add("return count - 1;")
        with content.function("static size_t",
                              f"{self.ident}_GetRepresentativeCount",
                              [f"const {self.context} *ctx"]):
            content.add(["size_t count;", "size_t i;", "", "count = 1;"])
            with content.for_loop("i = 0", f"i < {self._pre_co_count}", "++i"):
                content.add("size_t count_of_condition;")
                content.call_function("count_of_condition =", count_of,
                                      ["ctx", "i"])
                with content.condition("count_of_condition > count"):
                    content.add("count = count_of_condition;")
            for group_index in range(len(groups)):
                content.add_blank_line()
                with content.condition(
                        f"{self.ident}_GetProductCount_{group_index}( ctx ) "
                        "> count"):
                    content.add(f"count = {self.ident}_GetProductCount_"
                                f"{group_index}( ctx );")
            content.add("return count;")

    def _add_product_case(self, content: CContent, group_index: int,
                          group: list[int], position: int,
                          member: int) -> None:
        count_of = f"{self.ident}_GetRepresentativeCountOf"
        content.add(f"case {member}:")
        with content.indent():
            content.call_function(
                "count =", f"{self.ident}_GetProductCount_{group_index}",
                ["ctx"])
            content.add_blank_line()
            with content.condition("rep >= count"):
                content.add("rep = count - 1;")
            content.add_blank_line()
            later = group[position + 1:]
            divisor = " * ".join(f"{count_of}( ctx, {j} )" for j in later)
            if len(later) > 1:
                divisor = f"( {divisor} )"
            if position == 0:
                content.add(f"return rep / {divisor};")
            elif later:
                content.add(f"return ( rep / {divisor} ) % "
                            f"{count_of}( ctx, {member} );")
            else:
                content.add(f"return rep % {count_of}( ctx, {member} );")
        content.add_blank_line()

    def _add_representative_record(self, content: CContent,
                                   integer_type: str) -> None:
        bases = list(
            itertools.accumulate(
                (sum(counts) + 1 for counts in self._pre_co_rep_counts),
                initial=0))[:-1]
        base_type = get_integer_type(self._rep_total)
        content.add(f"static const {base_type} {self.ident}_PreRepBase[] = {{")
        with content.indent():
            content.wrap(", ".join(str(base) for base in bases))
        content.add("};")
        state_type = get_integer_type(
            max(len(counts) for counts in self._pre_co_rep_counts))
        content.add(
            f"static const {state_type} {self.ident}_PreRepStates[] = {{")
        with content.indent():
            content.wrap(", ".join(
                str(len(counts)) for counts in self._pre_co_rep_counts))
        content.add("};")
        with content.function("static void",
                              f"{self.ident}_ResetRepresentatives",
                              [f"{self.context} *ctx"]):
            content.add(["size_t i;", ""])
            with content.for_loop("i = 0", f"i < {self._rep_total}", "++i"):
                content.add("ctx->Map.rep_ran[ i ] = false;")
        with content.function("static void",
                              f"{self.ident}_MarkRepresentatives",
                              [f"{self.context} *ctx"]):
            content.add("size_t i;")
            content.add_blank_line()
            with content.condition("ctx->Map.skip_rep"):
                content.add("return;")
            content.add_blank_line()
            with content.for_loop("i = 0", f"i < {self._pre_co_count}", "++i"):
                content.add([
                    "size_t rep;", "", f"rep = {self.ident}_PreRepBase[ i ] + "
                    f"{self.ident}_PreRepOffset[ i ][ ctx->Map.pcs[ i ] ] + "
                    f"{self.ident}_GetRepresentative( ctx, i );",
                    "ctx->Map.rep_ran[ rep ] = true;"
                ])
        with content.function("static void",
                              f"{self.ident}_CheckRepresentatives",
                              [f"const {self.context} *ctx"]):
            content.add("size_t i;")
            content.add_blank_line()
            with content.for_loop("i = 0", f"i < {self._pre_co_count}", "++i"):
                content.add([
                    f"const {integer_type} *offsets;", "const bool *ran;",
                    "size_t state;", "",
                    f"offsets = {self.ident}_PreRepOffset[ i ];",
                    f"ran = &ctx->Map.rep_ran[ {self.ident}_PreRepBase[ i ] ];"
                ])
                content.add_blank_line()
                with content.for_loop(
                        "state = 0", f"state < {self.ident}_PreRepStates[ i ]",
                        "++state"):
                    content.add(["size_t k;", "bool any;", "", "any = false;"])
                    content.add_blank_line()
                    with content.for_loop("k = offsets[ state ]",
                                          "k < offsets[ state + 1 ]", "++k"):
                        content.add("any = any || ran[ k ];")
                    content.add_blank_line()
                    with content.condition("any"):
                        with content.for_loop("k = offsets[ state ]",
                                              "k < offsets[ state + 1 ]",
                                              "++k"):
                            content.call_function(None, "T_quiet_true", [
                                "ran[ k ]",
                                "\"representative %s did not run\"",
                                f"{self.ident}_PreDesc[ i ][ k ]"
                            ])

    def add_default_context_members(self, content: CContent) -> None:
        super().add_default_context_members(content)
        content.add("struct {")
        with content.indent():
            if self._pci == "pci":
                content.add_description_block(
                    "This member defines the pre-condition indices "
                    "for the next action.", None)
                content.add(f"size_t pci[ {self._pre_co_count} ];")
            content.add_description_block(
                "This member defines the pre-condition states "
                "for the next action.", None)
            content.add(f"size_t pcs[ {self._pre_co_count} ];")
            if self._has_reps:
                content.add_description_block(
                    "This member defines the representative index "
                    "for the next action.", None)
                content.add("size_t rep;")
                content.add_description_block(
                    "If this member is true, then the current run of the "
                    "representatives should be skipped.", None)
                content.add("bool skip_rep;")
                content.add_description_block(
                    "This member records the representatives which ran.", None)
                content.add(f"bool rep_ran[ {self._rep_total} ];")
            content.add_description_block(
                "If this member is true, then the test action "
                "loop is executed.", None)
            content.add("bool in_action_loop;")
            content.add_description_block(
                "This member contains the next transition map index.", None)
            content.add("size_t index;")
            content.add_description_block(
                "This member contains the current transition map entry.", None)
            content.add(f"{self.ident}_Entry entry;")
            content.add_description_block(
                "If this member is true, then the current transition "
                "variant should be skipped.", None)
            content.add("bool skip;")
        content.append("} Map;")

    def _add_fixture_scope(self, content: CContent) -> None:
        params = ["void *arg", "char *buf", "size_t n"]
        with content.function("static size_t", f"{self.ident}_Scope", params):
            content.add([f"{self.context} *ctx;", "", "ctx = arg;"])
            with content.condition("ctx->Map.in_action_loop"):
                if self._has_reps:
                    content.add(
                        [f"size_t pcd[ {self._pre_co_count} ];", "size_t i;"])
                    content.add_blank_line()
                    with content.for_loop("i = 0", f"i < {self._pre_co_count}",
                                          "++i"):
                        content.add(
                            f"pcd[ i ] = {self.ident}_PreRepOffset[ i ]"
                            "[ ctx->Map.pcs[ i ] ] + "
                            f"{self.ident}_GetRepresentative( ctx, i );")
                    content.add_blank_line()
                    pcs = "pcd"
                else:
                    pcs = "ctx->Map.pcs"
                content.call_function(
                    "return", "T_get_scope",
                    [f"{self.ident}_PreDesc", "buf", "n", pcs])
            content.add("return 0;")

    def _add_call(self, content: CContent, key: str, name: str) -> None:
        if self[key] is not None:
            name = f"{self.ident}_{name}"
            content.gap = False
            content.call_function(None, name, self._args[name])

    def _add_skip(self, content: CContent) -> Any:
        state_counts = [len(enum) - 2 for enum in self._pre_co_idx_to_enum]
        weigths = [
            str(
                functools.reduce((lambda x, y: x * y),
                                 state_counts[index + 1:], 1))
            for index in range(self._pre_co_count)
        ]
        integer_type = get_integer_type(int(weigths[0]))
        content.add(f"static const {integer_type} {self.ident}_Weights[] = {{")
        with content.indent():
            content.wrap(", ".join(weigths))
        content.add("};")
        with content.function("static void", f"{self.ident}_Skip",
                              [f"{self.context} *ctx", "size_t index"]):
            if self._pre_co_count == 1:
                content.append(["(void) ctx;", "(void) index;"])
                return
            content.append("switch ( index + 1 ) {")
            fall_through = "/* Fall through */"
            with content.indent():
                for index, enum in enumerate(self._pre_co_idx_to_enum[1:], 1):
                    content.add(f"case {index}:")
                    with content.indent():
                        pci = f"ctx->Map.{self._pci}[ {index} ]"
                        content.append(
                            [f"{pci} = {enum[-1]} - 1;", fall_through])
                content.last = content.last.replace(fall_through, "break;")
            content.append("}")

    def _add_test_variant(self, content: CContent,
                          transition_map: TransitionMap) -> None:
        entry = "ctx->Map.entry"
        for index in range(self._pre_co_count):
            content.gap = False
            prepare = f"{self._pre_co_idx_to_enum[index][0]}_Prepare"
            content.call_function(
                None, prepare,
                self._args[prepare] + [f"ctx->Map.pcs[ {index} ]"])
            if self._pre_co_skip.get(index, False):
                with content.condition("ctx->Map.skip"):
                    content.call_function(None, f"{self.ident}_Skip",
                                          ["ctx", str(index)])
                    content.append("return;")
                content.add_blank_line()
        if self._has_reps:
            with content.condition("ctx->Map.skip_rep"):
                content.append("return;")
            content.add_blank_line()
        self._add_call(content, "test-action", "Action")
        for index, enum in enumerate(self._post_co_idx_to_enum):
            check = f"{enum[0]}_Check"
            content.gap = False
            content.call_function(
                None, check, self._args[check] +
                [f"{entry}.{transition_map.get_post_entry_member(index)}"])

    def _add_loop_body(self, content: CContent,
                       transition_map: TransitionMap) -> None:
        entry = "ctx->Map.entry"
        content.call_function(f"{entry} =", f"{self.ident}_PopEntry", ["ctx"])
        if transition_map.pre_co_summary[0] or transition_map.has_duplicate():
            with content.condition(f"{entry}.Skip"):
                content.append("continue;")
            content.add_blank_line()
        if transition_map.has_pre_co_not_applicable():
            name = f"{self.ident}_SetPreConditionStates"
            content.gap = False
            content.call_function(None, name, ["ctx"])
        if self._has_reps:
            content.add_blank_line()
            with content.for_loop(
                    "ctx->Map.rep = 0", "ctx->Map.rep < "
                    f"{self.ident}_GetRepresentativeCount( ctx )",
                    "++ctx->Map.rep"):
                content.add("ctx->Map.skip_rep = false;")
                self._add_variant_calls(content)
                if self._pre_co_skip:
                    content.add_blank_line()
                    with content.condition("ctx->Map.skip"):
                        content.append("break;")
                content.call_function(None,
                                      f"{self.ident}_MarkRepresentatives",
                                      ["ctx"])
        else:
            self._add_variant_calls(content)

    def _add_variant_calls(self, content: CContent) -> None:
        self._add_call(content, "test-prepare", "Prepare")
        content.gap = False
        content.call_function(None, f"{self.ident}_TestVariant", ["ctx"])
        self._add_call(content, "test-cleanup", "Cleanup")

    def _add_for_loops(self, content: CContent, transition_map: TransitionMap,
                       index: int) -> None:
        if index < self._pre_co_count:
            var = f"ctx->Map.{self._pci}[ {index} ]"
            begin = self._pre_co_idx_to_enum[index][1]
            end = self._pre_co_idx_to_enum[index][-1]
            with content.for_loop(f"{var} = {begin}", f"{var} < {end}",
                                  f"++{var}"):
                self._add_for_loops(content, transition_map, index + 1)
        else:
            self._add_loop_body(content, transition_map)

    def _add_set_pre_co_states(self, content: CContent,
                               transition_map: TransitionMap) -> None:
        ret = "static void"
        name = f"{self.ident}_SetPreConditionStates"
        params = [f"{self.context} *ctx"]
        with content.function(ret, name, params, align=True):
            entry = "ctx->Map.entry"
            gap = False
            for index, pre_co in enumerate(self.item["pre-conditions"]):
                pcs_pci = f"ctx->Map.pcs[ {index} ] = ctx->Map.pci[ {index} ];"
                if transition_map.pre_co_summary[index + 1]:
                    is_na = f"{entry}.Pre_{pre_co['name']}_NA"
                    with content.first_condition(is_na):
                        enum_na = self._pre_co_idx_to_enum[index][-1]
                        content.add(f"ctx->Map.pcs[ {index} ] = {enum_na};")
                    with content.final_condition():
                        content.add(pcs_pci)
                    gap = True
                else:
                    content.gap = gap
                    gap = False
                    content.add(pcs_pci)

    def _add_pop_entry(self, content: CContent) -> None:
        ret = f"static inline {self.ident}_Entry"
        name = f"{self.ident}_PopEntry"
        params = [f"{self.context} *ctx"]
        with content.function(ret, name, params, align=True):
            content.add("size_t index;")
            if self._pre_co_skip:
                with content.first_condition("ctx->Map.skip"):
                    content.add([
                        "size_t i;", "", "ctx->Map.skip = false;", "index = 0;"
                    ])
                    with content.for_loop("i = 0", f"i < {self._pre_co_count}",
                                          "++i"):
                        content.append(f"index += {self.ident}_Weights[ i ]"
                                       f" * ctx->Map.{self._pci}[ i ];")
                with content.final_condition():
                    content.add("index = ctx->Map.index;")
                content.add("ctx->Map.index = index + 1;")
            else:
                content.add(
                    ["index = ctx->Map.index;", "ctx->Map.index = index + 1;"])
                content.gap = False
            content.add([
                f"return {self.ident}_Entries[",
                f"  {self.ident}_Map[ index ]", "];"
            ])

    def _add_test_case(self, content: CContent, transition_map: TransitionMap,
                       header: dict[str, Any]) -> None:
        if self._pre_co_skip:
            self._add_skip(content)
        self._add_pop_entry(content)
        if transition_map.has_pre_co_not_applicable():
            self._add_set_pre_co_states(content, transition_map)
        with content.function("static void", f"{self.ident}_TestVariant",
                              [f"{self.context} *ctx"]):
            self._add_test_variant(content, transition_map)
        fixture = f"{self.ident}_Fixture"
        prologue = content.fragment()
        epilogue = content.fragment()
        map_members_initialization = [
            "ctx->Map.in_action_loop = true;", "ctx->Map.index = 0;"
        ]
        if self._pre_co_skip:
            map_members_initialization.append("ctx->Map.skip = false;")
        if self._has_reps:
            map_members_initialization.append(
                f"{self.ident}_ResetRepresentatives( ctx );")
        if header:
            ret = "void"
            name = f"{self.ident}_Run"
            params = self._get_run_params(header)
            prologue.add([f"{self.context} *ctx;"])
            self.assign_run_params(prologue, header)
            prologue.call_function("ctx =", "T_push_fixture",
                                   [f"&{self.ident}_Node", f"&{fixture}"])
            prologue.append(map_members_initialization)
            self._add_fixture_node_and_remark(content, epilogue)
            align = True
        else:
            with content.function_block(
                    f"void T_case_body_{self.ident}( void )"):
                pass
            content.gap = False
            ret = ""
            name = "T_TEST_CASE_FIXTURE"
            params = [f"{self.ident}", f"&{fixture}"]
            prologue.add([
                f"{self.context} *ctx;",
                "",
                "ctx = T_fixture_context();",
            ] + map_members_initialization)
            align = False
        with content.function(ret, name, params, align=align):
            content.add(prologue)
            self._add_for_loops(content, transition_map, 0)
            if self._has_reps:
                content.call_function(None,
                                      f"{self.ident}_CheckRepresentatives",
                                      ["ctx"])
            content.add(epilogue)

    def _add_handler(self, content: CContent, conditions: str,
                     co_idx_to_enum: _IdxToX, action: str) -> None:
        # pylint: disable=too-many-locals
        for co_idx, condition in enumerate(self[conditions]):
            enum = co_idx_to_enum[co_idx]
            body = content.fragment()
            body.text_width -= len(body.tab)
            code = self.substitute_code(condition["test-prologue"])
            ctx_unused = _CTX.search(code) is None
            body.add(code)
            body.add("switch ( state ) {")
            with body.indent():
                for state_index, state in enumerate(condition["states"]):
                    body.add(f"case {enum[state_index + 1]}: {{")
                    with body.indent():
                        with body.comment_block():
                            body.wrap(self.substitute_text(state["text"]))
                        state_path = (f"/{conditions}[{co_idx}]"
                                      f"/states[{state_index}]")
                        if _get_representatives(state):
                            ctx_unused = False
                            body.gap = False
                            self._add_representatives(body, co_idx,
                                                      state_index, state,
                                                      state_path)
                        if state["test-code"] is not None:
                            code = self.substitute_code(
                                state["test-code"], f"{state_path}/test-code")
                            ctx_unused = ctx_unused and _CTX.search(
                                code) is None
                            if _get_representatives(state):
                                body.add(code)
                            else:
                                body.append(code)
                        body.append("break;")
                    body.add("}")
                body.add(f"case {enum[-1]}:")
                with body.indent():
                    body.append("break;")
            body.add("}")
            code = self.substitute_code(condition["test-epilogue"])
            ctx_unused = ctx_unused and _CTX.search(code) is None
            body.add(code)
            if ctx_unused:
                args = []
                params = [f"{enum[0]} state"]
            else:
                args = ["ctx"]
                params = [f"{self.context} *ctx", f"{enum[0]} state"]
            handler = f"{enum[0]}_{action}"
            self._args[handler] = args
            with content.function("static void", handler, params):
                content.append(body)

    def _add_representatives(self, content: CContent, co_idx: int,
                             state_index: int, state: dict[str, Any],
                             state_path: str) -> None:
        prefix = self._pre_co_idx_to_enum[co_idx][state_index + 1]
        content.add(f"switch ( {prefix}_GetRepresentative( ctx ) ) {{")
        with content.indent():
            for rep_index, representative in enumerate(
                    state["representatives"]):
                content.add(f"case {prefix}_{representative['name']}: {{")
                with content.indent():
                    content.append(
                        self.substitute_code(
                            representative["test-code"],
                            f"{state_path}/representatives[{rep_index}]"
                            "/test-code"))
                    content.append("break;")
                content.add("}")
        content.add("}")

    def add_test_case_action_description(self, _content: CContent) -> None:
        pass

    def add_header_body(self, content: CContent, header: dict[str,
                                                              Any]) -> None:
        _add_condition_enum(content, self._pre_co_idx_to_enum)
        _add_condition_enum(content, self._post_co_idx_to_enum)
        super().add_header_body(content, header)

    def generate(self, content: CContent, base_directory: str,
                 test_case_to_suites: _CaseToSuite,
                 options: OptionExpressions) -> None:
        self.add_test_case_description(content, test_case_to_suites)
        header = self["test-header"]
        if header:
            self.generate_header(base_directory, header, content.context)
        else:
            _add_condition_enum(content, self._pre_co_idx_to_enum)
            _add_condition_enum(content, self._post_co_idx_to_enum)
        transition_map = TransitionMap(self.item)
        if transition_map.has_pre_co_not_applicable():
            self._pci = "pci"
        transition_map.add_map_entry_type(content, self.ident)
        instance = self.add_context(content)
        self._add_pre_condition_descriptions(content)
        content.add(self.substitute_code(self["test-support"]))
        self._add_handler(content, "pre-conditions", self._pre_co_idx_to_enum,
                          "Prepare")
        self._add_handler(content, "post-conditions",
                          self._post_co_idx_to_enum, "Check")
        optional_code = "ctx->Map.in_action_loop = false;"
        setup = self.add_wrapped_method(content,
                                        "test-setup",
                                        "Setup",
                                        optional_code=optional_code)
        stop = self.add_wrapped_method(content,
                                       "test-stop",
                                       "Stop",
                                       optional_code=optional_code)
        teardown = self.add_wrapped_method(content,
                                           "test-teardown",
                                           "Teardown",
                                           optional_code=optional_code)
        self.add_function(content, "test-prepare", "Prepare")
        self.add_function(content, "test-action", "Action")
        self.add_function(content, "test-cleanup", "Cleanup")
        transition_map.add_map(content, self.ident, options)
        self._add_fixture_scope(content)
        content.add([
            f"static T_fixture {self.ident}_Fixture = {{",
            f"  .setup = {setup},", f"  .stop = {stop},",
            f"  .teardown = {teardown},", f"  .scope = {self.ident}_Scope,",
            f"  .initial_context = {instance}", "};"
        ])
        self._add_test_case(content, transition_map, header)
        content.add("/** @} */")

    def _skip_pre_condition(self, ctx: ItemGetValueContext) -> Any:
        """ Adds code to skip the current pre-condition state. """
        index = parse_attribute_path(ctx.path)[0].index
        assert index is not None
        self._pre_co_skip[index] = True
        return "ctx->Map.skip = true;"


class _RuntimeMeasurementRequestItem(_TestItem):
    """ A runtime measurement request item. """

    def __init__(self, item: Item, context: str):
        super().__init__(item)
        self._context = context


class _RuntimeMeasurementTestItem(_TestItem):
    """ A runtime measurement test item. """

    def add_test_case_action_description(self, _content: CContent) -> None:
        pass

    def add_default_context_members(self, content: CContent) -> None:
        content.add_description_block(
            "This member references the measure runtime context.", None)
        content.add("T_measure_runtime_context *context;")
        content.add_description_block(
            "This member provides the measure runtime request.", None)
        content.add("T_measure_runtime_request request;")
        content.add_description_block(
            "This member provides an optional measurement begin time point.",
            None)
        content.add("T_ticks begin;")
        content.add_description_block(
            "This member provides an optional measurement end time point.",
            None)
        content.add("T_ticks end;")

    def _add_requests(self, content: CContent,
                      options: OptionExpressions) -> CContent:
        requests = content.fragment()
        prepare = self.add_support_method(content, "test-prepare", "Prepare")
        cleanup = self.add_support_method(content, "test-cleanup", "Cleanup")
        for item in self.item.children("runtime-measurement-request"):
            req = _RuntimeMeasurementRequestItem(item, self.context)
            requests.add_blank_line()
            enabled_by = item["enabled-by"]
            use_enabled_by = not isinstance(enabled_by, bool) or not enabled_by
            if use_enabled_by:
                exp = enabled_by_to_exp(
                    enabled_by, OptionExpressionMapper(options, self.item))
                if_exp = f"#if {exp}"
                requests.add(if_exp)
                content.add(if_exp)
                content.gap = False
            with content.defgroup_block(item.ident, item.spec):
                content.add_brief_description(
                    "This group contains the runtime measurement request.")
                content.add("@{")
            self.add_support_method_call(requests, prepare)
            name = req.add_support_method(content, "test-prepare", "Prepare")
            req.add_support_method_call(requests, name)
            name = req.add_wrapped_method(content, "test-setup", "Setup")
            requests.append([
                f"ctx->request.name = \"{req.ident}\";",
                f"ctx->request.setup = {name};"
            ])
            name = req.add_wrapped_method(content, "test-body", "Body")
            requests.append([f"ctx->request.body = {name};"])
            extra_params = [
                "T_ticks *delta", "uint32_t tic", "uint32_t toc",
                "unsigned int retry"
            ]
            extra_args = ["delta", "tic", "toc", "retry"]
            name = req.add_wrapped_method(content,
                                          "test-teardown",
                                          "Teardown",
                                          ret="bool",
                                          extra_params=extra_params,
                                          extra_args=extra_args)
            requests.append([f"ctx->request.teardown = {name};"])
            requests.gap = False
            requests.call_function(None, "T_measure_runtime",
                                   ["ctx->context", "&ctx->request"])
            name = req.add_support_method(content, "test-cleanup", "Cleanup")
            req.add_support_method_call(requests, name)
            self.add_support_method_call(requests, cleanup)
            content.add("/** @} */")
            if use_enabled_by:
                requests.append("#endif")
                content.append("#endif")
        return requests

    def generate(self, content: CContent, base_directory: str,
                 test_case_to_suites: _CaseToSuite,
                 options: OptionExpressions) -> None:
        self.add_test_case_description(content, test_case_to_suites)
        instance = self.add_context(content)
        content.add(self.substitute_code(self["test-support"]))
        setup = f"{self.ident}_Setup_Context"
        with content.function("static void", setup, [f"{self.context} *ctx"]):
            content.add([
                "T_measure_runtime_config config;",
                "",
                "memset( &config, 0, sizeof( config ) );",
                f"config.sample_count = {self['params']['sample-count']};",
                "ctx->request.arg = ctx;",
                "ctx->request.flags = T_MEASURE_RUNTIME_REPORT_SAMPLES;",
                "ctx->context = T_measure_runtime_create( &config );",
                "T_assert_not_null( ctx->context );",
            ])
        setup = self.add_wrapped_method(content,
                                        "test-setup",
                                        "Setup",
                                        mandatory_code=f"{setup}( ctx );")
        stop = self.add_wrapped_method(content, "test-stop", "Stop")
        teardown = self.add_wrapped_method(content, "test-teardown",
                                           "Teardown")
        content.add([
            f"static T_fixture {self.ident}_Fixture = {{",
            f"  .setup = {setup},", f"  .stop = {stop},",
            f"  .teardown = {teardown},", "  .scope = NULL,",
            f"  .initial_context = {instance}", "};"
        ])
        requests = self._add_requests(content, options)
        with content.function_block(f"void T_case_body_{self.ident}( void )"):
            pass
        content.gap = False
        ret = ""
        name = "T_TEST_CASE_FIXTURE"
        params = [f"{self.ident}", f"&{self.ident}_Fixture"]
        with content.function(ret, name, params, align=False):
            content.add([
                f"{self.context} *ctx;",
                "",
                "ctx = T_fixture_context();",
            ])
            content.append(requests)
        content.add("/** @} */")


class _SourceFile:
    """ A test source file. """

    def __init__(self,
                 filename: str,
                 formatter: Optional[ClangFormatter] = None):
        self._file = filename
        self._test_suites: list[_TestItem] = []
        self._test_cases: list[_TestItem] = []
        self._base_directory: str | None = None
        self._formatter = formatter

    @property
    def test_suites(self) -> list[_TestItem]:
        """ Is the test suites of the source file. """
        return self._test_suites

    @property
    def test_cases(self) -> list[_TestItem]:
        """ Is the test cases of the source file. """
        return self._test_cases

    def set_base_directory(self, item: "_TestProgram",
                           base_directory_map: list[dict[str, str]]) -> None:
        """ Set the base directory of the source file. """
        base_directory = get_build_base_directory(item.item,
                                                  base_directory_map)
        assert (self._base_directory is None
                or self._base_directory == base_directory)
        self._base_directory = base_directory

    def add_fatal_error_test(self, item: Item) -> None:
        """ Add the fatal error test to the source file. """
        self._test_suites.append(_FatalErrorItem(item, self._formatter))

    def add_test_suite(self, item: Item) -> None:
        """ Add the test suite to the source file. """
        self._test_suites.append(_TestSuiteItem(item, self._formatter))

    def add_test_case(self, item: Item) -> None:
        """ Add the test case to the source file. """
        self._test_cases.append(_TestItem(item, self._formatter))

    def add_action_requirement_test(self, item: Item) -> None:
        """ Add the action requirement test to the source file. """
        self._test_cases.append(
            _ActionRequirementTestItem(item, self._formatter))

    def add_runtime_measurement_test(self, item: Item) -> None:
        """ Add the runtime measurement test to the source file. """
        self._test_cases.append(
            _RuntimeMeasurementTestItem(item, self._formatter))

    def generate(self, test_case_to_suites: _CaseToSuite,
                 context: ContentContext, options: OptionExpressions) -> None:
        """
        Generate the source file and the corresponding build specification.
        """
        base_directory = self._base_directory
        if base_directory is None:
            logging.error(
                "the source file '%s' is not a source file of "
                "an item of type 'build/test-program'", self._file)
            return
        content = CContent(context.for_work(self._file))
        includes: list[CInclude] = []
        local_includes: list[CInclude] = []
        for item in itertools.chain(self._test_suites, self._test_cases):
            includes.extend(map(CInclude, item.includes))
            local_includes.extend(map(CInclude, item.local_includes))
            content.register_license_and_copyrights_of_item(item.item)
        content.prepend_spdx_license_identifier()
        with content.file_block():
            _add_ingroup(content, self._test_suites)
            _add_ingroup(content, self._test_cases)
        content.add_copyrights_and_licenses()
        content.add_automatically_generated_warning()
        content.add_have_config()
        content.add_includes(includes)
        content.add_includes(local_includes, local=True)
        content.add_includes([CInclude("rtems/test.h")])
        for item in sorted(self._test_cases, key=lambda x: x.name):
            item.generate(content, base_directory, test_case_to_suites,
                          options)
        for item in sorted(self._test_suites, key=lambda x: x.name):
            item.generate(content, base_directory, test_case_to_suites,
                          options)
        content.write(os.path.join(base_directory, self._file),
                      formatter=self._formatter)


def _gather_build_source_files(item: Item, files: list[str]):
    for parent in item.parents("build-dependency"):
        _gather_build_source_files(parent, files)
    files.extend(item.data.get("source", []))


class _TestProgram:
    """ A test program. """

    def __init__(self, item: Item):
        self._item = item
        self._source_files: list[_SourceFile] = []
        self._build_source_files: list[str] = []
        _gather_build_source_files(item, self._build_source_files)

    @property
    def item(self) -> Item:
        """ Is the item of the test program. """
        return self._item

    @property
    def source_files(self) -> list[_SourceFile]:
        """ Is the source files of the test program. """
        return self._source_files

    def add_source_files(self, source_files: "_SourceFiles",
                         base_directory_map: list[dict[str, str]]) -> None:
        """
        Add the source files of the test program which are present in the
        source file map.
        """
        for filename in self._build_source_files:
            source_file = source_files.get(filename)
            if source_file is not None:
                source_file.set_base_directory(self, base_directory_map)
                self._source_files.append(source_file)


class _SourceFiles:
    """ The test source files gathered from the specification. """

    def __init__(self, formatter: Optional[ClangFormatter] = None):
        self._formatter = formatter
        self._source_files: dict[str, _SourceFile] = {}

    def __getitem__(self, filename: str) -> _SourceFile:
        return self._source_files[filename]

    def get(self, filename: str) -> Optional[_SourceFile]:
        """ Return the source file of the file name or None. """
        return self._source_files.get(filename, None)

    def get_or_create(self, filename: str) -> _SourceFile:
        """ Return the source file, create it if it does not exist. """
        return self._source_files.setdefault(
            filename, _SourceFile(filename, self._formatter))

    def values(self) -> Iterable[_SourceFile]:
        """ Return the source files. """
        return self._source_files.values()


def _gather_action_requirement_test(
        item: Item, source_files: _SourceFiles,
        _test_programs: list[_TestProgram]) -> None:
    src = source_files.get_or_create(item["test-target"])
    src.add_action_requirement_test(item)


def _gather_fatal_error_test(item: Item, source_files: _SourceFiles,
                             _test_programs: list[_TestProgram]) -> None:
    src = source_files.get_or_create(item["test-target"])
    src.add_fatal_error_test(item)


def _gather_runtime_measurement_test(
        item: Item, source_files: _SourceFiles,
        _test_programs: list[_TestProgram]) -> None:
    src = source_files.get_or_create(item["test-target"])
    src.add_runtime_measurement_test(item)


def _gather_test_case(item: Item, source_files: _SourceFiles,
                      _test_programs: list[_TestProgram]) -> None:
    src = source_files.get_or_create(item["test-target"])
    src.add_test_case(item)


def _gather_test_program(item: Item, _source_files: _SourceFiles,
                         test_programs: list[_TestProgram]) -> None:
    test_programs.append(_TestProgram(item))


def _gather_test_suite(item: Item, source_files: _SourceFiles,
                       _test_programs: list[_TestProgram]) -> None:
    src = source_files.get_or_create(item["test-target"])
    src.add_test_suite(item)


def _gather_default(_item: Item, _source_files: _SourceFiles,
                    _test_programs: list[_TestProgram]) -> None:
    pass


_GATHER = {
    "build/test-program": _gather_test_program,
    "memory-benchmark": _gather_test_suite,
    "requirement/functional/action": _gather_action_requirement_test,
    "requirement/functional/fatal-error": _gather_fatal_error_test,
    "runtime-measurement-test": _gather_runtime_measurement_test,
    "test-case": _gather_test_case,
    "test-suite": _gather_test_suite
}

# The items of these types provide the target file of a test source file.  The
# build/test-program items provide no target file, they contribute the base
# directory and the source files of a test program.
_TEST_TARGET_TYPES = tuple(type_name for type_name in _GATHER
                           if type_name != "build/test-program")


def _is_gathered(item: Item) -> bool:
    """
    Return true, if the item contributes to a test source file, otherwise
    false.

    A disabled item contributes nothing, in particular its target file is no
    source file known to generate_validation().
    """
    enabled_by = item["enabled-by"]
    return not (isinstance(enabled_by, bool) and not enabled_by)


def get_affected_targets(item_cache: ItemCache, uids: set[str]) -> set[str]:
    """
    Get the target files of the test source files which are affected by the
    items specified by the UIDs.

    Args:
        item_cache: The item cache containing the validation test suites and
            test cases.
        uids: The UIDs of the items which changed.
    """
    targets: set[str] = set()
    affected: set[str] = set()
    for type_name in _TEST_TARGET_TYPES:
        for item in item_cache.items_by_type.get(type_name, []):
            if not _is_gathered(item):
                continue
            target = item["test-target"]
            targets.add(target)
            if target not in affected and is_export_affected(item, uids):
                affected.add(target)
    for item in item_cache.items_by_type.get("build/test-program", []):
        if not _is_gathered(item) or not is_export_affected(item, uids):
            continue
        # The base directory and the source files of the test program
        # determine where the test source files are written to.
        files: list[str] = []
        _gather_build_source_files(item, files)
        affected.update(file for file in files if file in targets)
    return affected


def _gather(
    item_cache: ItemCache,
    base_directory_map: list[dict[str, str]],
    formatter: Optional[ClangFormatter] = None
) -> tuple[_SourceFiles, _CaseToSuite]:
    source_files = _SourceFiles(formatter)
    test_programs: list[_TestProgram] = []
    for item in item_cache.values():
        if not _is_gathered(item):
            continue
        _GATHER.get(item.type, _gather_default)(item, source_files,
                                                test_programs)

    test_case_to_suites: _CaseToSuite = {}
    for test_program in test_programs:
        test_program.add_source_files(source_files, base_directory_map)
        test_suites: list[_TestItem] = []
        for source_file in test_program.source_files:
            test_suites.extend(source_file.test_suites)
        for source_file in test_program.source_files:
            for test_case in source_file.test_cases:
                test_case_to_suites.setdefault(test_case.uid,
                                               []).extend(test_suites)

    return source_files, test_case_to_suites


def generate_validation(config: dict,
                        item_cache: ItemCache,
                        context: ContentContext,
                        targets: Optional[list[str]] = None,
                        formatter: Optional[ClangFormatter] = None) -> None:
    """
    Generate source files and build specification items for validation test
    suites and test cases according to the configuration.

    Args:
        config: The validation task.
        item_cache: The item cache containing the validation test suites and
            test cases.
        context: The content context of the task.
        targets: The optional target files to generate.
        formatter: The optional formatter used to format the source files.
    """
    source_files, test_case_to_suites = _gather(item_cache,
                                                config["base-directory-map"],
                                                formatter)
    options = OptionExpressions(config["option-expressions"])

    if not targets:
        for src in source_files.values():
            src.generate(test_case_to_suites, context, options)
    else:
        for target in targets:
            source_files[target].generate(test_case_to_suites, context,
                                          options)


def augment_with_test_case_links(item_cache: ItemCache) -> None:
    """
    Augment the test case items with links to the associated test suites and
    vice versa.
    """
    _, test_case_to_suites = _gather(item_cache, [])
    for test_case_uid, test_suites in test_case_to_suites.items():
        child = item_cache[test_case_uid]
        for test_suite in test_suites:
            parent = item_cache[test_suite.item.uid]
            data = {"role": "test-case", "uid": parent.uid}
            create_unique_link(child, parent, data)
