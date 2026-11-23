#
#     ▗ ▐▖  ▂▏  ▃▅ ▄▇▛▀▔
#    ▕█▁█▏▟▘▓▌▗▓▀▁ █▙▅▏
#    ▟█▜▓▕█▕█▘▓▘▝▒▏█▒▃▄▖ ▂           ▁  ▂▂▃▅▆▇▛
#    ▟▌▟▌▕█▓▀ ▜▅▆▛ ▀▀▔▔ ▟▓▏  ▅▅   ▄▇█▓▀▐██▛▀▀▔
#    ▔▏▓▘▕▃   ▁▂▂▄▄ ▃  ▗█▛  ▟█▓ ▕██▀▔  ▓█▂▃▖
#   ▗▆▖  ▓█▏▗▇█▒▛▀▔▐█▙ ▟▓▏ ▟█▜█▂▟█▏    ██▀▀▔
#   ███▏▟██▏▟█▒▂▂  ▓██▌█▛▗▆███▒▛▜█▄▂▂▃▃█▙▄▄▄▄▏
#  ▗██▒▓███▏██▓▛▘ ▕█████▌▐█▀▔▐█▙ ▀▜▓▛▀▔▀▀▀▀▔▔
#  ▟█▘██▛▓█▏█▙▂▂▃▃▕██░██▏▝▘  ▕██
#  █▌ ▝▘ ██▏▜▛▛▀▀▔ ▔▔ ▐█▏
#  ▝▏    ▜█▖
#        ▝█▏
#
# Extension Common: Shared runtime code for Huge Menace's Blender extensions
# Copyright (C) 2026 Tristan S. & Ian J. (Huge Menace)
# ~~~


import json
import pytest
import threading

from pathlib import Path

from .. import usage_state
from .conftest import FAILING_PATH, REJECTED_PATH, REDIRECTED_PATH, Service
from ..usage_state import (
    STALE_AFTER, MAX_NAMES_PER_BEACON, Build, Outcome, UsageState, send, usage_beacon, install_beacon,
    send_in_background,
)


BUILD = Build("relay", "1.1.0", "4.5.1", "Linux")
PATH = "/extensions/v1/beacon"


class Clock:
    def __init__(self) -> None:
        self.now = 1_000_000.0

    def __call__(self) -> float:
        return self.now


def state(tmp_path: Path, clock: Clock | None = None) -> UsageState:
    return UsageState(tmp_path / usage_state.STATE_NAME, clock or Clock())


def test_counts_are_added_and_saved(tmp_path: Path) -> None:
    usage = state(tmp_path)
    usage.add("object.relay_link")
    usage.add("object.relay_link")
    usage.add("RELAY_MT_pie")

    assert usage.counts() == {"object.relay_link": 2, "RELAY_MT_pie": 1}
    assert json.loads(usage.path.read_text(encoding="utf-8"))["counts"] == usage.counts()


def test_two_sessions_sharing_the_file_both_keep_their_counts(tmp_path: Path) -> None:
    first, second = state(tmp_path), state(tmp_path)
    first.add("object.relay_link")
    second.add("object.relay_link")
    second.add("RELAY_MT_pie")
    first.add("RELAY_MT_pie")

    assert first.counts() == {"object.relay_link": 2, "RELAY_MT_pie": 2}


def test_claimed_counts_leave_the_file_until_they_are_restored(tmp_path: Path) -> None:
    usage = state(tmp_path)
    usage.add("object.relay_link")
    claimed = usage.claim()

    assert claimed == {"object.relay_link": 1}
    assert usage.counts() == {}

    usage.add("object.relay_link")
    usage.restore(claimed)

    assert usage.counts() == {"object.relay_link": 2}


def test_a_claim_takes_at_most_one_beacons_worth_of_names(tmp_path: Path) -> None:
    usage = state(tmp_path)
    usage.restore({f"object.relay_{index}": 1 for index in range(MAX_NAMES_PER_BEACON + 5)})

    assert len(usage.claim()) == MAX_NAMES_PER_BEACON
    assert len(usage.claim()) == 5


def test_stale_counts_are_dropped_and_recent_ones_kept(tmp_path: Path) -> None:
    clock = Clock()
    usage = state(tmp_path, clock)
    usage.add("object.relay_link")
    clock.now += STALE_AFTER - 1
    usage.drop_stale()

    assert usage.counts() == {"object.relay_link": 1}

    clock.now += 1
    usage.drop_stale()

    assert usage.counts() == {}


def test_counts_from_a_session_earlier_in_the_day_are_kept(tmp_path: Path) -> None:
    clock = Clock()
    usage = state(tmp_path, clock)
    usage.add("object.relay_link")
    clock.now += 8 * 60 * 60
    usage.drop_stale()

    assert usage.counts() == {"object.relay_link": 1}


def test_clearing_keeps_the_reported_versions(tmp_path: Path) -> None:
    usage = state(tmp_path)
    usage.add_reported_version("1.1.0")
    usage.add("object.relay_link")
    usage.clear()

    assert usage.counts() == {}
    assert usage.reported_versions() == ["1.1.0"]


def test_each_version_is_reported_once_in_the_order_it_was_first_reported(tmp_path: Path) -> None:
    usage = state(tmp_path)
    usage.add_reported_version("1.0.3")
    usage.add_reported_version("1.1.0")
    usage.add_reported_version("1.0.3")

    assert usage.reported_versions() == ["1.0.3", "1.1.0"]
    assert state(tmp_path).reported_versions() == ["1.0.3", "1.1.0"]


def test_a_file_with_only_the_last_reported_version_reads_as_that_version(tmp_path: Path) -> None:
    usage = state(tmp_path)
    usage.path.write_text('{"reported_version": "1.0.3"}', encoding="utf-8")

    assert usage.reported_versions() == ["1.0.3"]

    usage.add_reported_version("1.1.0")

    assert usage.reported_versions() == ["1.0.3", "1.1.0"]


def test_the_last_version_reported_is_kept_for_earlier_releases_to_read(tmp_path: Path) -> None:
    usage = state(tmp_path)
    usage.add_reported_version("1.1.0")
    usage.add_reported_version("1.0.3")
    usage.add_reported_version("1.1.0")

    assert json.loads(usage.path.read_text(encoding="utf-8"))[usage_state.LAST_VERSION_KEY] == "1.0.3"


def test_a_missing_or_damaged_file_starts_empty(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    messages: list[str] = []
    monkeypatch.setattr(usage_state, "log", messages.append)
    usage = state(tmp_path)

    assert usage.reported_versions() == []
    assert usage.counts() == {}

    usage.path.write_text("{", encoding="utf-8")

    assert usage.counts() == {}
    assert len(messages) == 1

    usage.path.write_text('{"counts": {"object.relay_link": "3", "RELAY_MT_pie": true, "": 2}}', encoding="utf-8")

    assert usage.counts() == {"": 2}

    usage.path.write_text('{"reported_versions": ["1.0.3", 2, null], "reported_version": 3}', encoding="utf-8")

    assert usage.reported_versions() == ["1.0.3"]

    usage.path.write_text('{"reported_versions": "1.0.3", "reported_version": "1.0.2"}', encoding="utf-8")

    assert usage.reported_versions() == ["1.0.2"]


def test_beacons_carry_exactly_the_documented_fields() -> None:
    assert install_beacon(BUILD, None) == {
        "event": "install",
        "addon": "relay",
        "version": "1.1.0",
        "blender": "4.5.1",
        "os": "Linux",
        "previous_version": None,
    }
    assert usage_beacon(BUILD, {"object.relay_link": 2}) == {
        "event": "usage",
        "addon": "relay",
        "version": "1.1.0",
        "blender": "4.5.1",
        "os": "Linux",
        "counts": {"object.relay_link": 2},
    }


def test_a_beacon_is_sent_as_json(service: Service) -> None:
    assert send(service.url + PATH, install_beacon(BUILD, "1.0.0")) is Outcome.ACCEPTED
    assert service.received == [install_beacon(BUILD, "1.0.0")]
    assert service.content_types == ["application/json"]


def test_a_rejected_beacon_is_told_apart_from_a_failed_send(service: Service) -> None:
    assert send(service.url + REJECTED_PATH, install_beacon(BUILD, None)) is Outcome.REJECTED
    assert send(service.url + FAILING_PATH, install_beacon(BUILD, None)) is Outcome.FAILED
    assert send("http://127.0.0.1:9/extensions/v1/beacon", install_beacon(BUILD, None), timeout=2) is Outcome.FAILED
    assert send("not a url", install_beacon(BUILD, None)) is Outcome.FAILED


# Only the service rejects a beacon for good. Cloudflare, in front of the service,
# can answer another 4xx, such as 403 or 429, to a beacon the service would accept.
@pytest.mark.parametrize(("status", "outcome"), [
    (400, Outcome.REJECTED),
    (413, Outcome.REJECTED),
    (415, Outcome.REJECTED),
    (403, Outcome.FAILED),
    (404, Outcome.FAILED),
    (429, Outcome.FAILED),
    (503, Outcome.FAILED),
])
def test_only_the_services_own_rejections_are_final(service: Service, status: int, outcome: Outcome) -> None:
    service.status = status

    assert send(service.url + PATH, install_beacon(BUILD, None)) is outcome


def test_a_redirect_is_a_failed_send_and_is_not_followed(service: Service) -> None:
    assert send(service.url + REDIRECTED_PATH, install_beacon(BUILD, None)) is Outcome.FAILED
    assert service.paths == [REDIRECTED_PATH]


def test_a_background_send_reports_whether_it_was_accepted(service: Service) -> None:
    results: list[Outcome] = []
    done = threading.Event()

    def finished(outcome: Outcome) -> None:
        results.append(outcome)
        done.set()

    send_in_background(service.url + PATH, usage_beacon(BUILD, {"object.relay_link": 1}), finished)

    assert done.wait(timeout=5)
    assert results == [Outcome.ACCEPTED]
