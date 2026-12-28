import pytest

from mewgenics_api.catalog.models import Quantity, StatModifier
from mewgenics_api.ingest.values import DataError, assign_ids, flag, quantity, slug, stat_modifiers


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("", None),
        ("5", Quantity(text="5", min=5, max=5)),
        ("+10%", Quantity(text="+10%", min=10, max=10)),
        ("18/24", Quantity(text="18/24", min=18, max=24)),
        ("0 - 9", Quantity(text="0 - 9", min=0, max=9)),
        ("∞", Quantity(text="∞")),
        ("4x3", Quantity(text="4x3")),
        ("5 (Water)<br>3 (Land)", Quantity(text="5 (Water)\n3 (Land)")),
    ],
)
def test_quantity(text: str, expected: Quantity | None) -> None:
    assert quantity(text) == expected


def test_stat_modifiers() -> None:
    assert stat_modifiers("+1 Speed, +5 Mana") == [
        StatModifier(stat="speed", amount=1),
        StatModifier(stat="mana", amount=5),
    ]
    assert stat_modifiers("None") == []
    with pytest.raises(DataError):
        stat_modifiers("lots of Speed")


def test_flag_rejects_unknown_values() -> None:
    with pytest.raises(DataError):
        flag("maybe")


@pytest.mark.parametrize(
    ("text", "expected"),
    [("Butch's Mask", "butchs-mask"), ("Führerclone", "fuhrerclone"), ("Promote+", "promote-plus")],
)
def test_slug(text: str, expected: str) -> None:
    assert slug(text) == expected


def test_assign_ids_does_not_depend_on_order() -> None:
    entries = [("Shank", "active", "A"), ("Zaratana", "x", ""), ("Shank", "passive", "B")]
    assert assign_ids(entries) == ["shank-active", "zaratana", "shank-passive"]
    assert assign_ids(entries[::-1]) == ["shank-passive", "zaratana", "shank-active"]


def test_assign_ids_keeps_plain_slug_for_the_matching_game_id() -> None:
    assert assign_ids([("Zaratana", "Zaratana"), ("Zaratana", "ZaratanaVS")]) == [
        "zaratana",
        "zaratana-vs",
    ]


def test_assign_ids_rejects_indistinguishable_entries() -> None:
    with pytest.raises(DataError):
        assign_ids([("Shank", ""), ("Shank", "B")])
