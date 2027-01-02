"""Turn the wiki's rendered HTML and leftover wikitext into plain text."""

import re
from functools import cache
from html.parser import HTMLParser

_FILE_LINK = re.compile(r"\[\[File:([^|\]]*)[^\]]*\]\]")
_ICON = re.compile("\x00([^\x00]*)\x00")
_LINK = re.compile(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]")
_ICON_AFFIXES = re.compile(r"^(?:UI|STATUS|Stat|Element|CHAPTER)[ _]|[ _]Icon$|\.\w+$")


class _Element:
    def __init__(self, tag: str, attributes: dict[str, str]) -> None:
        self.tag = tag
        self.style = re.sub(r"\s+", "", attributes.get("style", ""))
        self.classes = attributes.get("class", "").split()
        self.children: list[_Element | str] = []


class _TreeBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.root = _Element("root", {})
        self._open = [self.root]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        element = _Element(tag, {name: value or "" for name, value in attrs})
        self._open[-1].children.append(element)
        if tag != "br":
            self._open.append(element)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag != "br":
            self._open.pop()

    def handle_endtag(self, tag: str) -> None:
        if tag == "br":
            self._open[-1].children.append(_Element("br", {}))
            return
        for depth in range(len(self._open) - 1, 0, -1):
            if self._open[depth].tag == tag:
                del self._open[depth:]
                return

    def handle_data(self, data: str) -> None:
        self._open[-1].children.append(data)


def _icon_label(file_name: str) -> str:
    label = file_name
    while (shorter := _ICON_AFFIXES.sub("", label)) != label:
        label = shorter
    return label.replace("_", " ")


def _render(element: _Element) -> str:
    if element.tag == "br":
        return "\n"
    if "tt-content" in element.classes or "display:none" in element.style:
        return ""
    parts: list[str] = []
    skip_next_element = False
    for child in element.children:
        if isinstance(child, str):
            parts.append(_FILE_LINK.sub("\x00\\1\x00", child))
        elif skip_next_element:
            skip_next_element = False
        else:
            parts.append(_render(child))
            # Transparent text is the full stat name; the next span repeats it abbreviated.
            skip_next_element = "color:transparent" in child.style
    text = "".join(parts)
    if "display:inline-flex" in element.style and not re.search(r"[^\W\d_]", _ICON.sub("", text)):
        text = _ICON.sub(lambda icon: f" {_icon_label(icon[1])} ", text)
    return text


def icon_names(markup: str) -> list[str]:
    return [_icon_label(name) for name in _FILE_LINK.findall(markup)]


@cache
def plain_text(markup: str, *, icons_as_text: bool = True) -> str:
    if not icons_as_text:
        markup = _FILE_LINK.sub("", markup)
    builder = _TreeBuilder()
    builder.feed(markup)
    builder.close()
    text = _ICON.sub("", _render(builder.root))
    text = _LINK.sub(r"\1", text)
    text = re.sub(r"'{2,}", "", text)
    text = re.sub(r"[^\S\n]+", " ", text)
    text = re.sub(r" ?\n ?", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"(?<=\S) +([.,;:!?)])", r"\1", text)
    return text.strip()
