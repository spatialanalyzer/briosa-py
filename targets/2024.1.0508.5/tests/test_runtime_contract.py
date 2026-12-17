from briosa._installation_policy import (
    LEGACY_REVISION,
    LEGACY_VERSION,
    MINIMUM_COMPATIBILITY_REVISION,
    compatible,
)
from briosa.protocol_identity import COMPATIBILITY_MAJOR, COMPATIBILITY_REVISION


def test_contract_major_four_is_required_for_runtime_selection() -> None:
    assert COMPATIBILITY_MAJOR == 4
    assert not compatible(1, 0, "0.8.0", "source")
    assert not compatible(2, 0, "0.9.2", "source")
    assert not compatible(3, 0, "0.10.0", "source")
    assert not compatible(3, 1, "0.10.1", "source")
    assert not compatible(3, 3, "0.13.1", "source")
    assert not compatible(3, 7, "0.10.9", "source")
    assert not compatible(5, 0, "1.0.0", "source")
    assert not compatible(0, 0, LEGACY_VERSION, LEGACY_REVISION)


def test_revision_one_is_required_for_tcp_fixture_items() -> None:
    assert COMPATIBILITY_REVISION == 1
    assert MINIMUM_COMPATIBILITY_REVISION == 1
    assert not compatible(4, 0, "0.14.0-dev.2", "source")
    assert compatible(4, 1, "0.14.0", "source")
    assert compatible(4, 2, "0.14.1", "source")
