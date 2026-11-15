# SPDX-License-Identifier: BSD-2-Clause
""" Tests for the validation module. """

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

import os
import pytest

from specitems import EmptyItemCache, Item, ItemCache, item_is_enabled

from specware import (augment_with_test_case_links, CContent,
                      generate_validation, get_affected_targets,
                      SpecWareTypeProvider, TransitionMap)
from specware.contentc import OptionExpressions
from specware.validation import _ActionRequirementTestItem

from .conftest import code_context, OPTION_EXPRESSIONS
from .util import create_item_cache, get_and_clear_log


def test_validation_option_expressions(tmpdir):
    base_directory = os.path.join(tmpdir, "base")
    validation_config = {
        "option-expressions": [{
            "pattern": "BOOM",
            "expression": "defined(${.:/option-name})"
        }, {
            "pattern": "[A-Z_]+",
            "expression": "${.:/option-name}"
        }],
        "base-directory-map": [{
            "source":
            os.path.normpath(
                os.path.join(os.path.dirname(__file__), "spec-validation")),
            "target":
            base_directory
        }]
    }
    item_cache = create_item_cache(tmpdir, "spec-validation")
    augment_with_test_case_links(item_cache)
    generate_validation(validation_config, item_cache, code_context())
    with open(os.path.join(base_directory, "action2.c"), "r") as src:
        assert "\n#if defined(BOOM)\n" in src.read()
    with open(os.path.join(base_directory, "tc34.c"), "r") as src:
        tc34 = src.read()
    assert "\n#if FOOBAR\n" in tc34
    assert "\n  #if FOOBAR\n" in tc34
    validation_config["option-expressions"] = []
    with pytest.raises(ValueError,
                       match="no option expression of the task "
                       "matches the option"):
        generate_validation(validation_config, item_cache, code_context())


def test_validation(tmpdir):
    base_directory = os.path.join(tmpdir, "base")
    validation_config = {
        "option-expressions":
        OPTION_EXPRESSIONS,
        "base-directory-map": [{
            "source": "/does/not/exist",
            "target": "?"
        }, {
            "source":
            os.path.normpath(
                os.path.join(os.path.dirname(__file__), "spec-validation")),
            "target":
            base_directory
        }]
    }

    generate_validation(validation_config, EmptyItemCache(), code_context())

    item_cache = create_item_cache(tmpdir, "spec-validation")
    augment_with_test_case_links(item_cache)

    transition_map = TransitionMap(item_cache["/directive"])
    assert len(transition_map) == 36
    assert transition_map.pre_co_idx_to_co_name(0) == "Name"
    assert transition_map.post_co_idx_st_idx_to_st_name(0, 0) == "Ok"
    assert transition_map.post_co_idx_to_co_name(0) == "Status"
    assert len(list(transition_map.get_variants([]))) == 36
    assert len(list(transition_map.get_variants(["RTEMS_MULTIPROCESSING"
                                                 ]))) == 36
    assert len(list(transition_map.get_post_conditions([]))) == 4
    assert len(
        list(transition_map.get_post_conditions(["RTEMS_MULTIPROCESSING"
                                                 ]))) == 5
    transition_map = TransitionMap(item_cache["/action2"])
    assert transition_map.skip_idx_to_name(2) == "SkipReason"
    assert len(list(transition_map.get_post_conditions(["BOOM"]))) == 6
    assert not transition_map.has_duplicate()
    transition_map = TransitionMap(item_cache["/action3"])
    assert len(list(transition_map.get_post_conditions(["RTEMS_SMP"]))) == 9
    assert not transition_map.has_duplicate()

    generate_validation(validation_config, item_cache, code_context())
    generate_validation(validation_config, item_cache, code_context(),
                        ["fet.c", "ts.c"])

    with open(os.path.join(base_directory, "fet.c"), "r") as src:
        content = """/* SPDX-License-Identifier: BSD-2-Clause */

/**
 * @file
 *
 * @ingroup Fet
 */

/*
 * Copyright (C) 2024 embedded brains GmbH & Co. KG
 *
 * Redistribution and use in source and binary forms, with or without
 * modification, are permitted provided that the following conditions
 * are met:
 * 1. Redistributions of source code must retain the above copyright
 *    notice, this list of conditions and the following disclaimer.
 * 2. Redistributions in binary form must reproduce the above copyright
 *    notice, this list of conditions and the following disclaimer in the
 *    documentation and/or other materials provided with the distribution.
 *
 * THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
 * AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
 * IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
 * ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE
 * LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR
 * CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
 * SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
 * INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
 * CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
 * ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
 * POSSIBILITY OF SUCH DAMAGE.
 */

/*
 * This file was automatically generated.  Do not edit it.
 */

#ifdef HAVE_CONFIG_H
#include "config.h"
#endif

#include <fet.h>
#include <rtems.h>
#include <rtems/bspIo.h>
#include <rtems/sysinit.h>
#include <rtems/test-info.h>
#include <rtems/testopts.h>
#include <rtems/score/atomic.h>

#include "fet-local.h"
#include "tx-support.h"

#include <rtems/test.h>

/**
 * @defgroup Fet spec:/fet
 *
 * @ingroup RTEMSTestSuites
 *
 * @brief The FET brief description.
 *
 * The FET description.
 *
 * @{
 */

static void FatalErrorTestCase(
  rtems_fatal_source source,
  rtems_fatal_code   code
)
{
  /* FET - Fet */
}

/* FET support */

static rtems_fatal_source fatal_error_test_source;

static rtems_fatal_code fatal_error_test_code;

T_TEST_CASE(Fet)
{
  FatalErrorTestCase( fatal_error_test_source, fatal_error_test_code );
}

const char rtems_test_name[] = "Fet";

static char fatal_error_test_buffer[ 512 ];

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

/** @} */
"""
        assert content == src.read()
    with open(os.path.join(base_directory, "ts.c"), "r") as src:
        content = """/* SPDX-License-Identifier: BSD-2-Clause */

/**
 * @file
 *
 * @ingroup Ts
 */

/*
 * Copyright (C) 2020 embedded brains GmbH & Co. KG
 *
 * Redistribution and use in source and binary forms, with or without
 * modification, are permitted provided that the following conditions
 * are met:
 * 1. Redistributions of source code must retain the above copyright
 *    notice, this list of conditions and the following disclaimer.
 * 2. Redistributions in binary form must reproduce the above copyright
 *    notice, this list of conditions and the following disclaimer in the
 *    documentation and/or other materials provided with the distribution.
 *
 * THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
 * AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
 * IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
 * ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE
 * LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR
 * CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
 * SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
 * INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
 * CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
 * ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
 * POSSIBILITY OF SUCH DAMAGE.
 */

/*
 * This file was automatically generated.  Do not edit it.
 */

#ifdef HAVE_CONFIG_H
#include "config.h"
#endif

#include <blue.h>

#include "green.h"

#include <rtems/test.h>

/**
 * @defgroup Ts spec:/ts
 *
 * @ingroup RTEMSTestSuites
 *
 * @brief The Blue Green brief description.
 *
 * The Blue Green description.
 *
 * @{
 */

/* Blue green code for Ts */

/** @} */
"""
        assert content == src.read()
    with open(os.path.join(base_directory, "tc12.c"), "r") as src:
        content = """/* SPDX-License-Identifier: BSD-2-Clause */

/**
 * @file
 *
 * @ingroup Directive
 * @ingroup Tc
 * @ingroup Tc2
 */

/*
 * Copyright (C) 2020 embedded brains GmbH & Co. KG
 *
 * Redistribution and use in source and binary forms, with or without
 * modification, are permitted provided that the following conditions
 * are met:
 * 1. Redistributions of source code must retain the above copyright
 *    notice, this list of conditions and the following disclaimer.
 * 2. Redistributions in binary form must reproduce the above copyright
 *    notice, this list of conditions and the following disclaimer in the
 *    documentation and/or other materials provided with the distribution.
 *
 * THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
 * AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
 * IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
 * ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE
 * LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR
 * CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
 * SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
 * INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
 * CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
 * ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
 * POSSIBILITY OF SUCH DAMAGE.
 */

/*
 * This file was automatically generated.  Do not edit it.
 */

#ifdef HAVE_CONFIG_H
#include "config.h"
#endif

#include <a.h>
#include <b.h>
#include <rtems.h>

#include "x.h"
#include "y.h"

#include <rtems/test.h>

/**
 * @defgroup Directive spec:/directive
 *
 * @ingroup Ts
 *
 * @brief Test rtems_task_ident() brief description.
 *
 * Test rtems_task_ident() description.
 *
 * @{
 */

typedef enum {
  Directive_Pre_Name_Invalid,
  Directive_Pre_Name_Self,
  Directive_Pre_Name_Valid,
  Directive_Pre_Name_NA
} Directive_Pre_Name;

typedef enum {
  Directive_Pre_Node_Local,
  Directive_Pre_Node_Remote,
  Directive_Pre_Node_Invalid,
  Directive_Pre_Node_SearchAll,
  Directive_Pre_Node_SearchOther,
  Directive_Pre_Node_SearchLocal,
  Directive_Pre_Node_NA
} Directive_Pre_Node;

typedef enum {
  Directive_Pre_Id_NullPtr,
  Directive_Pre_Id_Valid,
  Directive_Pre_Id_NA
} Directive_Pre_Id;

typedef enum {
  Directive_Post_Status_Ok,
  Directive_Post_Status_InvAddr,
  Directive_Post_Status_InvName,
  Directive_Post_Status_InvNode,
  Directive_Post_Status_InvId,
  Directive_Post_Status_NA
} Directive_Post_Status;

typedef enum {
  Directive_Post_Id_Nop,
  Directive_Post_Id_NullPtr,
  Directive_Post_Id_Self,
  Directive_Post_Id_LocalTask,
  Directive_Post_Id_RemoteTask,
  Directive_Post_Id_NA
} Directive_Post_Id;

typedef struct {
  uint16_t Skip : 1;
  uint16_t Pre_Name_NA : 1;
  uint16_t Pre_Node_NA : 1;
  uint16_t Pre_Id_NA : 1;
  uint16_t Post_Status : 3;
  uint16_t Post_Id : 3;
} Directive_Entry;

/**
 * @brief Test context for spec:/directive test case.
 */
typedef struct {
  /**
   * @brief Brief context member description.
   *
   * Context member description.
   */
  rtems_status_code status;

  rtems_name name;

  uint32_t node;

  rtems_id *id;

  rtems_id id_value;

  rtems_id id_local_task;

  rtems_id id_remote_task;

  struct {
    /**
     * @brief This member defines the pre-condition indices for the next
     *   action.
     */
    size_t pci[ 3 ];

    /**
     * @brief This member defines the pre-condition states for the next action.
     */
    size_t pcs[ 3 ];

    /**
     * @brief If this member is true, then the test action loop is executed.
     */
    bool in_action_loop;

    /**
     * @brief This member contains the next transition map index.
     */
    size_t index;

    /**
     * @brief This member contains the current transition map entry.
     */
    Directive_Entry entry;

    /**
     * @brief If this member is true, then the current transition variant
     *   should be skipped.
     */
    bool skip;
  } Map;
} Directive_Context;

static Directive_Context
  Directive_Instance;

static const char * const Directive_PreDesc_Name[] = {
  "Invalid",
  "Self",
  "Valid",
  "NA"
};

static const char * const Directive_PreDesc_Node[] = {
  "Local",
  "Remote",
  "Invalid",
  "SearchAll",
  "SearchOther",
  "SearchLocal",
  "NA"
};

static const char * const Directive_PreDesc_Id[] = {
  "NullPtr",
  "Valid",
  "NA"
};

static const char * const * const Directive_PreDesc[] = {
  Directive_PreDesc_Name,
  Directive_PreDesc_Node,
  Directive_PreDesc_Id,
  NULL
};

/* Test rtems_task_ident() support */

static void Directive_Pre_Name_Prepare(
  Directive_Context *ctx,
  Directive_Pre_Name state
)
{
  /* Prologue */

  switch ( state ) {
    case Directive_Pre_Name_Invalid: {
      /*
       * The name parameter shall not equal to a name of an active Classic API
       * task object and not equal to RTEMS_SELF.
       */
      ctx->name = 1;
      break;
    }

    case Directive_Pre_Name_Self: {
      /*
       * The name parameter shall be RTEMS_SELF.
       */
      ctx->name = RTEMS_SELF;
      break;
    }

    case Directive_Pre_Name_Valid: {
      /*
       * The name parameter shall equal to a name of an active Classic API task
       * object.
       */
      ctx->name = rtems_build_name( 'T', 'A', 'S', 'K' );
      break;
    }

    case Directive_Pre_Name_NA:
      break;
  }

  /* Epilogue */
}

static void Directive_Pre_Node_Prepare(
  Directive_Context *ctx,
  Directive_Pre_Node state
)
{
  switch ( state ) {
    case Directive_Pre_Node_Local: {
      /*
       * The node parameter shall be the local node number.
       */
      ctx->node = 1;
      break;
    }

    case Directive_Pre_Node_Remote: {
      /*
       * The node parameter shall be a remote node number.
       */
      ctx->node = 2;
      break;
    }

    case Directive_Pre_Node_Invalid: {
      /*
       * The node parameter shall be an invalid node number.
       */
      ctx->node = 256;
      break;
    }

    case Directive_Pre_Node_SearchAll: {
      /*
       * The node parameter shall be RTEMS_SEARCH_ALL_NODES.
       */
      ctx->node = RTEMS_SEARCH_ALL_NODES;
      break;
    }

    case Directive_Pre_Node_SearchOther: {
      /*
       * The node parameter shall be RTEMS_SEARCH_OTHER_NODES.
       */
      ctx->node = RTEMS_SEARCH_OTHER_NODES;
      break;
    }

    case Directive_Pre_Node_SearchLocal: {
      /*
       * The node parameter shall be RTEMS_SEARCH_LOCAL_NODE.
       */
      ctx->node = RTEMS_SEARCH_LOCAL_NODE;
      break;
    }

    case Directive_Pre_Node_NA:
      break;
  }
}

static void Directive_Pre_Id_Prepare(
  Directive_Context *ctx,
  Directive_Pre_Id   state
)
{
  switch ( state ) {
    case Directive_Pre_Id_NullPtr: {
      /*
       * The id parameter shall be NULL.
       */
      ctx->id = NULL;
      break;
    }

    case Directive_Pre_Id_Valid: {
      /*
       * The id parameter shall point to an object identifier.
       */
      ctx->id_value = 0xffffffff;
      ctx->id = &ctx->id_value;
      break;
    }

    case Directive_Pre_Id_NA:
      break;
  }
}

static void Directive_Post_Status_Check(
  Directive_Context    *ctx,
  Directive_Post_Status state
)
{
  switch ( state ) {
    case Directive_Post_Status_Ok: {
      /*
       * The status shall be RTEMS_SUCCESSFUL.
       */
      T_rsc(ctx->status, RTEMS_SUCCESSFUL);
      break;
    }

    case Directive_Post_Status_InvAddr: {
      /*
       * The status shall be RTEMS_INVALID_ADDRESS.
       */
      T_rsc(ctx->status, RTEMS_INVALID_ADDRESS);
      break;
    }

    case Directive_Post_Status_InvName: {
      /*
       * The status shall be RTEMS_INVALID_NAME.
       */
      T_rsc(ctx->status, RTEMS_INVALID_NAME);
      break;
    }

    case Directive_Post_Status_InvNode: {
      /*
       * The status shall be RTEMS_INVALID_NODE.
       */
      T_rsc(ctx->status, RTEMS_INVALID_NODE);
      break;
    }

    case Directive_Post_Status_InvId: {
      /*
       * The status shall be RTEMS_INVALID_ID.
       */
      T_rsc(ctx->status, RTEMS_INVALID_ID);
      break;
    }

    case Directive_Post_Status_NA:
      break;
  }
}

static void Directive_Post_Id_Check(
  Directive_Context *ctx,
  Directive_Post_Id  state
)
{
  switch ( state ) {
    case Directive_Post_Id_Nop: {
      /*
       * The value of the object identifier referenced by the id parameter
       * shall be the value before the call to rtems_task_ident().
       */
      T_eq_ptr(ctx->id, &ctx->id_value);
      T_eq_u32(ctx->id_value, 0xffffffff);
      break;
    }

    case Directive_Post_Id_NullPtr: {
      /*
       * The id parameter shall be NULL.
       */
      T_null(ctx->id)
      break;
    }

    case Directive_Post_Id_Self: {
      /*
       * The value of the object identifier referenced by the id parameter
       * shall be the identifier of the executing thread.
       */
      T_eq_ptr(ctx->id, &ctx->id_value);
      T_eq_u32(ctx->id_value, rtems_task_self());
      break;
    }

    case Directive_Post_Id_LocalTask: {
      /*
       * The value of the object identifier referenced by the id parameter
       * shall be the identifier of a local task with a name equal to the name
       * parameter.  If more than one local task with such a name exists, then
       * it shall be the identifier of the task with the lowest object index.
       */
      T_eq_ptr(ctx->id, &ctx->id_value);
      T_eq_u32(ctx->id_value, ctx->id_local_task);
      break;
    }

    case Directive_Post_Id_RemoteTask: {
      /*
       * The value of the object identifier referenced by the id parameter
       * shall be the identifier of a remote task on a eligible node defined by
       * the node parameter with a name equal to the name parameter.  If more
       * than one task with such a name exists on the same node, then it shall
       * be the identifier of the task with the lowest object index.  If more
       * than one task with such a name exists on different eligible nodes,
       * then it shall be the identifier of the task with the lowest node
       * index.
       */
      T_eq_ptr(ctx->id, &ctx->id_value);
      T_eq_u32(ctx->id_value, ctx->id_remote_task);
      break;
    }

    case Directive_Post_Id_NA:
      break;
  }
}

/**
 * @brief Setup brief description.
 *
 * Setup description.
 */
static void Directive_Setup( Directive_Context *ctx )
{
  rtems_status_code sc;

  sc = rtems_task_create(
    rtems_build_name( 'T', 'A', 'S', 'K' ),
    1,
    RTEMS_MINIMUM_STACK_SIZE,
    RTEMS_DEFAULT_MODES,
    RTEMS_DEFAULT_ATTRIBUTES,
    &ctx->id_local_task
  );
  T_assert_rsc_success( sc );
}

static void Directive_Setup_Wrap( void *arg )
{
  Directive_Context *ctx;

  ctx = arg;
  ctx->Map.in_action_loop = false;
  Directive_Setup( ctx );
}

static void Directive_Teardown( Directive_Context *ctx )
{
  rtems_status_code sc;

  if ( ctx->id_local_task != 0 ) {
    sc = rtems_task_delete( ctx->id_local_task );
    T_rsc_success( sc );
  }
}

static void Directive_Teardown_Wrap( void *arg )
{
  Directive_Context *ctx;

  ctx = arg;
  ctx->Map.in_action_loop = false;
  Directive_Teardown( ctx );
}

static void Directive_Action( Directive_Context *ctx )
{
  ctx->status = rtems_task_ident( ctx->name, ctx->node, ctx->id );
}

/* clang-format off */

static const Directive_Entry
Directive_Entries[] = {
  { 1, 0, 0, 0, Directive_Post_Status_NA, Directive_Post_Id_NA },
  { 0, 0, 0, 0, Directive_Post_Status_InvName, Directive_Post_Id_Nop },
  { 0, 0, 0, 0, Directive_Post_Status_Ok, Directive_Post_Id_Self },
  { 0, 0, 1, 0, Directive_Post_Status_InvAddr, Directive_Post_Id_NullPtr },
  { 0, 0, 0, 0, Directive_Post_Status_Ok, Directive_Post_Id_LocalTask },
#if defined(RTEMS_MULTIPROCESSING)
  { 0, 0, 0, 0, Directive_Post_Status_Ok, Directive_Post_Id_RemoteTask }
#else
  { 0, 0, 0, 0, Directive_Post_Status_InvName, Directive_Post_Id_Nop }
#endif
};

static const uint8_t
Directive_Map[] = {
  3, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 3, 2, 0, 2, 0, 2, 0, 2, 0, 2, 0, 2, 3, 4,
  0, 5, 0, 1, 0, 4, 0, 5, 0, 4
};

/* clang-format on */

static size_t Directive_Scope( void *arg, char *buf, size_t n )
{
  Directive_Context *ctx;

  ctx = arg;

  if ( ctx->Map.in_action_loop ) {
    return T_get_scope( Directive_PreDesc, buf, n, ctx->Map.pcs );
  }

  return 0;
}

static T_fixture Directive_Fixture = {
  .setup = Directive_Setup_Wrap,
  .stop = NULL,
  .teardown = Directive_Teardown_Wrap,
  .scope = Directive_Scope,
  .initial_context = &Directive_Instance
};

static inline Directive_Entry Directive_PopEntry( Directive_Context *ctx )
{
  size_t index;

  index = ctx->Map.index;
  ctx->Map.index = index + 1;
  return Directive_Entries[
    Directive_Map[ index ]
  ];
}

static void Directive_SetPreConditionStates( Directive_Context *ctx )
{
  ctx->Map.pcs[ 0 ] = ctx->Map.pci[ 0 ];

  if ( ctx->Map.entry.Pre_Node_NA ) {
    ctx->Map.pcs[ 1 ] = Directive_Pre_Node_NA;
  } else {
    ctx->Map.pcs[ 1 ] = ctx->Map.pci[ 1 ];
  }

  ctx->Map.pcs[ 2 ] = ctx->Map.pci[ 2 ];
}

static void Directive_TestVariant( Directive_Context *ctx )
{
  Directive_Pre_Name_Prepare( ctx, ctx->Map.pcs[ 0 ] );
  Directive_Pre_Node_Prepare( ctx, ctx->Map.pcs[ 1 ] );
  Directive_Pre_Id_Prepare( ctx, ctx->Map.pcs[ 2 ] );
  Directive_Action( ctx );
  Directive_Post_Status_Check( ctx, ctx->Map.entry.Post_Status );
  Directive_Post_Id_Check( ctx, ctx->Map.entry.Post_Id );
}

/**
 * @fn void T_case_body_Directive( void )
 */
T_TEST_CASE_FIXTURE( Directive, &Directive_Fixture )
{
  Directive_Context *ctx;

  ctx = T_fixture_context();
  ctx->Map.in_action_loop = true;
  ctx->Map.index = 0;

  for (
    ctx->Map.pci[ 0 ] = Directive_Pre_Name_Invalid;
    ctx->Map.pci[ 0 ] < Directive_Pre_Name_NA;
    ++ctx->Map.pci[ 0 ]
  ) {
    for (
      ctx->Map.pci[ 1 ] = Directive_Pre_Node_Local;
      ctx->Map.pci[ 1 ] < Directive_Pre_Node_NA;
      ++ctx->Map.pci[ 1 ]
    ) {
      for (
        ctx->Map.pci[ 2 ] = Directive_Pre_Id_NullPtr;
        ctx->Map.pci[ 2 ] < Directive_Pre_Id_NA;
        ++ctx->Map.pci[ 2 ]
      ) {
        ctx->Map.entry = Directive_PopEntry( ctx );

        if ( ctx->Map.entry.Skip ) {
          continue;
        }

        Directive_SetPreConditionStates( ctx );
        Directive_TestVariant( ctx );
      }
    }
  }
}

/** @} */

/**
 * @defgroup Tc spec:/tc
 *
 * @ingroup Ts
 *
 * @brief Test case brief description.
 *
 * Test case description. Is contained in spec:/ts.
 *
 * This test case performs the following actions:
 *
 * - Test case action 0 description.
 *
 *   - Test case action 0 check 0 description.
 *
 *   - Test case action 0 check 1 description.
 *
 * - Test case action 1 description.
 *
 *   - Test case action 1 check 0 description.
 *
 *   - Test case action 1 check 1 description.
 *
 * @{
 */

/* Test case support code */

/**
 * @brief Test case action 0 description.
 */
static void Tc_Action_0( void )
{
  /* Test case action 0 code */

  /*
   * Test case action 0 check 0 description.
   */
  /* Test case action 0 check 0 code: Accounts for 123 test plan steps */

  /*
   * Test case action 0 check 1 description.
   */
  /* Test case action 0 check 1 code; step 123 */
}

/**
 * @brief Test case action 1 description.
 */
static void Tc_Action_1( void )
{
  /* Test case action 1 code */

  /*
   * Test case action 1 check 0 description.
   */
  /* Test case action 1 check 0 code; step 124 */

  /*
   * Test case action 1 check 1 description.
   */
  /* Test case action 1 check 1 code */
}

/**
 * @fn void T_case_body_Tc( void )
 */
T_TEST_CASE( Tc )
{
  T_plan( 125 );

  Tc_Action_0();
  Tc_Action_1();
}

/** @} */

/**
 * @defgroup Tc2 spec:/tc2
 *
 * @ingroup Ts
 *
 * @brief Test case 2 brief description.
 *
 * Test case 2 description.
 *
 * This test case performs the following actions:
 *
 * - Test case 2 action 0 description.
 *
 *   - Test case 2 action 0 check 0 description.
 *
 *   - Test case 2 action 0 check 1 description.
 *
 * - Test case 2 action 1 description.
 *
 * - Test case 2 action 2 description.
 *
 *   - Test case 2 action 2 check 0 description.
 *
 * @{
 */

/**
 * @brief Test context for spec:/tc2 test case.
 */
typedef struct {
  /**
   * @brief Context member brief.
   *
   * Context member description.
   */
  int member;
} Tc2_Context;

static Tc2_Context
  Tc2_Instance;

/**
 * @brief Setup brief.
 *
 * Setup description.
 */
static void Tc2_Setup( void )
{
  /* Setup code */
}

static void Tc2_Setup_Wrap( void *arg )
{
  (void) arg;
  Tc2_Setup();
}

static T_fixture Tc2_Fixture = {
  .setup = Tc2_Setup_Wrap,
  .stop = NULL,
  .teardown = NULL,
  .scope = NULL,
  .initial_context = &Tc2_Instance
};

/**
 * @brief Test case 2 action 0 description.
 */
static void Tc2_Action_0( void )
{
  /* Test case 2 action 0 code */

  /*
   * Test case 2 action 0 check 0 description.
   */
  /* Test case 2 action 0 check 0 code */

  /*
   * Test case 2 action 0 check 1 description.
   */
  /* Test case 2 action 0 check 1 code */
}

/**
 * @brief Test case 2 action 1 description.
 */
static void Tc2_Action_1( Tc2_Context *ctx )
{
  /* Test case 2 action 1 code with ctx */
}

/**
 * @brief Test case 2 action 2 description.
 */
static void Tc2_Action_2( Tc2_Context *ctx )
{
  /* Test case 2 action 2 code */

  /*
   * Test case 2 action 2 check 0 description.
   */
  /* Test case 2 action 2 check 0 code with ctx */
}

/**
 * @fn void T_case_body_Tc2( void )
 */
T_TEST_CASE_FIXTURE( Tc2, &Tc2_Fixture )
{
  Tc2_Context *ctx;

  ctx = T_fixture_context();

  Tc2_Action_0();
  Tc2_Action_1( ctx );
  Tc2_Action_2( ctx );
}

/** @} */
"""
        assert content == src.read()
    with open(os.path.join(base_directory, "tc34.c"), "r") as src:
        content = """/* SPDX-License-Identifier: BSD-2-Clause */

/**
 * @file
 *
 * @ingroup Rtm
 * @ingroup Tc10
 * @ingroup Tc3
 * @ingroup Tc4
 * @ingroup Tc5
 * @ingroup Tc6
 * @ingroup Tc7
 * @ingroup Tc8
 * @ingroup Tc9
 */

/*
 * Copyright (C) 2020, 2025 embedded brains GmbH & Co. KG
 *
 * Redistribution and use in source and binary forms, with or without
 * modification, are permitted provided that the following conditions
 * are met:
 * 1. Redistributions of source code must retain the above copyright
 *    notice, this list of conditions and the following disclaimer.
 * 2. Redistributions in binary form must reproduce the above copyright
 *    notice, this list of conditions and the following disclaimer in the
 *    documentation and/or other materials provided with the distribution.
 *
 * THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
 * AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
 * IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
 * ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE
 * LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR
 * CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
 * SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
 * INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
 * CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
 * ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
 * POSSIBILITY OF SUCH DAMAGE.
 */

/*
 * This file was automatically generated.  Do not edit it.
 */

#ifdef HAVE_CONFIG_H
#include "config.h"
#endif

#include <c.h>
#include <u.h>

#include "v.h"
#include "z.h"

#include <rtems/test.h>

/**
 * @defgroup Rtm spec:/rtm
 *
 * @ingroup Ts
 *
 * @brief Test brief.
 *
 * Test description.
 *
 * @{
 */

/* Context support code */

/**
 * @brief Test context for spec:/rtm test case.
 */
typedef struct {
  /**
   * @brief Context member brief.
   *
   * Context member description.
   */
  int member;

  /**
   * @brief This member references the measure runtime context.
   */
  T_measure_runtime_context *context;

  /**
   * @brief This member provides the measure runtime request.
   */
  T_measure_runtime_request request;

  /**
   * @brief This member provides an optional measurement begin time point.
   */
  T_ticks begin;

  /**
   * @brief This member provides an optional measurement end time point.
   */
  T_ticks end;
} Rtm_Context;

static Rtm_Context
  Rtm_Instance;

/* Support code */

static void Rtm_Setup_Context( Rtm_Context *ctx )
{
  T_measure_runtime_config config;

  memset( &config, 0, sizeof( config ) );
  config.sample_count = 100;
  ctx->request.arg = ctx;
  ctx->request.flags = T_MEASURE_RUNTIME_REPORT_SAMPLES;
  ctx->context = T_measure_runtime_create( &config );
  T_assert_not_null( ctx->context );
}

static void Rtm_Setup_Wrap( void *arg )
{
  Rtm_Context *ctx;

  ctx = arg;
  Rtm_Setup_Context( ctx );
}

/**
 * @brief Stop brief.
 *
 * Stop description.
 */
static void Rtm_Stop( void )
{
  /* Stop code */
}

static void Rtm_Stop_Wrap( void *arg )
{
  (void) arg;
  Rtm_Stop();
}

/**
 * @brief Teardown brief.
 *
 * Teardown description.
 */
static void Rtm_Teardown( void )
{
  /* Teardown code */
}

static void Rtm_Teardown_Wrap( void *arg )
{
  (void) arg;
  Rtm_Teardown();
}

static T_fixture Rtm_Fixture = {
  .setup = Rtm_Setup_Wrap,
  .stop = Rtm_Stop_Wrap,
  .teardown = Rtm_Teardown_Wrap,
  .scope = NULL,
  .initial_context = &Rtm_Instance
};

/**
 * @brief Cleanup brief.
 *
 * Cleanup description.
 */
static void Rtm_Cleanup( void )
{
  /* Cleanup code */
}

/**
 * @defgroup Rpr spec:/rpr
 *
 * @brief This group contains the runtime measurement request.
 *
 * @{
 */

/**
 * @brief Body brief.
 *
 * Body description.
 */
static void Rpr_Body( void )
{
  /* Body code */
}

static void Rpr_Body_Wrap( void *arg )
{
  (void) arg;
  Rpr_Body();
}

/**
 * @brief Teardown brief.
 *
 * Teardown description.
 */
static bool Rpr_Teardown( void )
{
  /* Teardown code */
}

static bool Rpr_Teardown_Wrap(
  void        *arg,
  T_ticks     *delta,
  uint32_t     tic,
  uint32_t     toc,
  unsigned int retry
)
{
  (void) arg;
  (void) delta;
  (void) tic;
  (void) toc;
  (void) retry;
  return Rpr_Teardown();
}

/**
 * @brief Cleanup brief.
 *
 * Cleanup description.
 */
static void Rpr_Cleanup( void )
{
  /* Cleanup code */
}

/** @} */

#if defined(FOOBAR)
/**
 * @defgroup Rpr2 spec:/rpr2
 *
 * @brief This group contains the runtime measurement request.
 *
 * @{
 */

/**
 * @brief Body brief.
 *
 * Body description.
 */
static void Rpr2_Body( void )
{
  /* Body code */
}

static void Rpr2_Body_Wrap( void *arg )
{
  (void) arg;
  Rpr2_Body();
}

/** @} */
#endif

/**
 * @fn void T_case_body_Rtm( void )
 */
T_TEST_CASE_FIXTURE( Rtm, &Rtm_Fixture )
{
  Rtm_Context *ctx;

  ctx = T_fixture_context();

  ctx->request.name = "Rpr";
  ctx->request.setup = NULL;
  ctx->request.body = Rpr_Body_Wrap;
  ctx->request.teardown = Rpr_Teardown_Wrap;
  T_measure_runtime( ctx->context, &ctx->request );
  Rpr_Cleanup();
  Rtm_Cleanup();

  #if defined(FOOBAR)
  ctx->request.name = "Rpr2";
  ctx->request.setup = NULL;
  ctx->request.body = Rpr2_Body_Wrap;
  ctx->request.teardown = NULL;
  T_measure_runtime( ctx->context, &ctx->request );
  Rtm_Cleanup();
  #endif
}

/** @} */

/**
 * @defgroup Tc10 spec:/tc10
 *
 * @ingroup Ts
 *
 * @brief Test case 10 brief description.
 *
 * Test case 10 description.
 *
 * This test case performs the following actions:
 *
 * - Test case 10 action 0 description.
 *
 * @{
 */

/**
 * @brief Test context for spec:/tc10 test case.
 */
typedef struct {
  /**
   * @brief Context 10 member brief.
   *
   * Context 10 member description.
   */
  int member;
} Tc10_Context;

static Tc10_Context
  Tc10_Instance;

static T_fixture Tc10_Fixture = {
  .setup = NULL,
  .stop = NULL,
  .teardown = NULL,
  .scope = NULL,
  .initial_context = &Tc10_Instance
};

/**
 * @brief Test case 10 action 0 description.
 */
static void Tc10_Action_0( Tc10_Context *ctx )
{
  /* Test case 10 action 0 code with ctx */
}

void Tc10_Run( void )
{
  Tc10_Context *ctx;

  ctx = T_case_begin( "Tc10", &Tc10_Fixture );

  Tc10_Action_0( ctx );

  T_case_end();
}

/** @} */

/**
 * @defgroup Tc3 spec:/tc3
 *
 * @ingroup Ts
 *
 * @brief Test case 3 brief description.
 *
 * Test case 3 description.
 *
 * This test case performs the following actions:
 *
 * - Test case 3 action 0 description.
 *
 *   - Test case 3 action 0 check 0 description.
 *
 * @{
 */

/**
 * @brief Test case 3 action 0 description.
 */
static void Tc3_Action_0( void )
{
  /* Test case 3 action 0 code */

  /*
   * Test case 3 action 0 check 0 description.
   */
  /* Test case 3 action 0 check 0 code; step 0 */
}

/**
 * @fn void T_case_body_Tc3( void )
 */
T_TEST_CASE( Tc3 )
{
  T_plan( 1 );

  Tc3_Action_0();
}

/** @} */

/**
 * @defgroup Tc4 spec:/tc4
 *
 * @ingroup Ts
 *
 * @brief Test case 4 brief description.
 *
 * Test case 4 description.
 *
 * @{
 */

/**
 * @fn void T_case_body_Tc4( void )
 */
T_TEST_CASE( Tc4 )
{
}

/** @} */

/**
 * @defgroup Tc5 spec:/tc5
 *
 * @ingroup Ts
 *
 * @brief Test case 5 brief description.
 *
 * Test case 5 description.
 *
 * This test case performs the following actions:
 *
 * - Test case action 0 description.
 *
 *   - Test case action 0 check 0 description.
 *
 *   - Test case action 0 check 1 description.
 *
 * - Test case action 1 description.
 *
 *   - Test case action 1 check 0 description.
 *
 *   - Test case action 1 check 1 description.
 *
 * @{
 */

/**
 * @brief Test context for spec:/tc5 test case.
 */
typedef struct {
  /**
   * @brief This member contains a copy of the corresponding Tc5_Run()
   *   parameter.
   */
  int *a;

  /**
   * @brief This member contains a copy of the corresponding Tc5_Run()
   *   parameter.
   */
  int b;

  /**
   * @brief This member contains a copy of the corresponding Tc5_Run()
   *   parameter.
   */
  int *c;
} Tc5_Context;

static Tc5_Context
  Tc5_Instance;

static T_fixture Tc5_Fixture = {
  .setup = NULL,
  .stop = NULL,
  .teardown = NULL,
  .scope = NULL,
  .initial_context = &Tc5_Instance
};

/**
 * @brief Test case action 0 description.
 */
static void Tc5_Action_0( void )
{
  /* Test case action 0 code */

  /*
   * Test case action 0 check 0 description.
   */
  /* Test case action 0 check 0 code */

  /*
   * Test case action 0 check 1 description.
   */
  /* Test case action 0 check 1 code; step 0 */
}

/**
 * @brief Test case action 1 description.
 */
static void Tc5_Action_1( void )
{
  /* Test case action 1 code */

  /*
   * Test case action 1 check 0 description.
   */
  /* Test case action 1 check 0 code; step 1 */

  /*
   * Test case action 1 check 1 description.
   */
  /* Test case action 1 check 1 code */
}

void Tc5_Run( int *a, int b, int *c )
{
  Tc5_Context *ctx;

  ctx = &Tc5_Instance;
  ctx->a = a;
  ctx->b = b;
  ctx->c = c;

  ctx = T_case_begin( "Tc5", &Tc5_Fixture );

  T_plan( 2 );

  Tc5_Action_0();
  Tc5_Action_1();

  T_case_end();
}

/** @} */

/**
 * @defgroup Tc6 spec:/tc6
 *
 * @ingroup Ts
 *
 * @{
 */

void Tc6_Run( void )
{
}

/** @} */

/**
 * @defgroup Tc7 spec:/tc7
 *
 * @ingroup Ts
 *
 * This test case performs the following actions:
 *
 * - Action.
 *
 * @{
 */

/**
 * @brief Action.
 */
static void Tc7_Action_0( void )
{
  /* 0 */
}

static T_fixture_node Tc7_Node;

static T_remark Tc7_Remark = {
  .next = NULL,
  .remark = "Tc7"
};

void Tc7_Run( void )
{
  (void) T_push_fixture( &Tc7_Node, &T_empty_fixture );

  T_plan( 1 );

  Tc7_Action_0();

  T_add_remark( &Tc7_Remark );
  T_pop_fixture();
}

/** @} */

/**
 * @defgroup Tc8 spec:/tc8
 *
 * @ingroup Ts
 *
 * This test case performs the following actions:
 *
 * - Action.
 *
 * @{
 */

/**
 * @brief Test context for spec:/tc8 test case.
 */
typedef struct {
  int member;
} Tc8_Context;

static Tc8_Context
  Tc8_Instance;

static T_fixture Tc8_Fixture = {
  .setup = NULL,
  .stop = NULL,
  .teardown = NULL,
  .scope = NULL,
  .initial_context = &Tc8_Instance
};

/**
 * @brief Action.
 */
static void Tc8_Action_0( void )
{
  /* 0 */
}

static T_fixture_node Tc8_Node;

static T_remark Tc8_Remark = {
  .next = NULL,
  .remark = "Tc8"
};

void Tc8_Run( void )
{
  (void) T_push_fixture( &Tc8_Node, &Tc8_Fixture );

  T_plan( 1 );

  Tc8_Action_0();

  T_add_remark( &Tc8_Remark );
  T_pop_fixture();
}

/** @} */

/**
 * @defgroup Tc9 spec:/tc9
 *
 * @ingroup Ts
 *
 * @brief Test case 9 brief description.
 *
 * Test case 9 description.
 *
 * This test case performs the following actions:
 *
 * - Test case 9 action 0 description.
 *
 * @{
 */

/**
 * @brief Test context for spec:/tc9 test case.
 */
typedef struct {
  /**
   * @brief Context 9 member brief.
   *
   * Context 9 member description.
   */
  int member;
} Tc9_Context;

static Tc9_Context
  Tc9_Instance;

static T_fixture Tc9_Fixture = {
  .setup = NULL,
  .stop = NULL,
  .teardown = NULL,
  .scope = NULL,
  .initial_context = &Tc9_Instance
};

/**
 * @brief Test case 9 action 0 description.
 */
static void Tc9_Action_0( void )
{
  /* Test case 9 action 0 code */
}

/**
 * @fn void T_case_body_Tc9( void )
 */
T_TEST_CASE_FIXTURE( Tc9, &Tc9_Fixture )
{
  Tc9_Action_0();
}

/** @} */
"""
        assert content == src.read()
    with open(os.path.join(base_directory, "tc5.h"), "r") as src:
        content = """/* SPDX-License-Identifier: BSD-2-Clause */

/**
 * @file
 *
 * @ingroup Tc5
 */

/*
 * Copyright (C) 2020 embedded brains GmbH & Co. KG
 *
 * Redistribution and use in source and binary forms, with or without
 * modification, are permitted provided that the following conditions
 * are met:
 * 1. Redistributions of source code must retain the above copyright
 *    notice, this list of conditions and the following disclaimer.
 * 2. Redistributions in binary form must reproduce the above copyright
 *    notice, this list of conditions and the following disclaimer in the
 *    documentation and/or other materials provided with the distribution.
 *
 * THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
 * AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
 * IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
 * ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE
 * LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR
 * CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
 * SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
 * INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
 * CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
 * ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
 * POSSIBILITY OF SUCH DAMAGE.
 */

/*
 * This file was automatically generated.  Do not edit it.
 */

#ifndef _TC5_H
#define _TC5_H

#include <d.h>

#include "e.h"

#ifdef __cplusplus
extern "C" {
#endif

/**
 * @addtogroup Tc5
 *
 * @{
 */

/* Header code for Tc5_Run() */

/**
 * @brief Runs the parameterized test case.
 *
 * @param[in] a Parameter A description.
 *
 * @param b Parameter B description.
 *
 * @param[out] c Parameter C description.
 */
void Tc5_Run( int *a, int b, int *c );

/** @} */

#ifdef __cplusplus
}
#endif

#endif /* _TC5_H */
"""
        assert content == src.read()
    with open(os.path.join(base_directory, "tc6.h"), "r") as src:
        content = """/* SPDX-License-Identifier: BSD-2-Clause */

/**
 * @file
 *
 * @ingroup Tc6
 */

/*
 * Copyright (C) 2020 embedded brains GmbH & Co. KG
 *
 * Redistribution and use in source and binary forms, with or without
 * modification, are permitted provided that the following conditions
 * are met:
 * 1. Redistributions of source code must retain the above copyright
 *    notice, this list of conditions and the following disclaimer.
 * 2. Redistributions in binary form must reproduce the above copyright
 *    notice, this list of conditions and the following disclaimer in the
 *    documentation and/or other materials provided with the distribution.
 *
 * THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
 * AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
 * IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
 * ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE
 * LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR
 * CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
 * SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
 * INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
 * CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
 * ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
 * POSSIBILITY OF SUCH DAMAGE.
 */

/*
 * This file was automatically generated.  Do not edit it.
 */

#ifndef _TC6_H
#define _TC6_H

#ifdef __cplusplus
extern "C" {
#endif

/**
 * @addtogroup Tc6
 *
 * @{
 */

/**
 * @brief Runs the parameterized test case.
 */
void Tc6_Run( void );

/** @} */

#ifdef __cplusplus
}
#endif

#endif /* _TC6_H */
"""
        assert content == src.read()
    with open(os.path.join(base_directory, "action2.h"), "r") as src:
        content = """/* SPDX-License-Identifier: BSD-2-Clause */

/**
 * @file
 *
 * @ingroup Action2
 */

/*
 * Copyright (C) 2020 embedded brains GmbH & Co. KG
 *
 * Redistribution and use in source and binary forms, with or without
 * modification, are permitted provided that the following conditions
 * are met:
 * 1. Redistributions of source code must retain the above copyright
 *    notice, this list of conditions and the following disclaimer.
 * 2. Redistributions in binary form must reproduce the above copyright
 *    notice, this list of conditions and the following disclaimer in the
 *    documentation and/or other materials provided with the distribution.
 *
 * THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
 * AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
 * IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
 * ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE
 * LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR
 * CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
 * SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
 * INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
 * CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
 * ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
 * POSSIBILITY OF SUCH DAMAGE.
 */

/*
 * This file was automatically generated.  Do not edit it.
 */

#ifndef _ACTION2_H
#define _ACTION2_H

#include <d.h>

#include "e.h"

#ifdef __cplusplus
extern "C" {
#endif

/**
 * @addtogroup Action2
 *
 * @{
 */

typedef enum {
  Action2_Pre_A_A0,
  Action2_Pre_A_A1,
  Action2_Pre_A_NA
} Action2_Pre_A;

typedef enum {
  Action2_Pre_B_B0,
  Action2_Pre_B_B1,
  Action2_Pre_B_B2,
  Action2_Pre_B_NA
} Action2_Pre_B;

typedef enum {
  Action2_Pre_C_C0,
  Action2_Pre_C_C1,
  Action2_Pre_C_C2,
  Action2_Pre_C_NA
} Action2_Pre_C;

typedef enum {
  Action2_Post_A_A0,
  Action2_Post_A_A1,
  Action2_Post_A_A2,
  Action2_Post_A_A3,
  Action2_Post_A_NA
} Action2_Post_A;

typedef enum {
  Action2_Post_B_B0,
  Action2_Post_B_B1,
  Action2_Post_B_B2,
  Action2_Post_B_NA
} Action2_Post_B;

/* Header code for Action 2 with Action2_Run() */

/**
 * @brief Runs the parameterized test case.
 *
 * @param[in] a Parameter A description.
 *
 * @param b Parameter B description.
 *
 * @param[out] c Parameter C description.
 */
void Action2_Run( int *a, int b, int *c );

/** @} */

#ifdef __cplusplus
}
#endif

#endif /* _ACTION2_H */
"""
        assert content == src.read()
    with open(os.path.join(base_directory, "action2.c"), "r") as src:
        content = """/* SPDX-License-Identifier: BSD-2-Clause */

/**
 * @file
 *
 * @ingroup Action2
 */

/*
 * Copyright (C) 2020 embedded brains GmbH & Co. KG
 *
 * Redistribution and use in source and binary forms, with or without
 * modification, are permitted provided that the following conditions
 * are met:
 * 1. Redistributions of source code must retain the above copyright
 *    notice, this list of conditions and the following disclaimer.
 * 2. Redistributions in binary form must reproduce the above copyright
 *    notice, this list of conditions and the following disclaimer in the
 *    documentation and/or other materials provided with the distribution.
 *
 * THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
 * AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
 * IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
 * ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE
 * LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR
 * CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
 * SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
 * INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
 * CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
 * ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
 * POSSIBILITY OF SUCH DAMAGE.
 */

/*
 * This file was automatically generated.  Do not edit it.
 */

#ifdef HAVE_CONFIG_H
#include "config.h"
#endif

#include <a.h>

#include "b.h"

#include <rtems/test.h>

/**
 * @defgroup Action2 spec:/action2
 *
 * @ingroup Ts
 *
 * @brief Test brief.
 *
 * Test description.
 *
 * @{
 */

typedef struct {
  uint16_t Skip : 1;
  uint16_t Pre_A_NA : 1;
  uint16_t Pre_B_NA : 1;
  uint16_t Pre_C_NA : 1;
  uint16_t Post_A : 3;
  uint16_t Post_B : 2;
} Action2_Entry;

/* Context support code */

/**
 * @brief Test context for spec:/action2 test case.
 */
typedef struct {
  /**
   * @brief Context member brief.
   *
   * Context member description.
   */
  int member;

  /**
   * @brief This member contains a copy of the corresponding Action2_Run()
   *   parameter.
   */
  int *a;

  /**
   * @brief This member contains a copy of the corresponding Action2_Run()
   *   parameter.
   */
  int b;

  /**
   * @brief This member contains a copy of the corresponding Action2_Run()
   *   parameter.
   */
  int *c;

  struct {
    /**
     * @brief This member defines the pre-condition indices for the next
     *   action.
     */
    size_t pci[ 3 ];

    /**
     * @brief This member defines the pre-condition states for the next action.
     */
    size_t pcs[ 3 ];

    /**
     * @brief If this member is true, then the test action loop is executed.
     */
    bool in_action_loop;

    /**
     * @brief This member contains the next transition map index.
     */
    size_t index;

    /**
     * @brief This member contains the current transition map entry.
     */
    Action2_Entry entry;

    /**
     * @brief If this member is true, then the current transition variant
     *   should be skipped.
     */
    bool skip;
  } Map;
} Action2_Context;

static Action2_Context
  Action2_Instance;

static const char * const Action2_PreDesc_A[] = {
  "A0",
  "A1",
  "NA"
};

static const char * const Action2_PreDesc_B[] = {
  "B0",
  "B1",
  "B2",
  "NA"
};

static const char * const Action2_PreDesc_C[] = {
  "C0",
  "C1",
  "C2",
  "NA"
};

static const char * const * const Action2_PreDesc[] = {
  Action2_PreDesc_A,
  Action2_PreDesc_B,
  Action2_PreDesc_C,
  NULL
};

/* Support code */

Action2_Context *instance = &Action2_Instance;

static const char ident[] = "Action2";

static void Action2_Pre_A_Prepare( Action2_Context *ctx, Action2_Pre_A state )
{
  /* Pre A prologue. */

  switch ( state ) {
    case Action2_Pre_A_A0: {
      /*
       * Pre A 0.
       */
      /* Pre A 0 */
      break;
    }

    case Action2_Pre_A_A1: {
      /*
       * Pre A 1.
       */
      /* Pre A 1 */
      ctx->Map.skip = true;
      break;
    }

    case Action2_Pre_A_NA:
      break;
  }

  /* Pre A epilogue. */
}

static void Action2_Pre_B_Prepare( Action2_Pre_B state )
{
  /* Pre B prologue. */

  switch ( state ) {
    case Action2_Pre_B_B0: {
      /*
       * Pre B 0.
       */
      /* Pre B 0 */
      break;
    }

    case Action2_Pre_B_B1: {
      /*
       * Pre B 1.
       */
      /* Pre B 1 */
      break;
    }

    case Action2_Pre_B_B2: {
      /*
       * Pre B 1.
       */
      /* Pre B 1 */
      break;
    }

    case Action2_Pre_B_NA:
      break;
  }

  /* Pre B epilogue. */
}

static void Action2_Pre_C_Prepare( Action2_Pre_C state )
{
  /* Pre C prologue. */

  switch ( state ) {
    case Action2_Pre_C_C0: {
      /*
       * Pre C 0.
       */
      /* Pre C 0 */
      break;
    }

    case Action2_Pre_C_C1: {
      /*
       * Pre C 1.
       */
      /* Pre B 1 */
      break;
    }

    case Action2_Pre_C_C2: {
      /*
       * Pre C 2.
       */
      /* Pre C 2 */
      break;
    }

    case Action2_Pre_C_NA:
      break;
  }

  /* Pre C epilogue. */
}

static void Action2_Post_A_Check( Action2_Post_A state )
{
  /* Post A prologue. */

  switch ( state ) {
    case Action2_Post_A_A0: {
      /*
       * Post A 0.
       */
      /* Post A 0 */
      break;
    }

    case Action2_Post_A_A1: {
      /*
       * Post A 1.
       */
      /* Post A 1 */
      break;
    }

    case Action2_Post_A_A2: {
      /*
       * Post A 2.
       */
      /* Post A 2 */
      break;
    }

    case Action2_Post_A_A3: {
      /*
       * Post A 3.
       */
      /* Post A 3 */
      break;
    }

    case Action2_Post_A_NA:
      break;
  }

  /* Post A epilogue. */
}

static void Action2_Post_B_Check( Action2_Post_B state )
{
  /* Post B prologue. */

  switch ( state ) {
    case Action2_Post_B_B0: {
      /*
       * Post B 0.
       */
      /* Post B 0 */
      break;
    }

    case Action2_Post_B_B1: {
      /*
       * Post B 1.
       */
      /* Post B 1 */
      break;
    }

    case Action2_Post_B_B2: {
      /*
       * Post B 2.
       */
      /* Post B 2 */
      break;
    }

    case Action2_Post_B_NA:
      break;
  }

  /* Post B epilogue. */
}

/**
 * @brief Setup brief.
 *
 * Setup description.
 */
static void Action2_Setup( void )
{
  /* Setup code */
}

static void Action2_Setup_Wrap( void *arg )
{
  Action2_Context *ctx;

  ctx = arg;
  ctx->Map.in_action_loop = false;
  Action2_Setup();
}

/**
 * @brief Teardown brief.
 *
 * Teardown description.
 */
static void Action2_Teardown( void )
{
  /* Teardown code */
}

static void Action2_Teardown_Wrap( void *arg )
{
  Action2_Context *ctx;

  ctx = arg;
  ctx->Map.in_action_loop = false;
  Action2_Teardown();
}

static void Action2_Prepare( void )
{
  /* Prepare */
}

static void Action2_Action( Action2_Context *ctx )
{
  /* Action with ctx */
}

static void Action2_Cleanup( void )
{
  /* Cleanup */
}

/* clang-format off */

static const Action2_Entry
Action2_Entries[] = {
  { 0, 1, 0, 0, Action2_Post_A_A1, Action2_Post_B_NA },
  { 0, 0, 0, 0, Action2_Post_A_A2, Action2_Post_B_B0 },
  { 1, 0, 0, 0, Action2_Post_A_NA, Action2_Post_B_NA },
  { 0, 0, 0, 0, Action2_Post_A_A1, Action2_Post_B_B0 },
#if defined(BOOM)
  { 0, 1, 0, 0, Action2_Post_A_NA, Action2_Post_B_B0 },
#else
  { 0, 0, 0, 0, Action2_Post_A_A1, Action2_Post_B_B0 },
#endif
#if defined(BOOM)
  { 0, 1, 0, 0, Action2_Post_A_NA, Action2_Post_B_B0 },
#else
  { 0, 0, 0, 0, Action2_Post_A_A2, Action2_Post_B_B0 },
#endif
  { 0, 0, 0, 0, Action2_Post_A_A3, Action2_Post_B_B0 }
};

static const uint8_t
Action2_Map[] = {
  4, 3, 3, 0, 0, 0, 1, 1, 1, 5, 1, 6, 0, 0, 0, 2, 2, 2
};

/* clang-format on */

static size_t Action2_Scope( void *arg, char *buf, size_t n )
{
  Action2_Context *ctx;

  ctx = arg;

  if ( ctx->Map.in_action_loop ) {
    return T_get_scope( Action2_PreDesc, buf, n, ctx->Map.pcs );
  }

  return 0;
}

static T_fixture Action2_Fixture = {
  .setup = Action2_Setup_Wrap,
  .stop = NULL,
  .teardown = Action2_Teardown_Wrap,
  .scope = Action2_Scope,
  .initial_context = &Action2_Instance
};

static const uint8_t Action2_Weights[] = {
  9, 3, 1
};

static void Action2_Skip( Action2_Context *ctx, size_t index )
{
  switch ( index + 1 ) {
    case 1:
      ctx->Map.pci[ 1 ] = Action2_Pre_B_NA - 1;
      /* Fall through */
    case 2:
      ctx->Map.pci[ 2 ] = Action2_Pre_C_NA - 1;
      break;
  }
}

static inline Action2_Entry Action2_PopEntry( Action2_Context *ctx )
{
  size_t index;

  if ( ctx->Map.skip ) {
    size_t i;

    ctx->Map.skip = false;
    index = 0;

    for ( i = 0; i < 3; ++i ) {
      index += Action2_Weights[ i ] * ctx->Map.pci[ i ];
    }
  } else {
    index = ctx->Map.index;
  }

  ctx->Map.index = index + 1;

  return Action2_Entries[
    Action2_Map[ index ]
  ];
}

static void Action2_SetPreConditionStates( Action2_Context *ctx )
{
  if ( ctx->Map.entry.Pre_A_NA ) {
    ctx->Map.pcs[ 0 ] = Action2_Pre_A_NA;
  } else {
    ctx->Map.pcs[ 0 ] = ctx->Map.pci[ 0 ];
  }

  ctx->Map.pcs[ 1 ] = ctx->Map.pci[ 1 ];
  ctx->Map.pcs[ 2 ] = ctx->Map.pci[ 2 ];
}

static void Action2_TestVariant( Action2_Context *ctx )
{
  Action2_Pre_A_Prepare( ctx, ctx->Map.pcs[ 0 ] );

  if ( ctx->Map.skip ) {
    Action2_Skip( ctx, 0 );
    return;
  }

  Action2_Pre_B_Prepare( ctx->Map.pcs[ 1 ] );
  Action2_Pre_C_Prepare( ctx->Map.pcs[ 2 ] );
  Action2_Action( ctx );
  Action2_Post_A_Check( ctx->Map.entry.Post_A );
  Action2_Post_B_Check( ctx->Map.entry.Post_B );
}

static T_fixture_node Action2_Node;

static T_remark Action2_Remark = {
  .next = NULL,
  .remark = "Action2"
};

void Action2_Run( int *a, int b, int *c )
{
  Action2_Context *ctx;

  ctx = &Action2_Instance;
  ctx->a = a;
  ctx->b = b;
  ctx->c = c;

  ctx = T_push_fixture( &Action2_Node, &Action2_Fixture );
  ctx->Map.in_action_loop = true;
  ctx->Map.index = 0;
  ctx->Map.skip = false;

  for (
    ctx->Map.pci[ 0 ] = Action2_Pre_A_A0;
    ctx->Map.pci[ 0 ] < Action2_Pre_A_NA;
    ++ctx->Map.pci[ 0 ]
  ) {
    for (
      ctx->Map.pci[ 1 ] = Action2_Pre_B_B0;
      ctx->Map.pci[ 1 ] < Action2_Pre_B_NA;
      ++ctx->Map.pci[ 1 ]
    ) {
      for (
        ctx->Map.pci[ 2 ] = Action2_Pre_C_C0;
        ctx->Map.pci[ 2 ] < Action2_Pre_C_NA;
        ++ctx->Map.pci[ 2 ]
      ) {
        ctx->Map.entry = Action2_PopEntry( ctx );

        if ( ctx->Map.entry.Skip ) {
          continue;
        }

        Action2_SetPreConditionStates( ctx );
        Action2_Prepare();
        Action2_TestVariant( ctx );
        Action2_Cleanup();
      }
    }
  }

  T_add_remark( &Action2_Remark );
  T_pop_fixture();
}

/** @} */
"""
        assert content == src.read()


def _add_item(item_cache, uid, data, item_type):
    item = Item(item_cache, uid, data)
    item.type = item_type
    item_cache[item.uid] = item
    return item


def _condition_state(name):
    return {"name": name, "test-code": "/* Code */", "text": None}


def _condition(name, state_names):
    return {
        "name": name,
        "states": [_condition_state(state_name) for state_name in state_names],
        "test-epilogue": None,
        "test-prologue": None,
    }


def test_transition_map_pre_cond_not_applicable_propagates_transitively():
    # Regression test for a chain of three pre-conditions A -> B -> C, where
    # B is applicable only if A is "NonEmpty" and C is applicable only if B
    # is "Found".  C's own applicable clause names only its direct parent B,
    # never A.  Whenever A is "Empty", B is N/A because of A, and C must
    # become N/A as well, even though C's clause never mentions A.
    item_cache = EmptyItemCache(SpecWareTypeProvider({}))
    item = _add_item(
        item_cache, "/na-chain", {
            "post-conditions":
            [{
                "name": "R",
                "states": [_condition_state("R0"),
                           _condition_state("R1")],
                "test-epilogue": None,
                "test-prologue": None,
            }],
            "pre-conditions": [
                _condition("A", ["Empty", "NonEmpty"]),
                _condition("B", ["Found", "NotFound"]),
                _condition("C", ["First", "Second"]),
            ],
            "skip-reasons": {},
            "transition-map": [{
                "enabled-by": True,
                "post-conditions": {
                    "R": "R0",
                },
                "pre-conditions": {
                    "A": "all",
                    "B": {
                        "applicable": {
                            "pre-conditions": {
                                "A": "NonEmpty",
                            },
                        },
                    },
                    "C": {
                        "applicable": {
                            "pre-conditions": {
                                "B": "Found",
                            },
                        },
                    },
                },
            }],
        }, "requirement/functional/action")

    transition_map = TransitionMap(item)
    a_idx = transition_map.pre_co_name_to_co_idx("A")
    b_idx = transition_map.pre_co_name_to_co_idx("B")
    c_idx = transition_map.pre_co_name_to_co_idx("C")
    not_na = (0, ) * transition_map.pre_co_count

    seen_a_empty = False
    seen_a_non_empty_b_found = False
    seen_a_non_empty_b_not_found = False
    for map_idx, variant in transition_map.get_variants([]):
        # Decode the raw (not-applicable-agnostic) pre-condition states of
        # this map index using the public API.
        raw_states = transition_map.map_idx_to_pre_co_states(map_idx, not_na)
        if raw_states[a_idx] == 0:
            # A is "Empty": B is N/A because of A, so C must be N/A too,
            # even though C's own applicable clause never mentions A.
            seen_a_empty = True
            assert variant.pre_cond_na[b_idx] == 1
            assert variant.pre_cond_na[c_idx] == 1
        elif raw_states[b_idx] == 0:
            # A is "NonEmpty" and B is "Found": B is applicable and C's own
            # direct dependency on B is satisfied, so C stays applicable.
            seen_a_non_empty_b_found = True
            assert variant.pre_cond_na[b_idx] == 0
            assert variant.pre_cond_na[c_idx] == 0
        else:
            # A is "NonEmpty" and B is "NotFound": B is applicable, but C's
            # own direct dependency on B is not satisfied, so C is N/A.
            seen_a_non_empty_b_not_found = True
            assert variant.pre_cond_na[b_idx] == 0
            assert variant.pre_cond_na[c_idx] == 1

    assert seen_a_empty
    assert seen_a_non_empty_b_found
    assert seen_a_non_empty_b_not_found


_B_APPLICABLE = {
    "applicable": {
        "pre-conditions": {
            "A": "NonEmpty",
        },
    },
}

_SKIP_REASONS = {"SkipMe": "The reason to skip."}


def _duplicate_item(uid, pre_conditions, transition_map, skip_reasons=None):
    item_cache = EmptyItemCache(SpecWareTypeProvider({}))
    return _add_item(
        item_cache, uid, {
            "post-conditions":
            [{
                "name": "R",
                "states": [_condition_state("R0"),
                           _condition_state("R1")],
                "test-epilogue": None,
                "test-prologue": None,
            }],
            "pre-conditions":
            pre_conditions,
            "skip-reasons":
            skip_reasons if skip_reasons else {},
            "transition-map":
            transition_map,
        }, "requirement/functional/action")


def _map_text(transition_map):
    content = CContent(code_context())
    transition_map.add_map(content, "Item",
                           OptionExpressions(OPTION_EXPRESSIONS))
    text = str(content)
    prefix = "/* clang-format off */\n\n"
    suffix = "\n/* clang-format on */\n"
    assert text.startswith(prefix)
    assert text.endswith(suffix)
    return text[len(prefix):-len(suffix)]


def _entry_by_map_idx(transition_map):
    return {
        map_idx: entry
        for entry in transition_map.entries()
        for map_idx in entry[3]
    }


def test_transition_map_duplicate_runs_once():
    # B is not applicable where A is "Empty" or "Other", so the two states of
    # B arrange the same input.  The lower transition map index runs.  The two
    # duplicates use one transition map entry.  The variant which "BOOM"
    # enables covers the states of B for A = "Empty", so the duplicate holds
    # for every enabled set.
    item = _duplicate_item("/duplicate", [
        _condition("A", ["Empty", "Other", "NonEmpty"]),
        _condition("B", ["Found", "NotFound"]),
    ], [{
        "enabled-by": True,
        "post-conditions": {
            "R": "R0",
        },
        "pre-conditions": {
            "A": "all",
            "B": _B_APPLICABLE,
        },
    }, {
        "enabled-by": "BOOM",
        "post-conditions": {
            "R": "R1",
        },
        "pre-conditions": {
            "A": ["Empty"],
            "B": _B_APPLICABLE,
        },
    }])

    transition_map = TransitionMap(item)
    assert transition_map.has_duplicate()
    b_idx = transition_map.pre_co_name_to_co_idx("B")
    for enabled_set in ([], ["BOOM"]):
        variants = dict(transition_map.get_variants(enabled_set))
        assert len(variants) == 6
        for map_idx, variant in variants.items():
            assert variant.duplicate == int(map_idx in (1, 3))
            assert variant.pre_cond_na[b_idx] == int(map_idx < 4)
        # A duplicate keeps the outcome of the index which runs.
        assert variants[1].post_cond == variants[0].post_cond
        assert variants[3].post_cond == variants[2].post_cond
    assert variants[0].post_cond == (1, )
    assert variants[2].post_cond == (0, )

    entry_by_map_idx = _entry_by_map_idx(transition_map)
    # The two duplicates share one entry.  It states the N/A post-condition
    # state, because the loop of the test case leaves the iteration before it
    # reads the entry.
    assert entry_by_map_idx[1] is entry_by_map_idx[3]
    assert entry_by_map_idx[1][2][0].duplicate == 1
    assert entry_by_map_idx[1][2][0].post_cond == (2, )
    assert entry_by_map_idx[0][2][0].duplicate == 0
    assert entry_by_map_idx[0] is not entry_by_map_idx[2]
    assert _map_text(transition_map) == """static const Item_Entry
Item_Entries[] = {
  { 1, 0, 0, Item_Post_R_NA },
  { 0, 0, 0, Item_Post_R_R0 },
#if defined(BOOM)
  { 0, 0, 1, Item_Post_R_R1 },
#else
  { 0, 0, 1, Item_Post_R_R0 },
#endif
  { 0, 0, 1, Item_Post_R_R0 }
};

static const uint8_t
Item_Map[] = {
  2, 0, 3, 0, 1, 1
};
"""


def test_transition_map_duplicate_of_the_first_pre_condition():
    # A is applicable for its own state "A0" alone.  The states "A1" and "A2"
    # arrange the same input, so the map indices of "A1" run and the map
    # indices of "A2" are duplicates.  The index which runs does not hold the
    # first state of A.
    item = _duplicate_item("/duplicate-first", [
        _condition("A", ["A0", "A1", "A2"]),
        _condition("B", ["B0", "B1"]),
    ], [{
        "enabled-by": True,
        "post-conditions": {
            "R": "R0",
        },
        "pre-conditions": {
            "A": {
                "applicable": {
                    "pre-conditions": {
                        "A": "A0",
                    },
                },
            },
            "B": "all",
        },
    }])

    transition_map = TransitionMap(item)
    a_idx = transition_map.pre_co_name_to_co_idx("A")
    variants = dict(transition_map.get_variants([]))
    for map_idx, variant in variants.items():
        assert variant.duplicate == int(map_idx in (4, 5))
        assert variant.pre_cond_na[a_idx] == int(map_idx >= 2)
    entry_by_map_idx = _entry_by_map_idx(transition_map)
    assert entry_by_map_idx[4] is entry_by_map_idx[5]
    assert entry_by_map_idx[2] is entry_by_map_idx[3]
    assert entry_by_map_idx[2] is not entry_by_map_idx[4]
    assert _map_text(transition_map) == """static const Item_Entry
Item_Entries[] = {
  { 0, 0, 0, Item_Post_R_R0 },
  { 0, 1, 0, Item_Post_R_R0 },
  { 1, 0, 0, Item_Post_R_NA }
};

static const uint8_t
Item_Map[] = {
  0, 0, 1, 1, 2, 2
};
"""


def test_transition_map_duplicate_shares_a_skip_entry():
    # The entry of the skipped combinations states the Skip bit, no N/A
    # pre-condition and the N/A post-condition states.  A duplicate needs
    # exactly this entry, so the item keeps its entry count.
    item = _duplicate_item("/duplicate-skip", [
        _condition("A", ["Empty", "Other", "NonEmpty"]),
        _condition("B", ["Found", "NotFound"]),
    ], [{
        "enabled-by": True,
        "post-conditions": {
            "R": "R0",
        },
        "pre-conditions": {
            "A": ["Empty", "Other"],
            "B": _B_APPLICABLE,
        },
    }, {
        "enabled-by": True,
        "post-conditions": "SkipMe",
        "pre-conditions": {
            "A": ["NonEmpty"],
            "B": "all",
        },
    }], _SKIP_REASONS)

    transition_map = TransitionMap(item)
    variants = dict(transition_map.get_variants([]))
    for map_idx, variant in variants.items():
        assert variant.duplicate == int(map_idx in (1, 3))
        assert variant.skip == int(map_idx in (4, 5))
    entry_by_map_idx = _entry_by_map_idx(transition_map)
    assert entry_by_map_idx[1] is entry_by_map_idx[3]
    assert entry_by_map_idx[1] is entry_by_map_idx[4]
    assert entry_by_map_idx[1][2][0].skip == 1
    assert len(list(transition_map.entries())) == 2
    assert _map_text(transition_map) == """static const Item_Entry
Item_Entries[] = {
  { 1, 0, 0, Item_Post_R_NA },
  { 0, 0, 1, Item_Post_R_R0 }
};

static const uint8_t
Item_Map[] = {
  1, 0, 1, 0, 0, 0
};
"""


def test_transition_map_duplicate_keeps_a_conditional_skip_entry():
    # "BOOM" enables a variant of the skipped combinations, so their entry
    # states the Skip bit for one configuration alone.  A duplicate needs an
    # entry which states the Skip bit for every configuration.
    item = _duplicate_item("/duplicate-skip-variant", [
        _condition("A", ["Empty", "Other", "NonEmpty"]),
        _condition("B", ["Found", "NotFound"]),
    ], [{
        "enabled-by": True,
        "post-conditions": {
            "R": "R0",
        },
        "pre-conditions": {
            "A": ["Empty", "Other"],
            "B": _B_APPLICABLE,
        },
    }, {
        "enabled-by": True,
        "post-conditions": "SkipMe",
        "pre-conditions": {
            "A": ["NonEmpty"],
            "B": "all",
        },
    }, {
        "enabled-by": "BOOM",
        "post-conditions": {
            "R": "R1",
        },
        "pre-conditions": {
            "A": ["NonEmpty"],
            "B": "all",
        },
    }], _SKIP_REASONS)

    transition_map = TransitionMap(item)
    entry_by_map_idx = _entry_by_map_idx(transition_map)
    assert entry_by_map_idx[1] is entry_by_map_idx[3]
    assert entry_by_map_idx[1] is not entry_by_map_idx[4]
    assert len(list(transition_map.entries())) == 3
    assert _map_text(transition_map) == """static const Item_Entry
Item_Entries[] = {
  { 0, 0, 1, Item_Post_R_R0 },
  { 1, 0, 0, Item_Post_R_NA },
#if defined(BOOM)
  { 0, 0, 0, Item_Post_R_R1 }
#else
  { 1, 0, 0, Item_Post_R_NA }
#endif
};

static const uint8_t
Item_Map[] = {
  0, 1, 0, 1, 2, 2
};
"""


def test_transition_map_duplicate_of_one_pre_condition():
    # The one pre-condition of the item is never applicable, so every state
    # of it arranges the same input.  The item runs once.
    item = _duplicate_item("/duplicate-one", [
        _condition("A", ["A0", "A1", "A2"]),
    ], [{
        "enabled-by": True,
        "post-conditions": {
            "R": "R0",
        },
        "pre-conditions": {
            "A": {
                "not-applicable": True,
            },
        },
    }])

    transition_map = TransitionMap(item)
    variants = dict(transition_map.get_variants([]))
    assert [variant.duplicate
            for _, variant in sorted(variants.items())] == [0, 1, 1]
    assert _map_text(transition_map) == """static const Item_Entry
Item_Entries[] = {
  { 1, 0, Item_Post_R_NA },
  { 0, 1, Item_Post_R_R0 }
};

static const uint8_t
Item_Map[] = {
  1, 0, 0
};
"""


def test_transition_map_duplicate_which_every_configuration_skips():
    # A skip reason documents the two combinations which A = "Empty" holds.
    # They run nowhere, so they keep the entry of the skipped combinations and
    # the item holds no duplicate.
    item = _duplicate_item("/duplicate-skipped", [
        _condition("A", ["Empty", "NonEmpty"]),
        _condition("B", ["Found", "NotFound"]),
    ], [{
        "enabled-by": True,
        "post-conditions": "SkipMe",
        "pre-conditions": {
            "A": ["Empty"],
            "B": _B_APPLICABLE,
        },
    }, {
        "enabled-by": True,
        "post-conditions": {
            "R": "R0",
        },
        "pre-conditions": {
            "A": ["NonEmpty"],
            "B": "all",
        },
    }], _SKIP_REASONS)

    transition_map = TransitionMap(item)
    assert not transition_map.has_duplicate()
    variants = dict(transition_map.get_variants([]))
    for map_idx, variant in variants.items():
        assert variant.duplicate == 0
        assert variant.skip == int(map_idx < 2)
    entry_by_map_idx = _entry_by_map_idx(transition_map)
    assert entry_by_map_idx[0] is entry_by_map_idx[1]
    assert _map_text(transition_map) == """static const Item_Entry
Item_Entries[] = {
  { 1, 0, 1, Item_Post_R_NA },
  { 0, 0, 0, Item_Post_R_R0 }
};

static const uint8_t
Item_Map[] = {
  0, 0, 1, 1
};
"""


def _runtime_skip_item(uid, b_applicable):
    # The state "Empty" of A skips at runtime.
    pre_conditions = [
        _condition("A", ["Empty", "NonEmpty"]),
        _condition("B", ["Found", "NotFound"]),
    ]
    pre_conditions[0]["states"][0]["test-code"] = "${.:skip}"
    return _duplicate_item(uid, pre_conditions, [{
        "enabled-by": True,
        "post-conditions": {
            "R": "R0",
        },
        "pre-conditions": {
            "A": {
                "applicable": {
                    "pre-conditions": {
                        "B": "Found",
                    },
                },
            },
            "B": b_applicable,
        },
    }])


def test_transition_map_duplicate_with_runtime_skip_of_a_na_condition():
    # A is not applicable where B = "NotFound", so map index 3 repeats the run
    # of map index 1.  The runtime skip of A = "Empty" at map index 0 leaves
    # map index 1 in the loop of the test case.  Map index 3 runs.
    item = _runtime_skip_item("/duplicate-runtime-skip-na", "all")
    transition_map = TransitionMap(item)
    assert not transition_map.has_duplicate()
    variants = dict(transition_map.get_variants([]))
    assert variants[1].pre_cond_na == variants[3].pre_cond_na == (1, 0)
    for variant in variants.values():
        assert variant.duplicate == 0


def test_transition_map_duplicate_with_runtime_skip_of_another_condition():
    # The state "Empty" of A skips at runtime.  A is always applicable, so a
    # combination with this state skips itself.  B is not applicable where A
    # = "Empty" or A = "NonEmpty", so map index 1 repeats the run of map index
    # 0 and map index 3 repeats the run of map index 2.
    item = _runtime_skip_item("/duplicate-runtime-skip", {
        "not-applicable": True,
    })
    item["transition-map"][0]["pre-conditions"]["A"] = "all"
    transition_map = TransitionMap(item)
    assert transition_map.has_duplicate()
    variants = dict(transition_map.get_variants([]))
    assert [variant.duplicate
            for _, variant in sorted(variants.items())] == [0, 1, 0, 1]


def test_validation_invalid_actions(caplog, tmpdir):
    item_cache = EmptyItemCache(SpecWareTypeProvider({}))
    validation_config = {
        "option-expressions": OPTION_EXPRESSIONS,
        "base-directory-map": [{
            "source": "/foobar/spec",
            "target": tmpdir
        }]
    }
    spdx = "CC-BY-SA-4.0 OR BSD-2-Clause"
    copyright = "Copyright (C) 2021 John Doe"
    action_data = {
        "SPDX-License-Identifier":
        spdx,
        "copyrights": [copyright],
        "enabled-by":
        True,
        "functional-type":
        "action",
        "links": [],
        "post-conditions": [{
            "name": "X",
            "states": [],
            "test-epilogue": None,
            "test-prologue": None,
        }],
        "pre-conditions": [{
            "name": "A",
            "states": [],
            "test-epilogue": None,
            "test-prologue": None,
        }],
        "rationale":
        None,
        "requirement-type":
        "functional",
        "skip-reasons": {},
        "test-action":
        None,
        "test-brief":
        None,
        "test-cleanup":
        None,
        "test-context": [],
        "test-context-support":
        None,
        "test-description":
        None,
        "test-header":
        None,
        "test-includes": [],
        "test-local-includes": [],
        "test-name":
        "A",
        "test-prepare":
        None,
        "test-setup":
        None,
        "test-stop":
        None,
        "test-support":
        None,
        "test-target":
        "a.c",
        "test-teardown":
        None,
        "text":
        None,
        "transition-map": [{
            "enabled-by": True,
            "post-conditions": {
                "X": "X0",
            },
            "pre-conditions": {
                "A": "all"
            },
        }],
        "type":
        "requirement",
    }
    _add_item(item_cache, "/a", action_data, "requirement/functional/action")
    generate_validation(validation_config, item_cache, code_context())
    assert ("the source file 'a.c' is not a source file of an "
            "item of type 'build/test-program'") in get_and_clear_log(caplog)
    test_program_data = {
        "SPDX-License-Identifier": spdx,
        "copyrights": [copyright],
        "build-type": "test-program",
        "enabled-by": True,
        "links": [],
        "source": ["a.c"],
        "type": "build",
    }
    _add_item(item_cache, "/tp", test_program_data, "build/test-program")
    match = "pre-condition 'A' of spec:/a has no states"
    with pytest.raises(ValueError, match=match):
        generate_validation(validation_config, item_cache, code_context())
    action_data["pre-conditions"][0]["states"] = [{
        "name": "A0",
        "test-code": "/* Code */",
        "text": None
    }]
    match = ("transition map descriptor 0 of spec:/a refers to non-existent "
             "post-condition state 'X0'")
    with pytest.raises(ValueError, match=match):
        generate_validation(validation_config, item_cache, code_context())
    action_data["post-conditions"][0]["states"] = [{
        "name": "X0",
        "test-code": "/* Code */",
        "text": None
    }]
    action_data["transition-map"][0]["pre-conditions"]["A"] = ["a"]
    match = ("transition map descriptor 0 of spec:/a refers to non-existent "
             "state 'a' of pre-condition 'A'")
    with pytest.raises(ValueError, match=match):
        generate_validation(validation_config, item_cache, code_context())
    action_data["transition-map"][0]["pre-conditions"]["A"] = ["A0"]
    action_data["transition-map"].append({
        "enabled-by": True,
        "post-conditions": {
            "X": "X0",
        },
        "pre-conditions": {
            "A": "all"
        },
    })
    match = ("transition map descriptor 1 of spec:/a duplicates pre-condition "
             "set {A=A0} defined by transition map descriptor 0")
    with pytest.raises(ValueError, match=match):
        generate_validation(validation_config, item_cache, code_context())
    action_data["transition-map"][1]["pre-conditions"]["A"] = ["A1"]
    action_data["pre-conditions"][0]["states"].append({
        "name": "A1",
        "test-code": "/* Code */",
        "text": None
    })
    action_data["pre-conditions"][0]["states"].append({
        "name": "A2",
        "test-code": "/* Code */",
        "text": None
    })
    match = ("transition map of spec:/a contains no default entry "
             "for pre-condition set {A=A2}")
    with pytest.raises(ValueError, match=match):
        generate_validation(validation_config, item_cache, code_context())
    action_data["transition-map"][0]["enabled-by"] = False
    match = ("transition map descriptor 0 of spec:/a is the first "
             "variant for {A=A0} and it is not enabled by default")
    with pytest.raises(ValueError, match=match):
        generate_validation(validation_config, item_cache, code_context())
    action_data["transition-map"][0]["enabled-by"] = True
    action_data["transition-map"][-1]["post-conditions"]["X"] = []
    match = ("cannot determine state for post-condition 'X' of transition map "
             "descriptor 1 of spec:/a for pre-condition set {A=A1}")
    with pytest.raises(ValueError, match=match):
        generate_validation(validation_config, item_cache, code_context())


def test_get_affected_targets(tmpdir):
    item_cache = create_item_cache(tmpdir, "spec-validation")

    assert get_affected_targets(item_cache, set()) == set()

    # A test case contributes to the source file of its test target.
    assert get_affected_targets(item_cache, {"/tc2"}) == {"tc12.c"}
    assert get_affected_targets(item_cache,
                                {"/tc3", "/ts"}) == {"tc34.c", "ts.c"}

    # An action requirement is reached from the test cases which validate it.
    assert get_affected_targets(item_cache, {"/directive"}) == {"tc12.c"}

    # A test program provides the base directory and the source files of the
    # test source files.
    assert get_affected_targets(item_cache, {"/tp"}) == {
        "action2.c", "action3.c", "action4.c", "tc12.c", "tc34.c", "ts.c"
    }

    # An item which contributes to no test source file at all.
    assert get_affected_targets(item_cache, {"/obj"}) == set()

    # A disabled item contributes to no test source file, in particular its
    # test target is unknown to generate_validation().
    assert get_affected_targets(item_cache, {"/tc-disabled"}) == set()


def _skip_function(state_names_by_condition):
    # pylint: disable=protected-access
    from specware.validation import _ActionRequirementTestItem
    item_cache = EmptyItemCache(SpecWareTypeProvider({}))
    item = _add_item(
        item_cache, "/skip", {
            "post-conditions": [_condition("R", ["R0"])],
            "pre-conditions": [
                _condition(name, state_names)
                for name, state_names in state_names_by_condition
            ],
            "skip-reasons": {},
            "test-context": [],
            "test-header":
            None,
            "transition-map": [],
        }, "requirement/functional/action")
    content = CContent(code_context())
    _ActionRequirementTestItem(item)._add_skip(content)
    return str(content)


def test_skip_function_with_one_pre_condition():
    assert _skip_function([("A", ["A0", "A1"])
                           ]) == """static const uint8_t Skip_Weights[] = {
  1
};

static void Skip_Skip( Skip_Context *ctx, size_t index )
{
  (void) ctx;
  (void) index;
}
"""


def test_skip_function_with_two_pre_conditions():
    assert _skip_function([("A", ["A0", "A1"]), ("B", ["B0", "B1"])
                           ]) == """static const uint8_t Skip_Weights[] = {
  2, 1
};

static void Skip_Skip( Skip_Context *ctx, size_t index )
{
  switch ( index + 1 ) {
    case 1:
      ctx->Map.pcs[ 1 ] = Skip_Pre_B_NA - 1;
      break;
  }
}
"""


def test_validation_representatives(tmpdir):
    base_directory = os.path.join(tmpdir, "base")
    validation_config = {
        "option-expressions":
        OPTION_EXPRESSIONS,
        "base-directory-map": [{
            "source":
            os.path.normpath(
                os.path.join(os.path.dirname(__file__), "spec-validation")),
            "target":
            base_directory
        }]
    }
    item_cache = create_item_cache(tmpdir, "spec-validation")
    augment_with_test_case_links(item_cache)
    generate_validation(validation_config, item_cache, code_context())
    with open(os.path.join(base_directory, "action4.c"), "r") as src:
        content = """/* SPDX-License-Identifier: BSD-2-Clause */

/**
 * @file
 *
 * @ingroup Action4
 */

/*
 * Copyright (C) 2026 embedded brains GmbH & Co. KG
 *
 * Redistribution and use in source and binary forms, with or without
 * modification, are permitted provided that the following conditions
 * are met:
 * 1. Redistributions of source code must retain the above copyright
 *    notice, this list of conditions and the following disclaimer.
 * 2. Redistributions in binary form must reproduce the above copyright
 *    notice, this list of conditions and the following disclaimer in the
 *    documentation and/or other materials provided with the distribution.
 *
 * THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
 * AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
 * IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
 * ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE
 * LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR
 * CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
 * SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
 * INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
 * CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
 * ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
 * POSSIBILITY OF SUCH DAMAGE.
 */

/*
 * This file was automatically generated.  Do not edit it.
 */

#ifdef HAVE_CONFIG_H
#include "config.h"
#endif

#include <rtems/test.h>

/**
 * @defgroup Action4 spec:/action4
 *
 * @ingroup Ts
 *
 * @brief Tests the action requirement.
 *
 * @{
 */

typedef enum {
  Action4_Pre_Value_Zero,
  Action4_Pre_Value_Positive,
  Action4_Pre_Value_NA
} Action4_Pre_Value;

typedef enum {
  Action4_Pre_Object_Valid,
  Action4_Pre_Object_Invalid,
  Action4_Pre_Object_NA
} Action4_Pre_Object;

typedef enum {
  Action4_Pre_Mode_Fast,
  Action4_Pre_Mode_Slow,
  Action4_Pre_Mode_NA
} Action4_Pre_Mode;

typedef enum {
  Action4_Post_Status_Ok,
  Action4_Post_Status_Error,
  Action4_Post_Status_NA
} Action4_Post_Status;

typedef struct {
  uint8_t Skip : 1;
  uint8_t Pre_Value_NA : 1;
  uint8_t Pre_Object_NA : 1;
  uint8_t Pre_Mode_NA : 1;
  uint8_t Post_Status : 2;
} Action4_Entry;

/**
 * @brief Test context for spec:/action4 test case.
 */
typedef struct {
  uint32_t value;

  int sign;

  int object;

  int depth;

  int fast;

  struct {
    /**
     * @brief This member defines the pre-condition states for the next action.
     */
    size_t pcs[ 3 ];

    /**
     * @brief This member defines the representative index for the next action.
     */
    size_t rep;

    /**
     * @brief If this member is true, then the current run of the
     *   representatives should be skipped.
     */
    bool skip_rep;

    /**
     * @brief This member records the representatives which ran.
     */
    bool rep_ran[ 13 ];

    /**
     * @brief If this member is true, then the test action loop is executed.
     */
    bool in_action_loop;

    /**
     * @brief This member contains the next transition map index.
     */
    size_t index;

    /**
     * @brief This member contains the current transition map entry.
     */
    Action4_Entry entry;

    /**
     * @brief If this member is true, then the current transition variant
     *   should be skipped.
     */
    bool skip;
  } Map;
} Action4_Context;

static Action4_Context
  Action4_Instance;

static const char * const Action4_PreDesc_Value[] = {
  "Zero",
  "PositiveOne",
  "PositiveMax",
  "NA"
};

static const char * const Action4_PreDesc_Object[] = {
  "ValidFirst",
  "ValidLast",
  "Invalid",
  "NA"
};

static const char * const Action4_PreDesc_Mode[] = {
  "FastFlat",
  "FastDeep",
  "FastNested",
  "Slow",
  "NA"
};

static const char * const * const Action4_PreDesc[] = {
  Action4_PreDesc_Value,
  Action4_PreDesc_Object,
  Action4_PreDesc_Mode,
  NULL
};

typedef enum {
  Action4_Pre_Value_Positive_One,
  Action4_Pre_Value_Positive_Max
} Action4_Pre_Value_Positive_Rep;

typedef enum {
  Action4_Pre_Object_Valid_First,
  Action4_Pre_Object_Valid_Last
} Action4_Pre_Object_Valid_Rep;

typedef enum {
  Action4_Pre_Mode_Fast_Flat,
  Action4_Pre_Mode_Fast_Deep,
  Action4_Pre_Mode_Fast_Nested
} Action4_Pre_Mode_Fast_Rep;

static const uint8_t Action4_PreRepOffset_Value[] = {
  0, 1, 3, 4
};

static const uint8_t Action4_PreRepOffset_Object[] = {
  0, 2, 3, 4
};

static const uint8_t Action4_PreRepOffset_Mode[] = {
  0, 3, 4, 5
};

static const uint8_t * const Action4_PreRepOffset[] = {
  Action4_PreRepOffset_Value,
  Action4_PreRepOffset_Object,
  Action4_PreRepOffset_Mode
};

static size_t Action4_GetRepresentativeCountOf(
  const Action4_Context *ctx,
  size_t                 index
)
{
  const uint8_t *offsets;
  size_t state;

  offsets = Action4_PreRepOffset[ index ];
  state = ctx->Map.pcs[ index ];

  return offsets[ state + 1 ] - offsets[ state ];
}

static size_t Action4_GetProductCount_0( const Action4_Context *ctx )
{
  return Action4_GetRepresentativeCountOf( ctx, 0 ) *
    Action4_GetRepresentativeCountOf( ctx, 2 );
}

static size_t Action4_GetRepresentative(
  const Action4_Context *ctx,
  size_t                 index
)
{
  size_t rep;
  size_t count;

  rep = ctx->Map.rep;

  switch ( index ) {
    case 0:
      count = Action4_GetProductCount_0( ctx );

      if ( rep >= count ) {
        rep = count - 1;
      }

      return rep / Action4_GetRepresentativeCountOf( ctx, 2 );

    case 2:
      count = Action4_GetProductCount_0( ctx );

      if ( rep >= count ) {
        rep = count - 1;
      }

      return rep % Action4_GetRepresentativeCountOf( ctx, 2 );

    default:
      break;
  }

  count = Action4_GetRepresentativeCountOf( ctx, index );

  if ( rep < count ) {
    return rep;
  }

  return count - 1;
}

static size_t Action4_GetRepresentativeCount( const Action4_Context *ctx )
{
  size_t count;
  size_t i;

  count = 1;

  for ( i = 0; i < 3; ++i ) {
    size_t count_of_condition;

    count_of_condition = Action4_GetRepresentativeCountOf( ctx, i );

    if ( count_of_condition > count ) {
      count = count_of_condition;
    }
  }

  if ( Action4_GetProductCount_0( ctx ) > count ) {
    count = Action4_GetProductCount_0( ctx );
  }

  return count;
}

static Action4_Pre_Value_Positive_Rep
Action4_Pre_Value_Positive_GetRepresentative( const Action4_Context *ctx )
{
  return ( Action4_Pre_Value_Positive_Rep ) Action4_GetRepresentative( ctx, 0 );
}

static Action4_Pre_Object_Valid_Rep Action4_Pre_Object_Valid_GetRepresentative(
  const Action4_Context *ctx
)
{
  return ( Action4_Pre_Object_Valid_Rep ) Action4_GetRepresentative( ctx, 1 );
}

static Action4_Pre_Mode_Fast_Rep Action4_Pre_Mode_Fast_GetRepresentative(
  const Action4_Context *ctx
)
{
  return ( Action4_Pre_Mode_Fast_Rep ) Action4_GetRepresentative( ctx, 2 );
}

static const uint8_t Action4_PreRepBase[] = {
  0, 4, 8
};

static const uint8_t Action4_PreRepStates[] = {
  2, 2, 2
};

static void Action4_ResetRepresentatives( Action4_Context *ctx )
{
  size_t i;

  for ( i = 0; i < 13; ++i ) {
    ctx->Map.rep_ran[ i ] = false;
  }
}

static void Action4_MarkRepresentatives( Action4_Context *ctx )
{
  size_t i;

  if ( ctx->Map.skip_rep ) {
    return;
  }

  for ( i = 0; i < 3; ++i ) {
    size_t rep;

    rep = Action4_PreRepBase[ i ] + Action4_PreRepOffset[ i ][ ctx->Map.pcs[ i ] ] + Action4_GetRepresentative( ctx, i );
    ctx->Map.rep_ran[ rep ] = true;
  }
}

static void Action4_CheckRepresentatives( const Action4_Context *ctx )
{
  size_t i;

  for ( i = 0; i < 3; ++i ) {
    const uint8_t *offsets;
    const bool *ran;
    size_t state;

    offsets = Action4_PreRepOffset[ i ];
    ran = &ctx->Map.rep_ran[ Action4_PreRepBase[ i ] ];

    for ( state = 0; state < Action4_PreRepStates[ i ]; ++state ) {
      size_t k;
      bool any;

      any = false;

      for ( k = offsets[ state ]; k < offsets[ state + 1 ]; ++k ) {
        any = any || ran[ k ];
      }

      if ( any ) {
        for ( k = offsets[ state ]; k < offsets[ state + 1 ]; ++k ) {
          T_quiet_true(
            ran[ k ],
            "representative %s did not run",
            Action4_PreDesc[ i ][ k ]
          );
        }
      }
    }
  }
}

static void Action4_Pre_Value_Prepare(
  Action4_Context  *ctx,
  Action4_Pre_Value state
)
{
  switch ( state ) {
    case Action4_Pre_Value_Zero: {
      /*
       * While the value is zero.
       */
      ctx->value = 0;
      break;
    }

    case Action4_Pre_Value_Positive: {
      /*
       * While the value is greater than zero.
       */
      switch ( Action4_Pre_Value_Positive_GetRepresentative( ctx ) ) {
        case Action4_Pre_Value_Positive_One: {
          ctx->value = 1;
          break;
        }

        case Action4_Pre_Value_Positive_Max: {
          ctx->value = UINT32_MAX;
          break;
        }
      }

      ctx->sign = 1;
      break;
    }

    case Action4_Pre_Value_NA:
      break;
  }
}

static void Action4_Pre_Object_Prepare(
  Action4_Context   *ctx,
  Action4_Pre_Object state
)
{
  switch ( state ) {
    case Action4_Pre_Object_Valid: {
      /*
       * While the object is valid.
       */
      switch ( Action4_Pre_Object_Valid_GetRepresentative( ctx ) ) {
        case Action4_Pre_Object_Valid_First: {
          ctx->object = 1;
          break;
        }

        case Action4_Pre_Object_Valid_Last: {
          ctx->object = 3;
          break;
        }
      }
      break;
    }

    case Action4_Pre_Object_Invalid: {
      /*
       * While the object is invalid.
       */
      ctx->Map.skip = true;
      break;
    }

    case Action4_Pre_Object_NA:
      break;
  }
}

static void Action4_Pre_Mode_Prepare(
  Action4_Context *ctx,
  Action4_Pre_Mode state
)
{
  switch ( state ) {
    case Action4_Pre_Mode_Fast: {
      /*
       * While the mode is fast.
       */
      switch ( Action4_Pre_Mode_Fast_GetRepresentative( ctx ) ) {
        case Action4_Pre_Mode_Fast_Flat: {
          ctx->depth = 0;
          break;
        }

        case Action4_Pre_Mode_Fast_Deep: {
          ctx->depth = 1;
          break;
        }

        case Action4_Pre_Mode_Fast_Nested: {
          ctx->depth = 2;

          if ( ctx->value == 1 ) {
            ctx->Map.skip_rep = true;
          }
          break;
        }
      }

      ctx->fast = 1;
      break;
    }

    case Action4_Pre_Mode_Slow: {
      /*
       * While the mode is slow.
       */
      ctx->fast = 0;
      break;
    }

    case Action4_Pre_Mode_NA:
      break;
  }
}

static void Action4_Post_Status_Check( Action4_Post_Status state )
{
  switch ( state ) {
    case Action4_Post_Status_Ok: {
      /*
       * Text.
       */
      /* Post Ok */
      break;
    }

    case Action4_Post_Status_Error: {
      /*
       * Text.
       */
      /* Post Error */
      break;
    }

    case Action4_Post_Status_NA:
      break;
  }
}

static void Action4_Action( void )
{
  /* Action */
}

/* clang-format off */

static const Action4_Entry
Action4_Entries[] = {
  { 0, 0, 0, 0, Action4_Post_Status_Error },
  { 0, 0, 0, 0, Action4_Post_Status_Ok }
};

static const uint8_t
Action4_Map[] = {
  0, 0, 0, 0, 1, 1, 1, 1
};

/* clang-format on */

static size_t Action4_Scope( void *arg, char *buf, size_t n )
{
  Action4_Context *ctx;

  ctx = arg;

  if ( ctx->Map.in_action_loop ) {
    size_t pcd[ 3 ];
    size_t i;

    for ( i = 0; i < 3; ++i ) {
      pcd[ i ] = Action4_PreRepOffset[ i ][ ctx->Map.pcs[ i ] ] + Action4_GetRepresentative( ctx, i );
    }

    return T_get_scope( Action4_PreDesc, buf, n, pcd );
  }

  return 0;
}

static T_fixture Action4_Fixture = {
  .setup = NULL,
  .stop = NULL,
  .teardown = NULL,
  .scope = Action4_Scope,
  .initial_context = &Action4_Instance
};

static const uint8_t Action4_Weights[] = {
  4, 2, 1
};

static void Action4_Skip( Action4_Context *ctx, size_t index )
{
  switch ( index + 1 ) {
    case 1:
      ctx->Map.pcs[ 1 ] = Action4_Pre_Object_NA - 1;
      /* Fall through */
    case 2:
      ctx->Map.pcs[ 2 ] = Action4_Pre_Mode_NA - 1;
      break;
  }
}

static inline Action4_Entry Action4_PopEntry( Action4_Context *ctx )
{
  size_t index;

  if ( ctx->Map.skip ) {
    size_t i;

    ctx->Map.skip = false;
    index = 0;

    for ( i = 0; i < 3; ++i ) {
      index += Action4_Weights[ i ] * ctx->Map.pcs[ i ];
    }
  } else {
    index = ctx->Map.index;
  }

  ctx->Map.index = index + 1;

  return Action4_Entries[
    Action4_Map[ index ]
  ];
}

static void Action4_TestVariant( Action4_Context *ctx )
{
  Action4_Pre_Value_Prepare( ctx, ctx->Map.pcs[ 0 ] );
  Action4_Pre_Object_Prepare( ctx, ctx->Map.pcs[ 1 ] );

  if ( ctx->Map.skip ) {
    Action4_Skip( ctx, 1 );
    return;
  }

  Action4_Pre_Mode_Prepare( ctx, ctx->Map.pcs[ 2 ] );

  if ( ctx->Map.skip_rep ) {
    return;
  }

  Action4_Action();
  Action4_Post_Status_Check( ctx->Map.entry.Post_Status );
}

/**
 * @fn void T_case_body_Action4( void )
 */
T_TEST_CASE_FIXTURE( Action4, &Action4_Fixture )
{
  Action4_Context *ctx;

  ctx = T_fixture_context();
  ctx->Map.in_action_loop = true;
  ctx->Map.index = 0;
  ctx->Map.skip = false;
  Action4_ResetRepresentatives( ctx );

  for (
    ctx->Map.pcs[ 0 ] = Action4_Pre_Value_Zero;
    ctx->Map.pcs[ 0 ] < Action4_Pre_Value_NA;
    ++ctx->Map.pcs[ 0 ]
  ) {
    for (
      ctx->Map.pcs[ 1 ] = Action4_Pre_Object_Valid;
      ctx->Map.pcs[ 1 ] < Action4_Pre_Object_NA;
      ++ctx->Map.pcs[ 1 ]
    ) {
      for (
        ctx->Map.pcs[ 2 ] = Action4_Pre_Mode_Fast;
        ctx->Map.pcs[ 2 ] < Action4_Pre_Mode_NA;
        ++ctx->Map.pcs[ 2 ]
      ) {
        ctx->Map.entry = Action4_PopEntry( ctx );

        for (
          ctx->Map.rep = 0;
          ctx->Map.rep < Action4_GetRepresentativeCount( ctx );
          ++ctx->Map.rep
        ) {
          ctx->Map.skip_rep = false;
          Action4_TestVariant( ctx );

          if ( ctx->Map.skip ) {
            break;
          }

          Action4_MarkRepresentatives( ctx );
        }
      }
    }
  }

  Action4_CheckRepresentatives( ctx );
}

/** @} */
"""
        assert content == src.read()


def _representatives_item(post_representatives):
    item_cache = EmptyItemCache(SpecWareTypeProvider({}))
    pre_condition = _condition("A", ["A0", "A1"])
    pre_condition["states"][1]["representatives"] = [{
        "name": "X",
        "test-code": None
    }, {
        "name": "Y",
        "test-code": None
    }]
    post_condition = _condition("R", ["R0"])
    post_condition["states"][0]["representatives"] = post_representatives
    return _add_item(
        item_cache, "/rep", {
            "post-conditions": [post_condition],
            "pre-conditions": [pre_condition],
            "skip-reasons": {},
            "test-context": [],
            "test-header":
            None,
            "test-prepare":
            None,
            "test-cleanup":
            None,
            "transition-map": [{
                "enabled-by": True,
                "post-conditions": {
                    "R": "R0"
                },
                "pre-conditions": {
                    "A": "all"
                }
            }],
        }, "requirement/functional/action")


def test_validation_representatives_without_skip():
    # pylint: disable=protected-access
    from specware.validation import _ActionRequirementTestItem
    item = _representatives_item(None)
    content = CContent(code_context())
    _ActionRequirementTestItem(item)._add_loop_body(content,
                                                    TransitionMap(item))
    assert str(content) == """ctx->Map.entry = Rep_PopEntry( ctx );

for (
  ctx->Map.rep = 0;
  ctx->Map.rep < Rep_GetRepresentativeCount( ctx );
  ++ctx->Map.rep
) {
  ctx->Map.skip_rep = false;
  Rep_TestVariant( ctx );

  Rep_MarkRepresentatives( ctx );
}
"""


def test_validation_representatives_of_post_condition_state():
    # pylint: disable=protected-access
    from specware.validation import _ActionRequirementTestItem
    item = _representatives_item([{"name": "Z", "test-code": None}])
    match = ("post-condition state 'R/R0' of item '/rep' shall have no "
             "representatives")
    with pytest.raises(ValueError, match=match):
        _ActionRequirementTestItem(item)


def test_validation_state_without_test_code_and_representatives():
    # pylint: disable=protected-access
    from specware.validation import _ActionRequirementTestItem
    item = _representatives_item(None)
    item["pre-conditions"][0]["states"][0]["test-code"] = None
    match = ("pre-condition state 'A/A0' of item '/rep' shall have test code "
             "or representatives")
    with pytest.raises(ValueError, match=match):
        _ActionRequirementTestItem(item)


def test_validation_representative_count_limit():
    # pylint: disable=protected-access
    from specware.validation import _ActionRequirementTestItem
    item = _representatives_item(None)
    item["pre-conditions"][0]["states"][1]["representatives"] = [{
        "name":
        f"R{i}",
        "test-code":
        None
    } for i in range(1025)]
    match = ("pre-condition state 'A/A1' of item '/rep' has 1025 "
             "representatives, the limit is 1024")
    with pytest.raises(ValueError, match=match):
        _ActionRequirementTestItem(item)


def test_validation_scope_length_limit():
    # pylint: disable=protected-access
    from specware.validation import _ActionRequirementTestItem
    item = _representatives_item(None)
    item["pre-conditions"][0]["states"][1]["representatives"][0][
        "name"] = 130 * "N"
    match = ("the scope of item '/rep' has up to 133 characters, the limit "
             "is 128")
    with pytest.raises(ValueError, match=match):
        _ActionRequirementTestItem(item)


def test_validation_scope_name_collision():
    # pylint: disable=protected-access
    from specware.validation import _ActionRequirementTestItem
    item = _representatives_item(None)
    item["pre-conditions"][0]["states"][0]["name"] = "A1X"
    match = ("pre-condition 'A' of item '/rep' names 'A1X' more than once in "
             "the scope")
    with pytest.raises(ValueError, match=match):
        _ActionRequirementTestItem(item)


def _product_item(products):
    item = _representatives_item(None)
    many = [{"name": f"R{i}", "test-code": None} for i in range(3)]
    for name in ("B", "C"):
        condition = _condition(name, [f"{name}0"])
        condition["states"][0]["representatives"] = many
        item["pre-conditions"].append(condition)
    item["transition-map"][0]["pre-conditions"].update({
        "B": "all",
        "C": "all"
    })
    item["representative-products"] = products
    return item


def test_validation_representative_product():
    # pylint: disable=protected-access
    from specware.validation import _ActionRequirementTestItem
    item = _product_item([["A", "B", "C"]])
    content = CContent(code_context())
    _ActionRequirementTestItem(item)._add_representative_support(content)
    text = str(content)
    assert """    case 0:
      count = Rep_GetProductCount_0( ctx );

      if ( rep >= count ) {
        rep = count - 1;
      }

      return rep / ( Rep_GetRepresentativeCountOf( ctx, 1 ) * Rep_GetRepresentativeCountOf( ctx, 2 ) );
""" in text
    assert "return ( rep / Rep_GetRepresentativeCountOf( ctx, 2 ) ) % " \
        "Rep_GetRepresentativeCountOf( ctx, 1 );" in text
    assert "return rep % Rep_GetRepresentativeCountOf( ctx, 2 );" in text


@pytest.mark.parametrize("products, match", [
    ([["A"]], "representative product 0 of item '/rep' shall name at least "
     "two pre-conditions"),
    ([["A", "X"]], "representative product 0 of item '/rep' names the "
     "unknown pre-condition 'X'"),
    ([["A", "B"], ["B", "C"]], "pre-condition 'B' of item '/rep' is in more "
     "than one representative product"),
])
def test_validation_representative_product_errors(products, match):
    # pylint: disable=protected-access
    from specware.validation import _ActionRequirementTestItem
    with pytest.raises(ValueError, match=match):
        _ActionRequirementTestItem(_product_item(products))


def test_validation_representative_product_limit():
    # pylint: disable=protected-access
    from specware.validation import _ActionRequirementTestItem
    item = _product_item([["A", "B"]])
    many = [{"name": f"R{i}", "test-code": None} for i in range(40)]
    item["pre-conditions"][0]["states"][1]["representatives"] = many
    item["pre-conditions"][1]["states"][0]["representatives"] = many
    match = ("representative product 0 of item '/rep' has up to 1600 "
             "combinations, the limit is 1024")
    with pytest.raises(ValueError, match=match):
        _ActionRequirementTestItem(item)


def test_validation_representatives_without_product():
    # pylint: disable=protected-access
    from specware.validation import _ActionRequirementTestItem
    item = _representatives_item(None)
    content = CContent(code_context())
    _ActionRequirementTestItem(item)._add_representative_support(content)
    assert """  if ( ctx->Map.rep < count ) {
    return ctx->Map.rep;
  }

  return count - 1;
""" in str(content)


def _brief_of_action(item_cache, uid, test_brief, functions):
    for name in functions:
        _add_item(item_cache, f"/{name}", {
            "enabled-by": True,
            "links": [],
            "name": name
        }, "interface/function")
    item = _add_item(
        item_cache, uid, {
            "links": [{
                "role": "interface-function",
                "uid": f"/{name}"
            } for name in functions],
            "enabled-by":
            True,
            "post-conditions": [],
            "pre-conditions": [],
            "test-brief":
            test_brief
        }, "requirement/functional/action")
    item_cache.initialize_links(list(item_cache.keys()))
    return _ActionRequirementTestItem(item).brief


def test_action_requirement_test_brief():
    item_cache = EmptyItemCache(SpecWareTypeProvider({}))
    assert _brief_of_action(item_cache, "/a", "Brief.", []) == "Brief."
    assert _brief_of_action(item_cache, "/b", None,
                            []) == "Tests the action requirement."
    assert _brief_of_action(item_cache, "/c", None,
                            ["f"]) == "Tests the action requirement of f()."
    assert _brief_of_action(
        item_cache, "/d", None,
        ["g", "h", "i"]) == "Tests the action requirement of g(), h() and i()."
