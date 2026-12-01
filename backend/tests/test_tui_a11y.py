"""TUI — acessibilidade, fase P1 da auditoria (docs/auditoria-tui/RELATORIO.md):
avisos que ficam na tela e no /log, prazo extensível no ConfirmScreen, estado
nunca só por cor, rótulos visíveis nos campos e Copilot por texto."""
import logging
import time
from unittest.mock import patch

from tests._stubs import install

install()

from textual.css.query import NoMatches  # noqa: E402

from core.logger import log  # noqa: E402
from tests import test_tui_app as base  # noqa: E402  módulo, não a classe: o pytest coletaria de novo


class _Base(base.TestJarvisApp):
    """Reaproveita setUp/tearDown (banco temporário) e o _app() sem rodar os testes herdados."""


for _name in [n for n in dir(base.TestJarvisApp) if n.startswith("test_")]:
    setattr(_Base, _name, None)


def _buffer_messages():
    return [r["message"] for r in log.buffer.snapshot()]


class TestPersistentWarnings(_Base):
    """WCAG 3.3.1/4.1.3: aviso e erro ficam 10 s na tela e vão para o /log."""

    async def test_warning_lasts_longer_and_goes_to_log(self):
        app = self._app()
        async with app.run_test() as pilot:
            await self._send(pilot, "/comando-que-nao-existe")
            toast = list(app._notifications)[-1]
            self.assertEqual(toast.timeout, base.tui_app.NOTIFY_PERSIST_S)
            self.assertTrue(any("[TUI] Comando desconhecido: /comando-que-nao-existe" in m
                                for m in _buffer_messages()))

    async def test_information_is_not_logged(self):
        app = self._app()
        async with app.run_test():
            app.notify("só um aviso comum xyz-123")
            self.assertFalse(any("xyz-123" in m for m in _buffer_messages()))

    async def test_markup_and_title_in_log(self):
        app = self._app()
        async with app.run_test():
            app.notify("[b]falhou[/b] de novo", title="Boot", severity="error")
            self.assertTrue(any("[TUI] Boot: falhou de novo" in m for m in _buffer_messages()))

    def test_tui_handler_skips_records_already_shown(self):
        handler = base.tui_app._TuiLogHandler(app=None)
        with patch.object(handler, "_app") as app:
            record = logging.LogRecord("x", logging.WARNING, __file__, 1, "msg", None, None)
            record.tui_shown = True
            handler.emit(record)
            app._call_ui.assert_not_called()
            record.tui_shown = False
            handler.emit(record)
            app._call_ui.assert_called_once()


class TestConfirmExtend(_Base):
    """WCAG 2.2.1: "+" dá mais 30 s (até 2×); o "▶" segue o foco."""

    async def test_plus_extends_twice_then_stops(self):
        from frontend.widgets import CONFIRM_SECONDS, ConfirmScreen
        app = self._app()
        async with app.run_test() as pilot:
            screen = ConfirmScreen("Encerrar?")
            app.push_screen(screen)
            await pilot.pause()
            start = screen._deadline
            await pilot.press("plus")
            await pilot.press("plus")
            await pilot.press("plus")  # 3ª vez: já sem extensão
            await pilot.pause()
            self.assertEqual(screen.extensions, 2)
            self.assertAlmostEqual(screen._deadline - start, 2 * CONFIRM_SECONDS)
            self.assertNotIn("dá mais", str(screen.query_one("#confirm-expiry").render()))
            self.assertFalse(screen.check_action("extend", ()))

    async def test_extend_uses_pending_deadline(self):
        from frontend.widgets import ConfirmScreen
        app = self._app()
        calls = []

        def on_extend(seconds):
            calls.append(seconds)
            return None  # pendência já resolvida: nada muda

        async with app.run_test() as pilot:
            screen = ConfirmScreen("Encerrar?", deadline=time.time() + 10, on_extend=on_extend)
            app.push_screen(screen)
            await pilot.pause()
            before = screen._deadline
            await pilot.press("plus")
            self.assertEqual(calls, [30])
            self.assertEqual((screen._deadline, screen.extensions), (before, 0))

    async def test_arrow_follows_focus(self):
        from frontend.widgets import ConfirmScreen
        app = self._app()

        def labels():
            try:
                return str(app.screen.query_one("#confirm-yes").label), str(app.screen.query_one("#confirm-no").label)
            except NoMatches:
                return None  # modal ainda montando

        async def labels_become(expected):
            # com -n auto (CPU disputada) a montagem e o foco chegam alguns ciclos depois
            for _ in range(100):
                if labels() == expected:
                    break
                await pilot.pause(0.05)
            self.assertEqual(labels(), expected)

        async with app.run_test() as pilot:
            app.push_screen(ConfirmScreen("Encerrar?"))
            await labels_become(("s · Encerrar", "▶ n · Manter"))
            self.assertEqual(app.focused.id, "confirm-no")
            await pilot.press("shift+tab")
            await labels_become(("▶ s · Encerrar", "n · Manter"))


class TestNotOnlyColor(_Base):
    """WCAG 1.4.1: filtro ativo, faixa de carga e melhor resultado também em texto."""

    async def test_log_filter_marked_in_text(self):
        app = self._app()
        async with app.run_test() as pilot:
            await self._send(pilot, "/log")
            screen = app.screen
            self.assertEqual(str(screen.query_one("#filter-todos").label), "▸ TODOS")
            await pilot.press("f", "f")  # TODOS → DEBUG → INFO
            self.assertEqual(str(screen.query_one("#filter-info").label), "▸ INFO")
            self.assertEqual(str(screen.query_one("#filter-todos").label), "TODOS")
            self.assertIn("filtro: INFO", str(screen.query_one("#session-title").render()))

    async def test_meter_level_in_text(self):
        app = self._app()
        async with app.run_test() as pilot:
            await self._send(pilot, "/status")
            meter = app.screen.query_one("#meter-cpu")
            meter.update_values([90])
            self.assertEqual(str(meter.query_one(".meter-value").render()), "ALTA · 90%")
            meter.update_values([70])
            self.assertEqual(str(meter.query_one(".meter-value").render()), "MODERADA · 70%")
            meter.update_values([10])
            self.assertEqual(str(meter.query_one(".meter-value").render()), "10%")


class TestInputLabels(_Base):
    """WCAG 3.3.2: rótulo visível na borda, que não some ao digitar."""

    async def test_prompt_palette_and_log_search_have_labels(self):
        app = self._app()
        async with app.run_test() as pilot:
            self.assertEqual(app.query_one("#prompt").border_title, "você ›")
            await pilot.press("ctrl+k")
            await pilot.pause()
            self.assertEqual(app.screen.query_one("#palette-filter").border_title, "busca ›")
            await pilot.press("escape")
            await pilot.pause()
            await self._send(pilot, "/log")
            self.assertEqual(app.screen.query_one("#log-search").border_title, "busca ›")


class TestCopilotTyping(_Base):
    """WCAG 2.1.1: no Copilot, "i" abre o teclado (skills do Copilot por texto)."""

    async def test_i_toggles_typing_and_sends_in_copilot(self):
        app = self._app()
        async with app.run_test() as pilot:
            app.mode = "copilot"
            await pilot.pause()
            prompt, stage = app.query_one("#prompt"), app.query_one("#voice-stage")
            self.assertFalse(prompt.display)
            await pilot.press("i")
            await pilot.pause()
            self.assertTrue(app.copilot_typing)
            self.assertTrue(prompt.display and app.log_view.display)
            self.assertFalse(stage.display)
            self.assertIn("copilot por texto", prompt.border_title)
            await pilot.press(*"abre o bloco")  # o "i" de "abre" vira letra: o prompt tem o foco
            self.assertEqual(prompt.value, "abre o bloco")
            await pilot.press("enter")
            await app.workers.wait_for_complete()
            replies = [m for m in app.query(base.tui_app.MessageView) if m.role == "assistant"]
            self.assertIn("**copilot**: eco de abre o bloco", replies[-1].text)
            await pilot.press("escape")  # volta à voz, não sai
            await pilot.pause()
            self.assertFalse(app.copilot_typing)
            self.assertTrue(stage.display)
            self.assertTrue(app.is_running)

    async def test_i_is_a_letter_in_chat(self):
        app = self._app()
        async with app.run_test() as pilot:
            await pilot.press("i")
            self.assertEqual(app.query_one("#prompt").value, "i")
            self.assertFalse(app.copilot_typing)
            self.assertFalse(app.check_action("copilot_type", ()))

    async def test_back_to_chat_resets_typing(self):
        app = self._app()
        async with app.run_test() as pilot:
            app.mode = "copilot"
            await pilot.pause()
            await pilot.press("i")
            app.mode = "chat"
            await pilot.pause()
            self.assertFalse(app.copilot_typing)
            self.assertEqual(app.query_one("#prompt").border_title, "você ›")
