# SPDX-License-Identifier: BSD-2-Clause
""" Provides a generator of a glossary page for Doxygen. """

# Copyright (C) 2026 embedded brains GmbH & Co. KG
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

import dataclasses
from pathlib import Path
from typing import Optional

from specitems import (BibTeXCitationProvider, BibTeXName, ClangFormatter,
                       ContentContext, Item, ItemCache, ItemGetValueContext,
                       ItemMapper, MarkdownMapper, augment_glossary_terms,
                       get_value_plural, to_camel_case)

from .applconfig import add_doxygen_get_values
from .contentc import CContent


@dataclasses.dataclass
class DoxygenGlossaryConfig:
    """ Represents a Doxygen glossary configuration. """
    target: str = "glossary.h"
    page_name: str = "Glossary"
    page_title: str = "Glossary"
    groups: list[str] = dataclasses.field(default_factory=list)
    file_ingroups: list[str] = dataclasses.field(default_factory=list)


def _gather_terms(item: Item, terms: dict[str, Item]) -> None:
    for child in item.children("requirement-refinement"):
        _gather_terms(child, terms)
    for child in item.children("glossary-member"):
        terms[child.uid] = child


def _get_terms(config: DoxygenGlossaryConfig,
               item_cache: ItemCache) -> dict[str, Item]:
    terms: dict[str, Item] = {}
    for uid in config.groups:
        group = item_cache[uid]
        assert group.type == "glossary/group"
        augment_glossary_terms(group, [])
        _gather_terms(group, terms)
    return terms


def is_doxygen_glossary_affected(config: DoxygenGlossaryConfig,
                                 item_cache: ItemCache,
                                 uids: set[str]) -> bool:
    """
    Return true, if the page of the Doxygen glossary task defines a term or
    cites a reference specified by the UIDs, otherwise false.

    Args:
        config: The Doxygen glossary configuration.
        item_cache: The item cache containing the glossary groups and terms.
        uids: The UIDs of the items which changed.
    """
    terms = _get_terms(config, item_cache)
    if not uids.isdisjoint(terms):
        return True
    mapper = _GlossaryMapper(next(iter(item_cache.values())), config.page_name,
                             terms)
    for term in terms.values():
        mapper.substitute(term["text"], term)
    return not uids.isdisjoint(mapper.references)


# Doxygen drops the line break in the text of a reference, so the text of a
# reference uses this character for a space which the wrapping keeps.
_SPACE = "\x1f"


def _link_text(text: str) -> str:
    return text.replace('"', '\\"').replace(" ", _SPACE)


def _format_names(names: str | list[str] | list[BibTeXName]) -> str:
    formatted: list[str] = []
    for name in names if isinstance(names, list) else [names]:
        if isinstance(name, BibTeXName):
            if name.is_organization or name.first_name is None:
                formatted.append(name.name)
            else:
                formatted.append(f"{name.name}, {name.first_name}")
        else:
            formatted.append(name)
    return "; ".join(formatted)


def _get_reference_text(
        fields: dict[str, str | list[str] | list[BibTeXName]]) -> str:
    parts: list[str] = []
    for key in ("author", "organization"):
        if key in fields:
            parts.append(_format_names(fields[key]))
            break
    if "year" in fields:
        parts.append(str(fields["year"]))
    texts = [f"{', '.join(parts)}."] if parts else []
    url = fields.get("url", None)
    # A relative URL refers to a document of a package.
    if isinstance(url, str) and "://" in url:
        texts.append(f"<{url}>")
    return "  ".join(texts)


class _GlossaryMapper(ItemMapper):
    """
    Maps a glossary term of the page to a reference to its anchor.

    A term outside the page maps to its plain text.  A citation maps to a
    reference to the anchor of its entry in the reference list of the page.
    """

    def __init__(self, item: Item, page_name: str, terms: dict[str, Item]):
        super().__init__(item)
        self._page_name = page_name
        self._terms = terms
        self.references: dict[str, Item] = {}
        add_doxygen_get_values(self)
        self.add_get_value("glossary/term:/term", self._get_term)
        self.add_get_value("glossary/term:/plural", self._get_plural)
        self.add_get_value("reference:/cite", self._get_cite)
        self.add_get_value("reference:/cite-long", self._get_cite_long)

    def get_anchor(self, term: Item) -> str:
        """ Get the anchor of the term. """
        return f"{self._page_name}{to_camel_case(term.view['term'])}"

    def get_reference_anchor(self, reference: Item) -> str:
        """ Get the anchor of the entry of the reference. """
        return f"{self._page_name}{to_camel_case(reference.uid)}"

    def get_reference_title(self, reference: Item) -> str:
        """ Get the substituted title of the reference. """
        return self.substitute(reference["title"], reference)

    def _get_cite_long(self, ctx: ItemGetValueContext) -> str:
        self.references[ctx.item.uid] = ctx.item
        title = _link_text(self.get_reference_title(ctx.item))
        return f"@ref {self.get_reference_anchor(ctx.item)} \"{title}\""

    def _get_cite(self, ctx: ItemGetValueContext) -> str:
        return f"[{self._get_cite_long(ctx)}]"

    def _reference(self, ctx: ItemGetValueContext, text: str) -> str:
        if ctx.item.uid not in self._terms:
            return text
        return f"@ref {self.get_anchor(ctx.item)} \"{_link_text(text)}\""

    def _get_term(self, ctx: ItemGetValueContext) -> str:
        return self._reference(ctx, ctx.item.view["term"])

    def _get_plural(self, ctx: ItemGetValueContext) -> str:
        return self._reference(ctx, get_value_plural(ctx))


def generate_doxygen_glossary(
        config: DoxygenGlossaryConfig,
        item_cache: ItemCache,
        context: ContentContext,
        formatter: Optional[ClangFormatter] = None) -> None:
    """
    Generate a Doxygen source with a page which defines the glossary terms.

    The page holds a definition list of the terms of the glossary groups.  The
    list is sorted by the term without regard to case.  Each term has an
    anchor, and a substituted term of the page refers to it.  A section of the
    page lists the cited references.  Each reference has an anchor, and a
    citation of the page refers to it.

    Args:
        config: The Doxygen glossary configuration.
        item_cache: The item cache containing the glossary groups and terms.
        context: The content context of the Doxygen source.
        formatter: The optional formatter of the Doxygen source.
    """
    terms = _get_terms(config, item_cache)
    page_name = config.page_name
    mapper = _GlossaryMapper(next(iter(item_cache.values())), page_name, terms)
    provider = BibTeXCitationProvider(
        MarkdownMapper(next(iter(item_cache.values())), context))
    content = CContent(context)
    content.add_automatically_generated_warning()
    with content.doxygen_block():
        content.add(f"@page {page_name} {config.page_title}")
        content.add("<dl>")
        for term in sorted(terms.values(),
                           key=lambda item: item.view["term"].lower()):
            content.register_license_and_copyrights_of_item(term)
            content.add(f"<dt>@anchor {mapper.get_anchor(term)} "
                        f"{term.view['term']}</dt>")
            content.append("<dd>")
            content.gap = False
            content.wrap(mapper.substitute(term["text"], term))
            content.append("</dd>")
        content.add("</dl>")
        if mapper.references:
            content.add(f"@section {page_name}References References")
            content.add("<dl>")
            for reference in sorted(
                    mapper.references.values(),
                    key=lambda item: mapper.get_reference_title(item).lower()):
                content.register_license_and_copyrights_of_item(reference)
                content.add(
                    f"<dt>@anchor {mapper.get_reference_anchor(reference)} "
                    f"{mapper.get_reference_title(reference)}</dt>")
                content.append("<dd>")
                content.gap = False
                text = _get_reference_text(provider.get_fields(reference)[1])
                content.wrap(text)
                content.append("</dd>")
            content.add("</dl>")
    content.prepend_copyrights_and_licenses()
    file_block = ["/**", " * @file", " *"]
    file_block.extend(f" * @ingroup {group}" for group in config.file_ingroups)
    file_block.extend([
        " *", " * @brief This header file provides the glossary page.", " */",
        ""
    ])
    content.prepend(file_block)
    content.prepend_spdx_license_identifier()
    content.write(config.target, beautify=True, formatter=formatter)
    target = Path(config.target)
    target.write_text(target.read_text(encoding="utf-8").replace(_SPACE, " "),
                      encoding="utf-8")
