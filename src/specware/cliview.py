# SPDX-License-Identifier: BSD-2-Clause
""" Provides a command line interface to view the specification. """

# Copyright (C) 2021, 2026 embedded brains GmbH & Co. KG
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

import argparse
import ast
import functools
import itertools
import sys
from typing import Any, Callable, Optional, Iterable

from specitems import (COL_SPAN, CommonMarkContent, Item, ItemCache,
                       ItemGetValueContext, ItemMapper, Link, MarkdownContent,
                       ROW_SPAN, SphinxContent, TextContent,
                       get_reference_work, reference_directories, yield_tasks)

from specware import (exit_on_config_file_error, open_tree,
                      augment_with_test_case_links, augment_with_test_links,
                      gather_api_items, gather_build_files,
                      get_register_bits_run, get_register_block_layout,
                      get_register_member_name, inspection_problems,
                      recursive_is_enabled, Transition, TransitionMap,
                      validate)

_DOC_FORMAT = {
    "commonmark": CommonMarkContent,
    "myst": MarkdownContent,
    "rest": SphinxContent,
}

_CHILD_ROLES = [
    "requirement-refinement", "interface-ingroup", "interface-ingroup-hidden",
    "interface-function", "glossary-member", "performance-runtime-limits",
    "test-case", "verification-member"
]

_PARENT_ROLES = [
    "function-implementation", "interface-enumerator",
    "interface-group-member", "performance-runtime-limits-provider",
    "test-timeouts", "verification-provider"
]

# The interface group membership and the interface placement are each defined
# by a pair of link roles which relate the items in opposite directions.  The
# view lists the items of a pair in the order of their UIDs, so the choice of
# the role does not change the tree.
_MEMBER_CHILD_ROLES = ["interface-ingroup", "interface-ingroup-hidden"]

_VIEW_CHILD_ROLES = [
    role for role in _CHILD_ROLES if role not in _MEMBER_CHILD_ROLES
]

_VIEW_PARENT_ROLES = [
    role for role in _PARENT_ROLES if role != "interface-group-member"
]


def _sorted_links(links: Iterable[Link]) -> list[Link]:
    return sorted(links, key=lambda link: link.item.uid)


def _get_value_dummy(_ctx: ItemGetValueContext) -> Any:
    return ""


def _info(item: Item) -> str:
    if not item.view.get("pre-qualified", True):
        return ", not-pre-qualified"
    if item.view.get("validated", True):
        return ""
    return ", not-validated"


_TEXT_ATTRIBUTES = [
    "brief",
    "description",
    "notes",
    "rationale",
    "test-brief",
    "test-description",
    "text",
]


def _substitute(item: Item, mapper: ItemMapper, prefix: str,
                data: Any) -> None:
    if isinstance(data, dict):
        for key, value in data.items():
            if key in _TEXT_ATTRIBUTES:
                mapper.substitute(value, item, prefix=prefix)
            else:
                _substitute(item, mapper, f"{prefix}/{key}", value)
    elif isinstance(data, list):
        for index, element in enumerate(data):
            _substitute(item, mapper, f"{prefix}[{index}]", element)


def _link_info(link: Optional[Link]) -> str:
    if link is None:
        return ""
    info = f", role={link.role}"
    for key in sorted(key for key in link.data if key not in ("role", "uid")):
        info += f", {key}={link[key]}"
    return info


def _visit_item(item: Item, mapper: ItemMapper, level: int,
                link: Optional[Link], validated_filter: str) -> bool:
    validated = item.view.get("validated", True)
    if validated_filter == "yes" and not validated:
        return False
    if validated_filter == "no" and validated:
        return False
    role_info = _link_info(link)
    print(
        f"{'  ' * level}{item.uid} (type={item.type}{role_info}{_info(item)})")
    for problem in inspection_problems(item):
        print(f"{'  ' * (level + 1)}{problem}")
    _substitute(item, mapper, "", item.data)
    return True


def _view_interface_placment(item: Item, mapper: ItemMapper, level: int,
                             validated_filter: str) -> None:
    for link in _sorted_links(
            itertools.chain(
                item.links_to_children("interface-placement"),
                item.links_to_parents(
                    ["interface-host", "register-block-host"]))):
        if _visit_item(link.item, mapper, level, link, validated_filter):
            _view_interface_placment(link.item, mapper, level + 1,
                                     validated_filter)


def _view(item: Item, mapper: ItemMapper, level: int, link: Optional[Link],
          validated_filter: str) -> None:
    if not _visit_item(item, mapper, level, link, validated_filter):
        return
    for link_2 in item.links_to_children("validation"):
        _visit_item(link_2.item, mapper, level + 1, link_2, validated_filter)
        for link_3 in link_2.item.links_to_children(
                "runtime-measurement-request"):
            _visit_item(link_3.item, mapper, level + 2, link_3,
                        validated_filter)
    for link_2 in item.links_to_children("requirement-disposition"):
        _visit_item(link_2.item, mapper, level + 1, link_2, validated_filter)
    # The cited work appears under the requirement which references it.  A
    # refinement of the requirement places it in the tree.
    for link_2 in item.links_to_parents("reference"):
        if _visit_item(link_2.item, mapper, level + 1, link_2,
                       validated_filter):
            for link_3 in link_2.item.links_to_parents("reference-location"):
                _visit_item(link_3.item, mapper, level + 2, link_3,
                            validated_filter)
    _view_interface_placment(item, mapper, level + 1, validated_filter)
    for link_2 in itertools.chain(
            item.links_to_children(_VIEW_CHILD_ROLES),
            _sorted_links(
                itertools.chain(
                    item.links_to_children(_MEMBER_CHILD_ROLES),
                    item.links_to_parents("interface-group-member"))),
            item.links_to_parents(_VIEW_PARENT_ROLES)):
        _view(link_2.item, mapper, level + 1, link_2, validated_filter)


def _validation_count(item: Item) -> int:
    """ Count the evidence items of an item. """
    return len(
        list(
            itertools.chain(item.children("validation"),
                            item.children("requirement-disposition"))))


def _no_enforcement(item_cache: ItemCache) -> None:
    """ List the enabled constraints which carry no enforcement attribute. """
    for item in sorted(item_cache.values()):
        if item["type"] == "constraint" and item.enabled and ("enforcement"
                                                              not in item):
            print(item.uid)


def _no_validation(item: Item, path: list[str]) -> list[str]:
    path_2 = path + [item.uid]
    leaf = _validation_count(item) == 0
    for child in item.children(_CHILD_ROLES):
        path_2 = _no_validation(child, path_2)
        leaf = False
    for parent in item.parents(_PARENT_ROLES):
        path_2 = _no_validation(parent, path_2)
        leaf = False
    if leaf and not item.view.get("validated", True):
        for index, component in enumerate(path_2):
            if component:
                print(f"{'  ' * index}{component}")
            path_2[index] = ""
    return path_2[:-1]


_REFINEMENTS = ["interface-function", "requirement-refinement"]

_GROUPS = ["requirement/non-functional/design-group", "interface/group"]


def _is_refinement(item: Item, other: Item) -> bool:
    for parent in item.parents(_REFINEMENTS):
        if parent == other:
            return True
        if _is_refinement(parent, other):
            return True
    return False


def _gather_design_components(item: Item, components: list[Item]) -> bool:
    if item.type in _GROUPS:
        components.append(item)
        return True
    if item.type.startswith("requirement"):
        for parent in item.parents("interface-function"):
            components.append(parent)
        for parent in item.parents("requirement-refinement"):
            _gather_design_components(parent, components)
        return True
    return False


def _design(item_cache: ItemCache) -> None:
    for item in item_cache.values():
        if not item.enabled:
            continue
        components: list[Item] = []
        if not _gather_design_components(item, components):
            continue
        compact: set[Item] = set()
        for component in components:
            for component_2 in components:
                if component != component_2:
                    if _is_refinement(component_2, component):
                        break
            else:
                compact.add(component)
        if compact:
            text = ", ".join(component.uid for component in compact)
        else:
            text = "N/A"
        print(f"{item.uid}\t{text}")


def _skip(transition_map: TransitionMap, variant: Transition) -> str:
    if variant.skip:
        return transition_map.skip_idx_to_name(variant.skip)
    if variant.duplicate:
        return "Duplicate"
    return " "


def _make_row(transition_map: TransitionMap, map_idx: int, variant: Transition,
              show_skip: bool) -> tuple[str, ...]:
    head = [str(map_idx), str(variant.desc_idx)]
    if show_skip:
        head.append(_skip(transition_map, variant))
    return tuple(
        itertools.chain(
            head, (transition_map.pre_co_idx_st_idx_to_st_name(co_idx, st_idx)
                   for co_idx, st_idx in enumerate(
                       transition_map.map_idx_to_pre_co_states(
                           map_idx, variant.pre_cond_na))),
            (transition_map.post_co_idx_st_idx_to_st_name(co_idx, st_idx)
             for co_idx, st_idx in enumerate(variant.post_cond))))


def _action_table(item: Item, show_skip: bool,
                  create_content: Callable[[], TextContent]) -> None:
    header = ["Entry", "Descriptor"]
    if show_skip:
        header.append("Skip")
    rows = [
        tuple(
            itertools.chain(header, (condition["name"]
                                     for condition in item["pre-conditions"]),
                            (condition["name"]
                             for condition in item["post-conditions"])))
    ]
    transition_map = TransitionMap(item, "N/A")
    for map_idx, variant in transition_map.get_variants(
            item.cache.enabled_set):
        if show_skip or not variant.skip:
            rows.append(_make_row(transition_map, map_idx, variant, show_skip))
    content = create_content()
    content.add_simple_table(rows)
    print(str(content))


def _states(transition_map: TransitionMap, co_idx: int,
            states: list[int]) -> str:
    return ", ".join(
        transition_map.pre_co_idx_st_idx_to_st_name(co_idx, st_idx)
        for st_idx in set(states))


def _action_compact_table(item: Item,
                          create_content: Callable[[], TextContent]) -> None:
    transition_map = TransitionMap(item, "N/A")
    rows: list[Iterable[str | int]] = [
        ("Pre-Conditions", ) + (COL_SPAN, ) *
        (transition_map.pre_co_count - 1) + ("Post-Conditions", ) +
        (COL_SPAN, ) * (transition_map.post_co_count - 1)
    ]
    rows.append(
        tuple(
            itertools.chain(
                (condition["name"] for condition in item["pre-conditions"]),
                (condition["name"] for condition in item["post-conditions"]))))
    for post_co, pre_co_collection in transition_map.get_post_conditions(
            item.cache.enabled_set):
        if post_co[0]:
            post_co_row = ((transition_map.skip_idx_to_name(post_co[0]), ) +
                           (COL_SPAN, ) * (transition_map.post_co_count - 1))
            post_co_col_span: tuple[str | int,
                                    ...] = ((ROW_SPAN, ) +
                                            (ROW_SPAN | COL_SPAN, ) *
                                            (transition_map.post_co_count - 1))
        else:
            post_co_row = tuple(
                transition_map.post_co_idx_st_idx_to_st_name(co_idx, st_idx)
                for co_idx, st_idx in enumerate(post_co[1:]))
            post_co_col_span = (ROW_SPAN, ) * transition_map.post_co_count
        for pre_co in pre_co_collection:
            pre_co_row = tuple(
                _states(transition_map, co_idx, co_states)
                for co_idx, co_states in enumerate(pre_co))
            rows.append(pre_co_row + post_co_row)
            post_co_row = post_co_col_span
    content = create_content()
    content.add_grid_table(rows, header_rows=2)
    print(str(content))


def _action_list(item: Item) -> None:
    transition_map = TransitionMap(item, "N/A")
    for post_cond, pre_conds in transition_map.get_post_conditions(
            item.cache.enabled_set):
        print("")
        if post_cond[0]:
            print(transition_map.skip_idx_to_name(post_cond[0]))
        else:
            names: list[str] = []
            for co_idx, st_idx in enumerate(post_cond[1:]):
                st_name = transition_map.post_co_idx_st_idx_to_st_name(
                    co_idx, st_idx)
                if st_name != "N/A":
                    co_name = transition_map.post_co_idx_to_co_name(co_idx)
                    names.append(f"{co_name} = {st_name}")
            print(", ".join(names))
        for row in pre_conds:
            entries = []
            for co_idx, co_states in enumerate(row):
                co_name = transition_map.pre_co_idx_to_co_name(co_idx)
                states = [
                    transition_map.pre_co_idx_st_idx_to_st_name(
                        co_idx, st_idx) for st_idx in set(co_states)
                ]
                if len(states) == 1:
                    if states[0] != "N/A":
                        entries.append(f"{co_name} = {states[0]}")
                else:
                    entries.append(f"{co_name} = {{ " + ", ".join(states) +
                                   " }")
            print("")
            print("    * " + ", ".join(entries))


def _action_stats(item_cache: ItemCache) -> None:
    stats: list[tuple[int, int, int, int, int, str]] = []
    for item in sorted(item_cache.values()):
        if item.type == "requirement/functional/action":
            transition_map = TransitionMap(item, "N/A")
            skip = 0
            dup = 0
            for _, variant in transition_map.get_variants(
                    item.cache.enabled_set):
                if variant.skip:
                    skip += 1
                elif variant.duplicate:
                    dup += 1
            combos = len(transition_map)
            stats.append(
                (transition_map.pre_co_count + transition_map.post_co_count,
                 combos, combos - skip - dup, dup, skip, item.uid))
    print(f"{'conds':>5} {'combos':>6} {'runs':>6} {'dup':>6} {'skip':>6} "
          "item")
    for conditions, combos, runs, dup, skip, uid in sorted(stats):
        print(f"{conditions:>5} {combos:>6} {runs:>6} {dup:>6} {skip:>6} "
              f"{uid}")


def _list_api(item_cache: ItemCache) -> None:
    items: dict[str, list[Item]] = {}
    gather_api_items(item_cache, items)
    for group, group_items in sorted(items.items()):
        print(group)
        for item in group_items:
            print(f"\t{item['name']}")


_REGISTER_LEGEND = [
    "# <offset|-> NAME <width> [xN @stride] [locator]",
    "# <offset> [+N @stride] -> <uid>",
    "# <bits> NAME props kind =reset [lo,hi] unit ~scale "
    "NAME=v,NAME=lo..hi,NAME=v|v",
    "# a run gives the bits of its first index, NAME[<first>..<last>] "
    "and @<stride>",
]

_SCALE_NODES = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.USub, ast.Add,
                ast.Sub, ast.Mult, ast.FloorDiv, ast.Mod, ast.Pow, ast.Name,
                ast.Load, ast.Constant)


def _register_scale(scale: str) -> str:
    try:
        tree = ast.parse(scale, mode="eval")
    except SyntaxError:
        return "~?"
    for node in ast.walk(tree):
        if not isinstance(node, _SCALE_NODES):
            return "~?"
        if isinstance(node, ast.Name) and node.id != "value":
            return "~?"
        if isinstance(node, ast.Constant) and not isinstance(node.value, int):
            return "~?"
    return "~" + scale.replace(" ", "")


def _register_properties(properties: list[str]) -> str:
    parts = [prop for prop in properties if len(prop) > 1]
    short = "".join(prop for prop in properties if len(prop) == 1)
    if short:
        parts.insert(0, short)
    return ",".join(parts)


def _register_enum_value(value: Any) -> str:
    if isinstance(value, int):
        return str(value)
    if value == list(range(value[0], value[-1] + 1)):
        return f"{value[0]}..{value[-1]}"
    return "|".join(str(entry) for entry in value)


def _register_enum_key(item: tuple[str, Any]) -> int:
    value = item[1]
    return value if isinstance(value, int) else value[0]


def _register_enum(enum: dict[str, Any]) -> str:
    return ",".join(
        f"{name}={_register_enum_value(value)}"
        for name, value in sorted(enum.items(), key=_register_enum_key))


def _register_bit(bit: dict[str, Any]) -> str:
    start = bit["start"]
    width = bit["width"]
    bits = f"{start + width - 1}:{start}" if width > 1 else str(start)
    count, stride, first = get_register_bits_run(bit)
    name = bit["name"]
    parts = [bits, name]
    if count > 1:
        parts[1] = f"{name}[{first}..{first + count - 1}]"
        parts.append(f"@{stride}")
    parts.append(_register_properties(bit["properties"]))
    kind = bit.get("kind", None)
    if kind is not None:
        parts.append(kind)
    reset = bit.get("reset", None)
    if reset is not None:
        parts.append(f"={reset}")
    value_range = bit.get("range", None)
    if value_range is not None:
        parts.append(f"[{value_range[0]},{value_range[1]}]")
    unit = bit.get("unit", None)
    if unit is not None:
        parts.append("_".join(unit.split()))
    scale = bit.get("scale", None)
    if scale is not None:
        parts.append(_register_scale(scale))
    enum = bit.get("enum", None)
    if enum is not None:
        parts.append(_register_enum(enum))
    return "  " + " ".join(part for part in parts if part)


def _register_definitions(directive: dict[str, Any]) -> list[Any]:
    definitions = [directive["default"]]
    definitions.extend(variant["definition"]
                       for variant in directive["variants"])
    return definitions


def _register_bits(register: dict[str, Any]) -> tuple[int, int]:
    count = 0
    unclassified = 0
    for directive in register["bits"]:
        for definition in _register_definitions(directive):
            for bit in definition:
                count += 1
                if "kind" not in bit:
                    unclassified += 1
                print(_register_bit(bit))
    return count, unclassified


def _register_include(offset: int, definition: dict[str, Any],
                      block: Item) -> None:
    count = definition["count"]
    place = f"{offset:#x}"
    if count > 1:
        size = block["register-block-size"]
        stride = "?" if size is None else f"{size:#x}"
        place += f" +{count} @{stride}"
    print(f"{place} -> {block.uid}")


def _register_member(place: str, definition: dict[str, Any],
                     register: dict[str, Any], alias: str) -> None:
    count = definition["count"]
    parts = [place, alias.upper(), str(register["width"])]
    if count > 1:
        parts.append(f"x{count} @{register['width'] // 8:#x}")
    locator = register.get("locator", None)
    if locator is not None:
        parts.append(locator)
    print(" ".join(parts))


def _register_placed(members: list[Any], includes: dict[str, Item],
                     registers: dict[str,
                                     Any], seen: set[str]) -> tuple[int, int]:
    count = 0
    unclassified = 0
    for member in members:
        for definition in _register_definitions(member):
            name, alias = get_register_member_name(definition)
            if name in includes:
                _register_include(member["offset"], definition, includes[name])
                continue
            _register_member(f"{member['offset']:#x}", definition,
                             registers[name], alias)
            if name not in seen:
                seen.add(name)
                bits = _register_bits(registers[name])
                count += bits[0]
                unclassified += bits[1]
    return count, unclassified


def _register_unplaced(registers: dict[str, Any],
                       seen: set[str]) -> tuple[int, int]:
    count = 0
    unclassified = 0
    for name, register in registers.items():
        if name in seen:
            continue
        _register_member("-", {"count": 1, "name": name}, register, name)
        bits = _register_bits(register)
        count += bits[0]
        unclassified += bits[1]
    return count, unclassified


def _register_block(item: Item) -> tuple[int, int]:
    parts = [item["name"]]
    size = item["register-block-size"]
    if size is not None:
        parts.append(f"size {size}")
    parts.extend(
        get_reference_work(link.item)["title"]
        for link in item.links_to_parents("reference", _any_link))
    print(" ".join(parts))
    layout = get_register_block_layout(item)
    includes = dict(
        (part.data["name"], part.data.item) for part in layout.includes)
    registers = dict(
        (part.data["name"], part.data) for part in layout.registers)
    seen: set[str] = set()
    placed = _register_placed([part.data for part in layout.definition],
                              includes, registers, seen)
    unplaced = _register_unplaced(registers, seen)
    return placed[0] + unplaced[0], placed[1] + unplaced[1]


def _any_link(_link: Link) -> bool:
    return True


def _register_blocks(item: Item, blocks: list[Item],
                     visited: set[str]) -> None:
    if item.uid in visited:
        return
    visited.add(item.uid)
    if item.get("interface-type", None) == "register-block":
        blocks.append(item)
        return
    for link in itertools.chain(
            item.links_to_children(is_link_enabled=_any_link),
            item.links_to_parents([
                "interface-group-member", "interface-host",
                "register-block-host"
            ],
                                  is_link_enabled=_any_link)):
        _register_blocks(link.item, blocks, visited)


def _registers(item_cache: ItemCache, uids: list[str]) -> None:
    blocks: list[Item] = []
    visited: set[str] = set()
    for uid in uids:
        _register_blocks(item_cache[uid], blocks, visited)
    blocks.sort(key=lambda block: block.uid)
    for line in _REGISTER_LEGEND:
        print(line)
    count = 0
    unclassified = 0
    for block in blocks:
        block_count, block_unclassified = _register_block(block)
        count += block_count
        unclassified += block_unclassified
    print("---")
    print(f"{count} fields, {unclassified} without kind")


def _validate(_item: Item, validated: bool) -> bool:
    return validated


def _prepare_mapper(mapper: ItemMapper) -> None:
    for type_path_key in (
            "interface:/spec", "glossary/term:/plural", "reference:/cite",
            "reference:/cite-long", "reference-location:/cite",
            "reference-location:/cite-long",
            "requirement/functional/action:/text-template",
            "requirement/non-functional/performance-runtime:/environment",
            "requirement/non-functional/performance-runtime:/limit-condition",
            "requirement/non-functional/performance-runtime:/limit-kind",
            "requirement:/spec"):
        mapper.add_get_value(type_path_key, _get_value_dummy)


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=cliview.__doc__)
    parser.add_argument("--config-file",
                        type=str,
                        default=None,
                        help="use this configuration file")
    parser.add_argument('--filter',
                        choices=[
                            "action-compact-table",
                            "action-list",
                            "action-stats",
                            "action-table",
                            "action-table-show-skip",
                            "api",
                            "build",
                            "design",
                            "no-enforcement",
                            "no-validation",
                            "none",
                            "orphan",
                            "registers",
                            "types",
                        ],
                        type=str.lower,
                        default="none",
                        help="filter the items")
    parser.add_argument('--validated',
                        choices=["all", "yes", "no"],
                        type=str.lower,
                        default="all",
                        help="filter the items by the validated status")
    parser.add_argument(
        "--enabled",
        help=("a comma separated list of enabled options used to evaluate "
              "enabled-by expressions"))
    parser.add_argument("--format",
                        choices=["commonmark", "myst", "rest"],
                        type=str.lower,
                        default="rest",
                        help="the output format used to render tables")
    parser.add_argument("UIDs",
                        metavar="UID",
                        nargs="*",
                        help="an UID of a specification item")
    return parser.parse_args(argv[1:])


@exit_on_config_file_error
def cliview(argv: list[str] = sys.argv):
    """ View the specification. """

    # pylint: disable=too-many-branches
    args = _parse_args(argv)
    with open_tree(
            args.config_file, recursive_is_enabled,
            args.enabled.split(",") if args.enabled else []) as (config,
                                                                 item_cache,
                                                                 directory):
        augment_with_test_links(item_cache)
        augment_with_test_case_links(item_cache)
        root = item_cache["/req/root"]
        validate_tree = functools.partial(validate,
                                          root,
                                          _validate,
                                          directory_of=reference_directories(
                                              config, directory))
        mapper = ItemMapper(root)
        _prepare_mapper(mapper)
        # The view writes to the standard output, so its content states no
        # license.
        create_content = functools.partial(_DOC_FORMAT[args.format],
                                           context="CC-BY-SA-4.0")

        if args.filter == "action-table":
            for uid in args.UIDs:
                _action_table(item_cache[uid], False, create_content)
        elif args.filter == "action-table-show-skip":
            for uid in args.UIDs:
                _action_table(item_cache[uid], True, create_content)
        elif args.filter == "action-compact-table":
            for uid in args.UIDs:
                _action_compact_table(item_cache[uid], create_content)
        elif args.filter == "action-list":
            for uid in args.UIDs:
                _action_list(item_cache[uid])
        elif args.filter == "action-stats":
            _action_stats(item_cache)
        elif args.filter == "orphan":
            validate_tree()
            for item in item_cache.values():
                if item["type"] in ["build", "spec"]:
                    continue
                if item.enabled and "validated" not in item.view:
                    print(item.uid)
        elif args.filter == "no-validation":
            validate_tree()
            _no_validation(root, [])
        elif args.filter == "no-enforcement":
            _no_enforcement(item_cache)
        elif args.filter == "api":
            validate_tree()
            _list_api(item_cache)
        elif args.filter == "registers":
            _registers(item_cache, args.UIDs)
        elif args.filter == "design":
            _design(item_cache)
        elif args.filter == "types":
            for name in sorted(item_cache.items_by_type.keys()):
                print(name)
        elif args.filter == "build":
            for task in yield_tasks(config, "build"):
                for name in gather_build_files(task, item_cache, False):
                    print(name)
        else:
            validate_tree()
            _view(root, mapper, 0, None, args.validated)
