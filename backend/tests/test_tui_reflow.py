"""TUI — fase P2 da auditoria de acessibilidade (docs/auditoria-tui/RELATORIO.md):
refluxo por breakpoints (WCAG 1.4.10), bugs visuais, Tab nos dois sentidos no
/config e estados vazios."""
import unittest
from unittest.mock import patch

from tests._stubs import install

install()

from frontend.layout import breakpoints, grid_columns  # noqa: E402
from frontend.screens.log import MESSAGE_COLUMN, STACKED_INDENT, message_lines, timeline_steps  # noqa: E402
from frontend.screens.save_slots import sessions_label  # noqa: E402
from tests import test_tui_app as base  # noqa: E402  módulo, não a classe: o pytest coletaria de novo


class _Base(base.TestJarvisApp):
    """Reaproveita setUp/tearDown (banco temporário) e o _app() sem rodar os testes herdados."""


for _name in [n for n in dir(base.TestJarvisApp) if n.startswith("test_")]:
    setattr(_Base, _name, None)


class TestLayoutLogic(unittest.TestCase):
    def test_breakpoints(self):
        self.assertEqual(breakpoints(120, 36), set())
        self.assertEqual(breakpoints(80, 24), {"-narrow"})
        self.assertEqual(breakpoints(60, 18), {"-narrow", "-tiny", "-short"})  # zoom 200 %
        self.assertEqual(breakpoints(140, 20), {"-short"})

    def test_grid_columns(self):
        self.assertEqual([grid_columns(w) for w in (120, 80, 60)], [4, 2, 1])
        self.assertEqual(grid_columns(80, wide=2), 2)
        self.assertEqual(grid_columns(60, wide=2), 1)

    def test_message_lines_hanging_indent(self):
        text = "palavra " * 40
        lines, indent = message_lines(text, 120)
        self.assertGreater(len(lines), 1)
        self.assertEqual(indent, MESSAGE_COLUMN)                 # continua na coluna da mensagem
        self.assertTrue(all(len(line) <= 120 - MESSAGE_COLUMN for line in lines))

    def test_message_lines_stacked_when_narrow(self):
        lines, indent = message_lines("uma mensagem qualquer do log", 50)
        self.assertEqual(lines[0], "")                           # cabeçalho sozinho na 1ª linha
        self.assertEqual(indent, STACKED_INDENT)
        self.assertEqual(lines[1], "uma mensagem qualquer do log")

    def test_sessions_label_plural(self):
        self.assertEqual(sessions_label(1), "1 sessão")
        self.assertEqual(sessions_label(0), "0 sessões")
        self.assertEqual(sessions_label(3), "3 sessões")

    def test_timeline_drops_markdown(self):
        turn = {"status": "ok", "intent": "APP_CONTROL", "result": "Abrindo o **Bloco de Notas**"}
        self.assertEqual(timeline_steps(turn)[-1], ("✓ ABRINDO O BLOCO DE NOTAS", "ok"))


class TestBreakpointClasses(_Base):
    async def test_main_screen_gets_classes(self):
        app = self._app()
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            self.assertTrue(app.main_screen.has_class("-narrow"))
            self.assertFalse(app.main_screen.has_class("-tiny"))

    async def test_full_screen_and_confirm_get_classes(self):
        from frontend.widgets import ConfirmScreen
        app = self._app()
        async with app.run_test(size=(60, 18)) as pilot:
            await self._send(pilot, "/status")
            await pilot.pause()
            self.assertTrue(app.screen.has_class("-tiny"))
            self.assertEqual(app.screen.query_one("#status-orb-box").styles.display, "none")
            await pilot.press("escape")
            await pilot.pause()
            app.push_screen(ConfirmScreen("Encerrar?"))
            await pilot.pause()
            self.assertTrue(app.screen.has_class("-short"))
            self.assertEqual(app.screen.query_one("#confirm-icon").styles.display, "none")

    async def test_resize_updates_classes(self):
        app = self._app()
        async with app.run_test(size=(120, 36)) as pilot:
            await self._send(pilot, "/skills")
            self.assertFalse(app.screen.has_class("-narrow"))
            await pilot.resize_terminal(80, 24)
            await pilot.pause()
            self.assertTrue(app.screen.has_class("-narrow"))


class TestSkillsColumns(_Base):
    # Lista falsa: no CI as skills reais não carregam (dependências do Windows)
    SKILLS = [{"id": "automation", "enabled": True,
               "skills": [{"id": f"SKILL_{n}", "enabled": True} for n in range(8)]}]

    async def _down_step(self, size):
        from services import skill_settings
        app = self._app()
        with patch.object(skill_settings, "list_skills", lambda: self.SKILLS):
            return await self._down_step_with(app, size)

    async def _down_step_with(self, app, size):
        async with app.run_test(size=size) as pilot:
            await self._send(pilot, "/skills")
            await pilot.pause(0.3)
            carts = list(app.screen.query("Cartridge"))
            self.assertGreater(len(carts), 4)
            carts[0].focus()
            await pilot.pause()
            await pilot.press("down")
            await pilot.pause()
            return carts.index(app.screen.focused)

    async def test_down_moves_one_row_of_the_current_grid(self):
        self.assertEqual(await self._down_step((120, 36)), 4)
        self.assertEqual(await self._down_step((80, 24)), 2)
        self.assertEqual(await self._down_step((60, 18)), 1)


class TestVisualFixes(_Base):
    async def test_copilot_text_centered_under_orb(self):
        app = self._app()
        async with app.run_test(size=(120, 36)) as pilot:
            app.mode = "copilot"
            await pilot.pause(0.3)
            orb = app.query_one("#orb").region
            state = app.query_one("#voice-state")
            text_width = len(str(state.render()).strip())
            # o texto centralizado na linha: começa onde (largura − texto)/2 indica
            row = state.region
            start = row.x + (row.width - text_width) // 2
            orb_center = orb.x + orb.width // 2
            self.assertLessEqual(abs((start + text_width // 2) - orb_center), 2)
            self.assertEqual(state.styles.text_align, "center")

    async def test_slots_search_on_top(self):
        app = self._app()
        async with app.run_test(size=(120, 36)) as pilot:
            await self._send(pilot, "olá")
            await pilot.press("ctrl+o")
            await pilot.pause(0.3)
            search, scroll = app.screen.query_one("#slots-search"), app.screen.query_one("#slots-scroll")
            self.assertLess(search.region.y, scroll.region.y)
            self.assertIn("1 sessão", str(app.screen.query_one("#session-title").render()))

    async def test_status_meter_says_collecting_without_samples(self):
        app = self._app()
        async with app.run_test(size=(120, 36)) as pilot:
            await self._send(pilot, "/status")
            meter = app.screen.query_one("#meter-cpu")
            meter.update_values([])
            self.assertEqual(str(meter.query_one(".meter-value").render()), "coletando…")

    async def test_log_timeline_compact_without_turn(self):
        app = self._app()
        async with app.run_test(size=(120, 36)) as pilot:
            await self._send(pilot, "/log")
            await pilot.pause(0.3)
            timeline = app.screen.query_one("#log-timeline")
            self.assertTrue(timeline.has_class("-empty"))
            self.assertLessEqual(timeline.region.height, 2)


class TestConfigTabBothWays(_Base):
    """WCAG 2.4.3: Tab e Shift+Tab percorrem menu ↔ opções nos dois sentidos."""

    async def test_tab_and_shift_tab(self):
        app = self._app()
        async with app.run_test(size=(140, 45)) as pilot:
            await self._send(pilot, "/config")
            await pilot.pause(0.5)
            self.assertEqual(app.screen.focused.id, "cfg-menu")
            await pilot.press("tab")
            await pilot.pause()
            self.assertNotEqual(app.screen.focused.id, "cfg-menu")  # foi para as opções
            await pilot.press("shift+tab")
            await pilot.pause()
            self.assertEqual(app.screen.focused.id, "cfg-menu")
            self.assertEqual(app.mode, "chat")                       # Shift+Tab não trocou o modo
