import pytest

from mewgenics_api.ingest.markup import plain_text

STAT = (
    '<span style="display:inline-flex">+2 [[File:UI_Strength_Icon.png|x20px]]'
    '<span style="position: absolute; color: transparent">Strength</span><span>STR</span></span>'
)


@pytest.mark.parametrize(
    ("markup", "expected"),
    [
        ("Shoots.<br>\nSpawns creep.", "Shoots.\n\nSpawns creep."),
        ("Hot Pet Rock &lt;3", "Hot Pet Rock <3"),
        ("Apply [[Bleed (Status)|Bleed]].", "Apply Bleed."),
        ("Inflicts [[Stun]]", "Inflicts Stun"),
        ("[[File:STATUS_Burn.png|link=Burn]] [[Burn]]", "Burn"),
        ('2<span style="display: none">hidden</span>', "2"),
        ('<span class="tt-tooltip">Brace<span class="tt-content">Brace: x</span></span>', "Brace"),
        ('<span class= "mew-flavour-text"> Unknown </span>', "Unknown"),
        ("a&nbsp;b", "a b"),
        (STAT, "+2 Strength"),
        (
            '<span style="display: inline-flex">10+[[File:UI_Dexterity_Icon.png]]</span> damage',
            "10+ Dexterity damage",
        ),
    ],
)
def test_plain_text(markup: str, expected: str) -> None:
    assert plain_text(markup) == expected
