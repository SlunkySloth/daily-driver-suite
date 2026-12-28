"""Textual async pilot tests for HyprdeckApp TUI."""

from __future__ import annotations

import pytest
from textual.containers import Container
from textual.widgets import Static, TabbedContent

from hyprdeck.app import HyprdeckApp
from hyprdeck.config import HyprdeckConfig
from hyprdeck.runner import CommandRunner


def _make_test_app() -> HyprdeckApp:
    cfg = HyprdeckConfig()
    runner = CommandRunner(dry_run=True)
    return HyprdeckApp(config=cfg, runner=runner)


@pytest.mark.asyncio
async def test_tui_tab_navigation_and_keybindings() -> None:
    app = _make_test_app()
    async with app.run_test(size=(120, 40)) as pilot:
        tabs = app.query_one("#main-tabs", TabbedContent)
        assert tabs.active == "tab-display"

        await pilot.press("2")
        assert tabs.active == "tab-recorder"

        await pilot.press("3")
        assert tabs.active == "tab-storage"

        await pilot.press("4")
        assert tabs.active == "tab-doctor"

        await pilot.press("1")
        assert tabs.active == "tab-display"

        # Toggle dry-run mode ('d')
        badge = app.query_one("#mode-badge", Static)
        assert app.runner.dry_run is True
        assert badge.has_class("mode-dry")

        await pilot.press("d")
        assert app.runner.dry_run is False
        assert badge.has_class("mode-live")

        await pilot.press("d")
        assert app.runner.dry_run is True
        assert badge.has_class("mode-dry")

        # Toggle audit log ('l')
        audit_panel = app.query_one("#audit-panel", Container)
        assert not audit_panel.has_class("hidden")
        await pilot.press("l")
        assert audit_panel.has_class("hidden")
        await pilot.press("l")
        assert not audit_panel.has_class("hidden")

        # Refresh telemetry ('r')
        await pilot.press("r")


@pytest.mark.asyncio
async def test_tui_buttons_across_all_tabs_update_audit_log() -> None:
    app = _make_test_app()
    async with app.run_test(size=(130, 45)) as pilot:
        # Tab 1: Display actions
        await pilot.click("#btn-ipad-on")
        await pilot.click("#btn-weylus-start")
        await pilot.click("#btn-move-ws")
        await pilot.click("#btn-ipad-off")

        cmds_display = [r.command_str for r in app.runner.history]
        assert any("hyprctl output create headless HEADLESS-IPAD" in c for c in cmds_display)
        assert any("weylus --no-gui" in c for c in cmds_display)
        assert any("moveworkspacetomonitor 9 HEADLESS-IPAD" in c for c in cmds_display)
        assert any("hyprctl output remove HEADLESS-IPAD" in c for c in cmds_display)

        # Tab 2: Recorder actions
        await pilot.press("2")
        await pilot.click("#btn-rec-youtube")
        assert app.recorder_mgr.is_recording() is True
        await pilot.click("#btn-rec-stop")
        assert app.recorder_mgr.is_recording() is False

        cmds_rec = [r.command_str for r in app.runner.history]
        assert any("wf-recorder" in c for c in cmds_rec)
        assert any("kill -INT" in c for c in cmds_rec)

        # Tab 3: Storage & T480 Battery actions
        await pilot.press("3")
        await pilot.click("#btn-clean-pacman")
        await pilot.click("#btn-bat-travel")

        cmds_storage = [r.command_str for r in app.runner.history]
        assert any("paccache -rk2" in c for c in cmds_storage)
        assert any("tlp setcharge 95 100 BAT0" in c for c in cmds_storage)
        assert any("tlp setcharge 95 100 BAT1" in c for c in cmds_storage)

        # Tab 4: Doctor actions
        await pilot.press("4")
        await pilot.click("#btn-usb-mount")
        await pilot.click("#btn-usb-ntfsfix")
        await pilot.click("#btn-cups-restart")
        await pilot.click("#btn-doctor-run")

        cmds_doctor = [r.command_str for r in app.runner.history]
        assert any("udisksctl mount -b /dev/sda1" in c for c in cmds_doctor)
        assert any("sudo ntfsfix /dev/sda1" in c for c in cmds_doctor)
        assert any("sudo systemctl restart cups" in c for c in cmds_doctor)
