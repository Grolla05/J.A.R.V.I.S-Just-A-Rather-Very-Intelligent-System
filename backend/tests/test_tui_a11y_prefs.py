"""TUI — fase P3 da auditoria de acessibilidade (docs/auditoria-tui/RELATORIO.md):
preferências "Reduzir movimento" e "Alto contraste" (+ NO_COLOR), leitor de
tela, padronização (selo ON/OFF, categorias em pt-BR) e foco no /status."""
import os
import time
import unittest
from unittest.mock import patch

from tests._stubs import install

install()

from textual.color import Color  # noqa: E402

import services.user_prefs as user_prefs  # noqa: E402
from frontend.commands import PaletteEntry, category_label, palette_entries  # noqa: E402,F401
from tests import test_tui_app as base  # noqa: E402  módulo, não a classe: o pytest coletaria de novo


class _Base(base.TestJarvisApp):
    """Reaproveita setUp/tearDown (banco temporário, prefs inclusive) sem rodar os testes herdados."""


for _name in [n for n in dir(base.TestJarvisApp) if n.startswith("test_")]:
    setattr(_Base, _name, None)


class TestPrefsAndLabels(unittest.TestCase):
    def test_prefs_registered_in_own_group(self):
        self.assertEqual(user_prefs.GROUPS["ACESSIBILIDADE"], ("reduce_motion", "high_contrast"))
        self.assertEqual(user_prefs.PREFS["reduce_motion"][2], False)   # desligadas por padrão
        self.assertEqual(user_prefs.PREFS["high_contrast"][2], False)

    def test_category_labels_pt_br(self):
        self.assertEqual([category_label(c) for c in ("automation", "productivity", "system", "web", "x")],
                         ["automação", "produtividade", "sistema", "web", "x"])

    def test_palette_skill_entry_uses_pt_br_and_badge(self):
        skills = [{"id": "automation", "enabled": True, "skills": [{"id": "APP_CONTROL", "enabled": True}]}]
        entry = next(e for e in palette_entries(skills) if e.label == "APP_CONTROL")
        self.assertEqual(entry.desc, "automação · ● ON → desligar")

    def test_voice_state_is_a_plain_word(self):
        from frontend.widgets import VoiceStage
        self.assertEqual(VoiceStage.state_label("respondendo"), "RESPONDENDO")


class TestReduceMotion(_Base):
    def setUp(self):
        super().setUp()
        user_prefs.set("reduce_motion", True)

    async def test_orb_stays_still(self):
        app = self._app()
        async with app.run_test() as pilot:
            self.assertTrue(app.reduce_motion)
            self.assertTrue(app.has_class("-reduce-motion"))
            app.mode = "copilot"
            await pilot.pause()
            orb = app.query_one("#orb")
            orb.state = "pensando"
            await pilot.pause()
            self.assertIsNone(orb._timer)
            self.assertEqual(orb.frame, 0)

    async def test_quip_and_flash_without_animation(self):
        app = self._app()
        async with app.run_test(size=(140, 45)) as pilot:
            await self._send(pilot, "/config")
            await pilot.pause(0.3)
            quip = app.screen.query_one("#cfg-quip")
            quip.say("Texto inteiro de uma vez.")
            self.assertIsNone(quip._timer)
            self.assertIn("Texto inteiro de uma vez.", str(quip.render()))
            row = app.screen.query_one("PrefRow")
            row.start_flash()
            self.assertIsNone(row._flash_timer)

    async def test_confirm_countdown_updates_every_5_s(self):
        from frontend.widgets import ConfirmScreen
        app = self._app()
        async with app.run_test() as pilot:
            screen = ConfirmScreen("Encerrar?", deadline=time.time() + 13.2)
            app.push_screen(screen)
            await pilot.pause()
            with patch.object(screen, "_refresh_countdown") as refresh:
                screen._tick()                       # 13 s: não é múltiplo de 5 → não mexe
                refresh.assert_not_called()
                screen._deadline = time.time() + 10.2
                screen._tick()                       # 10 s → atualiza
                refresh.assert_called_once()
                screen._deadline = time.time() + 3.2
                screen._tick()                       # últimos 5 s: todo segundo
                self.assertEqual(refresh.call_count, 2)

    async def test_shutdown_without_crt(self):
        from frontend.screens import ShutdownScreen
        done = []
        app = self._app()
        async with app.run_test() as pilot:
            screen = ShutdownScreen(lambda: done.append(1))
            app.push_screen(screen)
            await pilot.pause()
            self.assertEqual(str(screen.query_one("#shutdown-bye").render()), "Até logo, Senhor.")
            self.assertTrue(all(label.has_class("-ok") for label in screen.query(".shutdown-line")))
            self.assertFalse(screen.query_one("#crt").display)
            await pilot.pause(1.0)
            self.assertEqual(done, [1])


class TestHighContrast(_Base):
    async def test_pref_turns_on_hc_theme(self):
        user_prefs.set("high_contrast", True)
        app = self._app()
        async with app.run_test() as pilot:
            await pilot.pause()
            self.assertTrue(app.has_class("-hc"))
            self.assertEqual(app.screen.styles.background, Color(0, 0, 0))

    async def test_no_color_forces_hc(self):
        app = self._app()
        with patch.dict(os.environ, {"NO_COLOR": "1"}):
            async with app.run_test():
                self.assertTrue(app.high_contrast)
                self.assertTrue(app.has_class("-hc"))

    async def test_toggle_in_config_applies_now(self):
        app = self._app()
        async with app.run_test():
            self.assertFalse(app.has_class("-hc"))
            user_prefs.set("high_contrast", True)
            app.on_pref_changed("high_contrast")
            self.assertTrue(app.has_class("-hc"))
            user_prefs.set("high_contrast", False)
            app.on_pref_changed("high_contrast")
            self.assertFalse(app.has_class("-hc"))


class TestScreensP3(_Base):
    async def test_config_has_accessibility_group(self):
        app = self._app()
        async with app.run_test(size=(140, 45)) as pilot:
            await self._send(pilot, "/config")
            await pilot.pause(0.3)
            menu = app.screen.query_one("#cfg-menu")
            ids = [menu.get_option_at_index(i).id for i in range(menu.option_count)]
            self.assertIn("ACESSIBILIDADE", ids)

    async def test_status_process_list_is_focusable(self):
        app = self._app()
        async with app.run_test(size=(140, 45)) as pilot:
            await self._send(pilot, "/status")
            procs = app.screen.query_one("#status-procs")
            self.assertTrue(procs.can_focus)
            procs.focus()
            await pilot.pause()
            self.assertIs(app.screen.focused, procs)

    async def test_update_screen_says_wait_during_grace(self):
        from frontend.screens import UpdateScreen
        from frontend.screens.update import PROMPT, WAIT
        app = self._app()
        async with app.run_test() as pilot:
            screen = UpdateScreen("1.0.0", "1.1.0")
            app.push_screen(screen)
            await pilot.pause()
            self.assertIn(WAIT, str(screen.query_one("#update-prompt").render()))
            await pilot.pause(UpdateScreen.GRACE_S + 0.3)
            self.assertIn(PROMPT, str(screen.query_one("#update-prompt").render()))
