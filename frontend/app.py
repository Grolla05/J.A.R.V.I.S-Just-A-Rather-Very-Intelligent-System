"""J.A.R.V.I.S — interface de terminal (Textual).

Pacote `frontend` na raiz do repo; consome o backend (core/services) por import
direto — main.py do backend põe a raiz no sys.path. Dois modos, alternados com Shift+Tab:
- CHAT    → conversa por texto com o LLM (skills nunca executam);
- COPILOT → agente SÓ POR VOZ: o campo de texto dá lugar à barra de voz e à orb;
            o mesmo pipeline de stream, com skills liberadas, e a resposta é falada.
"""
import datetime
import inspect
import logging
import os
import re
import threading
import time
from collections import deque

from textual import work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, VerticalScroll
from textual.css.query import NoMatches
from textual.reactive import reactive
from textual.screen import ModalScreen
from textual.widgets import Footer, Static
from textual.worker import get_current_worker

import core.state as state
from core import db, log, settings
from core.llm import LLMError
from frontend.commands import (
    Command,
    confirm_labels,
    dropped_paths,
    is_image_path,
    palette_entries,
    parse,
    parse_dnd_arg,
    parse_focus_arg,
    parse_rota_arg,
    parse_silent_arg,
    plain_confirm_text,
    unescape,
)
from frontend.layout import apply_breakpoints
from frontend.screens import (
    BootScreen,
    CommandPalette,
    HousePartyScreen,
    JarvisScreen,
    LogScreen,
    SessionPicker,
    SettingsScreen,
    ShutdownScreen,
    SkillsScreen,
    StatusScreen,
    UpdateScreen,
    VaultScreen,
    is_trigger,
)
from frontend.sprites import block_bar
from frontend.widgets import (
    ConfirmScreen,
    MessageView,
    PromptInput,
    StatusLine,
    VoiceStage,
)
from services import sessions

MODES = ("chat", "copilot")
STREAM_FLUSH_S = 0.05  # re-render do Markdown no máx. a cada 50 ms durante o stream
NO_REPLY_TEXT = "_Sem resposta do modelo. O Ollama está rodando?_"
LLM_FAILED_SPEECH = "O modelo não respondeu, Senhor. Verifique o Ollama."  # voz: nunca o parcial
MAX_DOCS = 3  # documentos (texto/código/PDF) por mensagem — cada um até core.uploads.DOC_TEXT_MAX
TELEMETRY_HISTORY = 40  # amostras guardadas p/ os sparklines (40 × 3 s = 2 min)
NOTE_CONTEXT_MAX = 4000  # caracteres da nota do /vault que vão ao modelo
WEBWATCH_TICK = 300     # s entre olhadas no Web Watch (cada item tem o próprio WEBWATCH_INTERVAL_MIN)
REMINDER_INTERVAL = 30  # s entre checagens de lembretes (agenda + pedidos); a agenda tem cache próprio
EXPLAIN_SNIPPET_MAX = 6000  # caracteres do trecho a explicar (cabe no contexto do modelo local)
MIC_KHZ = 16  # taxa padrão do sr.Microphone (services/listen.py) — mostrada no topo do Copilot
NOTIFY_PERSIST_S = 10  # s de aviso/erro na tela (o padrão de 5 s some antes de dar para ler; WCAG 2.2.1)
_MARKUP_TAG = re.compile(r"\[/?[a-z][^\]]*\]")


def _presentation_silent():
    from services.presentation import is_silent
    return is_silent()


def _default_stream(text, session_id, images, mode, on_route=None, force_chat=False):
    from services.brain import execute_command_stream
    return execute_command_stream(text, session_id=session_id, images=images, mode=mode, on_route=on_route,
                                  force_chat=force_chat)


def _accepts(fn, name):
    """A função aceita o argumento `name`? (fakes antigos dos testes não aceitam os novos)."""
    try:
        return name in inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return False


class _DefaultVoice:
    """Sentidos reais (mic + TTS), importados só quando usados — import lazy
    mantém o boot sem microfone/pygame. Os testes injetam um fake."""

    def listen(self, on_level=None):
        from services.listen import listen
        return listen(on_level=on_level)

    def speak(self, text, force=False):
        from services.speak import speak
        speak(text, show=False, force=force)

    def pause(self):
        from services.listen import ear_pause
        ear_pause()

    def resume(self):
        from services.listen import ear_resume
        ear_resume()


def _now_hhmm():
    return time.strftime("%H:%M")


class JarvisApp(App, inherit_bindings=False):
    # inherit_bindings=False: sem o ctrl+q do App base (sair é Esc); o ctrl+c dele é recolocado abaixo.
    CSS_PATH = "jarvis.tcss"
    TITLE = "J.A.R.V.I.S"
    ENABLE_COMMAND_PALETTE = False

    BINDINGS = [
        # priority: sobrepõe o focus_previous padrão do Textual
        Binding("shift+tab", "toggle_mode", "Modo", priority=True),
        Binding("ctrl+n", "new_session", "Nova"),
        Binding("ctrl+o", "sessions", "Sessões"),
        Binding("ctrl+r", "regen", "Regenerar"),
        Binding("ctrl+t", "toggle_voice", "Voz"),
        # Copilot por texto (WCAG 2.1.1: quem não pode falar também usa as skills).
        # Sem priority: com o prompt focado o "i" é só uma letra digitada.
        Binding("i", "copilot_type", "Digitar"),
        # priority: o Input do Textual usa Ctrl+K para "apagar até o fim"
        Binding("ctrl+k", "palette", "Menu", priority=True),
        # Esc: cancela a edição, interrompe o stream ou (sem nada em andamento) sai.
        # Fora do rodapé. Nas telas cheias o Esc delas (Voltar) vem antes.
        Binding("escape", "cancel", "Parar", show=False),
        Binding("ctrl+l", "clear", "Limpar", show=False),
        Binding("ctrl+c", "help_quit", show=False, system=True),
    ]

    # init=False: os watchers consultam widgets que só existem após o compose
    mode = reactive("chat", init=False)
    critical = reactive(False, init=False)
    busy = reactive(False, init=False)

    def __init__(self, stream_fn=None, start_services=True, voice=None, boot_fn=None, start_mode=None,
                 quiet_boot=False, update_fn=None, install_fn=None, snooze_fn=None):
        """`boot_fn(report)` (core.boot.run_boot) mostra a tela de boot antes da
        conversa; None (testes, `start_services=False`) pula direto pro chat.
        `start_mode="copilot"` (main.py --copilot, aberto pelo Win+J) entra no
        Copilot assim que a conversa aparece. `quiet_boot=True` (também do
        --copilot) roda as checagens do boot em segundo plano, sem a tela de
        boot: a interface já abre pronta e só os problemas viram notificação.
        `update_fn()` (core.updater.check_available) roda numa thread depois do
        boot; devolvendo {"version", "current"} abre a UpdateScreen. Enter
        chama `install_fn()` (core.updater.request_install; None = prévia,
        não instala) e, se o pedido saiu, a TUI fecha para o setup rodar. Esc
        chama `snooze_fn(version)` (core.updater.snooze: adia 24 h)."""
        super().__init__()
        self._update_fn = update_fn
        self._install_fn = install_fn
        self._snooze_fn = snooze_fn
        self._quiet_boot = quiet_boot
        self._start_mode = start_mode if start_mode in MODES else None
        self._presence_stop = threading.Event()  # encerra a escuta dos sinais do agente
        self._stream_fn = stream_fn or _default_stream
        self._start_services = start_services
        self._boot_fn = boot_fn
        self._shutting_down = False
        self.voice = voice or _DefaultVoice()
        self._clip_monitor = None
        self._net_watch = None
        self._clip_last_suggest = -1e9
        # Registro de insights pós-turno: fn(mensagem, resposta, origem) -> título | None.
        # Só com serviços (testes injetam um fake aqui).
        self._insight_fn = self._default_insight if start_services else None
        # Energia (core/power.py): nvidia-smi + kWh no banco; testes injetam um fake
        self._power_fn = self._read_power if start_services else None
        self.session_id = sessions.new_session_id()
        self.session_title = sessions.DEFAULT_TITLE
        self.pending_image = None   # anexo aguardando a próxima mensagem
        self.pending_note = None    # nota do /vault aguardando a próxima mensagem
        self.pending_docs = []      # documentos (texto/código/PDF) aguardando a próxima mensagem
        self.edit_message_id = None  # id da msg sendo editada (↑ / /edit)
        self.copilot_typing = False
        # Acessibilidade (/config → ACESSIBILIDADE): lidas no on_mount e no on_pref_changed
        self.reduce_motion = False   # sem animação: orb parada, texto inteiro, sem CRT
        self.high_contrast = False   # classe -hc no app (jarvis.tcss); NO_COLOR liga sozinho  # Copilot com teclado (tecla i): conversa + prompt no lugar da tela de voz
        self._voice_thread = None
        self._voice_stop = threading.Event()  # encerra o loop de voz junto com o app
        self._telemetry = ""
        self._session_info = "nova sessão"  # "sessão N de M" (cache, evita SQL a cada refresh)
        # Histórico curto da telemetria (sparklines do /status) e último turno
        # com skill (timeline do /log). Só a thread da UI escreve aqui.
        self.telemetry_history = {name: deque(maxlen=TELEMETRY_HISTORY)
                                  for name in ("CPU", "RAM", "GPU", "REDE")}
        self.last_skill_turn = None
        self.last_net = (0.0, 0.0)
        self.health = {}  # {"OLL": (status, detalhe), ...} — core.health, a cada HEALTH_INTERVAL

    # ------------------------------------------------------------------ layout
    def compose(self) -> ComposeResult:
        with Horizontal(id="topbar"):
            yield Static("J.A.R.V.I.S", id="brand")
            yield Static(id="mode-badge")
            yield Static(id="session-title")
            yield Static(id="topbar-info")
        yield VerticalScroll(id="log")
        yield Static(id="attachbar")
        prompt = PromptInput(id="prompt", placeholder="Fale com o JARVIS…  (Ctrl+K menu)")
        prompt.border_title = "você ›"  # rótulo visível: o placeholder some ao digitar (WCAG 3.3.2)
        yield prompt
        yield VoiceStage(id="voice-stage")
        # Telemetria e atalhos dividem UMA linha (canvas "JARVIS TUI")
        with Horizontal(id="statusbar", classes="statusbar"):
            yield StatusLine(id="status-left", classes="status-left")
            yield Footer(show_command_palette=False)

    def on_mount(self):
        self._main_thread = threading.get_ident()
        self.main_screen.query_one("#attachbar").display = False
        self.main_screen.query_one("#voice-stage").display = False
        apply_breakpoints(self.main_screen, *self.size)
        self._apply_a11y_prefs()
        self._refresh_counts()
        self._refresh_topbar()
        self._refresh_status()
        self.main_screen.query_one("#prompt").focus()
        state.announce = self._announce_from_any_thread
        if self._start_services:
            log.use_tui(_TuiLogHandler(self))
            state.sys_monitor.brain_callback = self._on_system_alert
            state.sys_monitor.start_proactive_monitor(interval=5)
            self.set_interval(settings.TELEMETRY_INTERVAL, self._poll_telemetry)
            self._poll_telemetry()
            # Saúde só depois do boot: a tela de boot já checa tudo, e duas
            # threads mexendo no PortAudio ao mesmo tempo derrubavam o processo.
            self.set_interval(settings.HEALTH_INTERVAL, self._poll_health)
            if not self._boot_fn:
                self._poll_health()
            self._boot_greeting()
            self.set_interval(REMINDER_INTERVAL, self._poll_reminders)
            self.set_interval(WEBWATCH_TICK, self._poll_webwatch)
            self._sync_clipboard_monitor()
            self._sync_net_watch()
            self._register_presence()
        else:
            self.add_system("`[ OK ]` Sistemas online.")
        if self._boot_fn and self._quiet_boot:
            self._apply_start_mode()
            self._silent_boot()
            self._check_update()
        elif self._boot_fn:
            from core.boot import STEPS
            self.push_screen(BootScreen(self._boot_fn, total_steps=len(STEPS)), self._boot_closed)
        else:
            self._apply_start_mode()
            self._check_update()

    def _boot_closed(self, _result=None):
        self.main_screen.query_one("#prompt").focus()
        if self._start_services:
            self._poll_health()
        self._apply_start_mode()
        self._check_update()

    # ------------------------------------------------- atualização disponível
    def _check_update(self):
        if self._update_fn is not None:
            self.run_worker(self._read_update, thread=True, group="update", exclusive=True)

    def _read_update(self):
        try:
            info = self._update_fn()
        except Exception as e:
            log.debug(f"Verificação de atualização falhou: {e}")
            info = None
        if info:
            self.call_from_thread(self._show_update, info)

    def _show_update(self, info):
        if self._shutting_down or isinstance(self.screen, UpdateScreen):
            return
        log.info(f"Atualização disponível: v{info['current']} → v{info['version']}.")
        self.push_screen(UpdateScreen(info["current"], info["version"]),
                         lambda proceed: self._update_chosen(proceed, info["version"]))

    def _update_chosen(self, proceed=True, version=""):
        if not proceed:
            if self._snooze_fn is not None:
                try:
                    self._snooze_fn(version)
                except Exception as e:
                    log.debug(f"Adiamento da atualização falhou: {e}")
            self.notify(f"Atualização v{version} adiada por 24 h.", title="Atualização")
            return
        if self._install_fn is None:
            self.notify("Prévia da tela de atualização: nada foi instalado.", title="Atualização")
            return
        self.run_worker(self._request_install, thread=True, group="update", exclusive=True)

    def _request_install(self):
        status = self._install_fn()
        self.call_from_thread(self._install_requested, status)

    def _install_requested(self, status):
        if status == "failed":
            self.notify("Não consegui iniciar a atualização. Tento na próxima abertura.",
                        title="Atualização", severity="warning")
            return
        log.info(f"Atualização pedida ({status}); fechando a TUI para o setup.")
        self.shutdown_jarvis()

    @work(thread=True, exclusive=True, group="boot")
    def _silent_boot(self):
        """Boot sem tela (aberto pelo agente): mesmas checagens, sem a do
        microfone — o Copilot já abre o mic, e duas threads no PortAudio ao
        mesmo tempo derrubam o processo."""
        from core.boot import DONE, MIC_STEP, STEPS
        problems = []

        def report(name, status, detail):
            if name != DONE and status in ("warn", "fail"):
                problems.append(f"{name}: {detail}" if detail else name)

        try:
            self._boot_fn(report, steps=tuple(s for s in STEPS if s[0] != MIC_STEP))
        except Exception as e:
            log.warning(f"Boot silencioso falhou: {e}")
            problems.append(str(e)[:60])
        self.call_from_thread(self._silent_boot_done, problems)

    def _silent_boot_done(self, problems):
        for problem in problems:
            self.notify(problem, title="Boot", severity="warning")
        if self._start_services:
            self._poll_health()

    def _apply_start_mode(self):
        """Fim do boot: entra no modo pedido e atende o atalho de explicar que abriu a TUI."""
        if self._start_mode and self._start_mode != self.mode:
            self.mode = self._start_mode
        self._start_mode = None
        self._take_explain()

    # ------------------------------------------- agente residente (Win+J)
    def _register_presence(self):
        """Anuncia esta TUI ao agente (tui.json) e escuta os sinais dele."""
        try:
            from core import presence
            from core.window_utils import find_terminal_window
            presence.register_tui(find_terminal_window())
            presence.wait_signals(lambda name: self._call_ui(self._on_summon, name), self._presence_stop)
        except Exception as e:
            log.debug(f"Presença para o agente indisponível: {e}")

    def _unregister_presence(self):
        self._presence_stop.set()
        if not self._start_services:
            return
        try:
            from core import presence
            presence.unregister_tui()
        except Exception as e:
            log.debug(f"Falha ao remover a presença: {e}")

    def _on_summon(self, name):
        """Sinal do agente: SUMMON -> Copilot (fecha telas cheias e a paleta);
        TO_CHAT -> Chat. O ConfirmScreen (ação crítica) nunca é fechado."""
        if not self.is_running or self._shutting_down:
            return
        if name == "SUMMON":
            while len(self.screen_stack) > 1 and not isinstance(self.screen, (ConfirmScreen, BootScreen, UpdateScreen)):
                self.pop_screen()
            self.mode = "copilot"
        elif name == "TO_CHAT":
            self.mode = "chat"
        elif name == "EXPLAIN":
            self._take_explain()

    # ------------------------------------------ explicar seleção (Ctrl+Alt+E)
    def _take_explain(self):
        """Trecho deixado pelo agente (explain.json): vira um turno do Chat.
        Chamado pelo sinal EXPLAIN e depois do boot (TUI aberta pelo atalho)."""
        if not self._start_services or self._shutting_down:
            return
        try:
            from core import presence
            text = presence.take_explain()
        except Exception as e:
            log.debug(f"Trecho para explicar indisponível: {e}")
            return
        if not text:
            return
        while len(self.screen_stack) > 1 and not isinstance(self.screen, (ConfirmScreen, BootScreen, UpdateScreen)):
            self.pop_screen()
        self.explain_snippet(text, source="seleção")

    def explain_snippet(self, text, source="seleção"):
        """Explica um trecho (código, erro ou texto) como turno normal do Chat: fica
        no histórico da sessão, então dá para continuar perguntando sobre ele.
        Vai direto ao LLM (`force_chat`) — o conteúdo do trecho nunca vira skill."""
        from core import clipboard
        from core.prompts import load_prompt
        snippet = (text or "").strip()[:EXPLAIN_SNIPPET_MAX]
        if not snippet:
            return False
        if self.busy:
            self.notify("Aguarde a resposta atual para eu explicar o trecho (Esc interrompe).", severity="warning")
            return False
        if self.mode != "chat":
            self.mode = "chat"
        kind = clipboard.classify(snippet)
        is_error = kind == "error"
        label = {"error": "erro", "code": "código"}.get(kind, "texto")
        fence = "~~~" if "```" in snippet else "```"
        shown = f"Explique este {'erro' if is_error else 'trecho'}:\n\n{fence}\n{snippet}\n{fence}"
        model_text = load_prompt("explain_error.md" if is_error else "explain_code.md", snippet=snippet, question="")
        reply = self._begin_turn(shown, user_meta=f"{_now_hhmm()} · {source} · {label}")
        self._stream(shown, None, "chat", self.session_id, reply, model_text, True)
        return True

    # ---------------------------------------------------------------- helpers
    @property
    def log_view(self) -> VerticalScroll:
        return self.main_screen.query_one("#log", VerticalScroll)

    def add_message(self, role, text, meta=""):
        view = MessageView(role, text, meta=meta)
        self.log_view.mount(view)
        self.log_view.scroll_end(animate=False)
        return view

    def add_system(self, text):
        return self.add_message("system", text)

    def _call_ui(self, fn, *args):
        """Executa na thread da UI, venha a chamada de onde vier."""
        if threading.get_ident() == getattr(self, "_main_thread", None):
            return fn(*args)
        return self.call_from_thread(fn, *args)

    def _refresh_counts(self):
        """Recalcula 'sessão N de M' (consulta o SQLite)."""
        recent = sessions.get_recent_sessions(50)
        ids = [s["id"] for s in recent]
        if self.session_id in ids:
            self._session_info = f"sessão {ids.index(self.session_id) + 1} de {len(ids)}"
        else:
            self._session_info = "nova sessão"

    def _refresh_topbar(self):
        self.main_screen.query_one("#mode-badge", Static).update("COPILOT" if self.mode == "copilot" else "CHAT")
        title = (self.session_title or sessions.DEFAULT_TITLE).replace("\n", " ")[:70]
        self.main_screen.query_one("#session-title", Static).update(title)
        if self.critical:
            # Só o selo, como no canvas; os motivos vão para o log (notificação + /log)
            info = "⚠ PROTOCOLO CRÍTICO"
        elif self.mode == "copilot":
            info = f"mic {settings.MIC_INDEX} · {MIC_KHZ} kHz"
        else:
            info = self._session_info
        self.main_screen.query_one("#topbar-info", Static).update(info)

    def status_text(self):
        """Lado esquerdo da linha de status: telemetria · foco · voz · ocupado.
        O modelo fica no /config → MODELO; a saúde no /status (falhas novas viram notificação)."""
        voice = "voz on" if state.voice_enabled else "voz off"
        busy = "   ▚ pensando…" if self.busy else ""
        parts = [p for p in (self._telemetry, self._focus_badge(), voice) if p]
        return "   ".join(parts) + busy

    def _refresh_status(self):
        try:
            line = self.main_screen.query_one("#status-left", StatusLine)
        except NoMatches:
            return  # app fechando: um worker terminou depois da tela ser desmontada
        line.update(self.status_text())

    def on_resize(self, event):
        """Refluxo da conversa (WCAG 1.4.10): -narrow/-tiny/-short (frontend/layout.py)."""
        if self.screen_stack:
            apply_breakpoints(self.main_screen, event.size.width, event.size.height)

    # --------------------------------------------------------------- watchers
    @property
    def main_screen(self):
        """Tela da conversa — com um modal aberto, self.screen é o modal."""
        return self.screen_stack[0]

    def watch_mode(self, mode):
        copilot = mode == "copilot"
        if not copilot:
            self.copilot_typing = False
        self.main_screen.set_class(copilot, "-copilot")
        self._apply_body()
        self._set_voice(copilot)  # Copilot é só por voz; o Chat é só texto
        self._refresh_topbar()
        self.refresh_bindings()

    def _apply_body(self):
        """Copilot = tela de voz inteira (canvas): a conversa some, mas segue
        gravada na sessão e volta ao trocar para o Chat. Com `copilot_typing`
        (tecla i) a conversa e o prompt voltam, com as skills do Copilot."""
        copilot = self.mode == "copilot"
        voice_view = copilot and not self.copilot_typing
        prompt = self.main_screen.query_one("#prompt", PromptInput)
        prompt.display = not voice_view
        prompt.border_title = "você › copilot por texto · Esc volta à voz" if copilot and not voice_view else "você ›"
        self.main_screen.query_one("#voice-stage").display = voice_view
        self.log_view.display = not voice_view
        if not voice_view:
            prompt.focus()
        else:
            self.set_focus(None)

    def action_copilot_type(self):
        """Tecla i no Copilot: alterna entre a tela de voz e digitar (a voz segue ligada)."""
        if self.mode != "copilot":
            return
        self.copilot_typing = not self.copilot_typing
        self._apply_body()
        self.refresh_bindings()

    # Atalhos da conversa que não valem dentro das telas cheias (/status, /log…)
    _CONVERSATION_ACTIONS = {"toggle_mode", "new_session", "sessions", "regen", "toggle_voice", "cancel", "clear",
                             "copilot_type",
                             "palette"}

    def check_action(self, action, parameters):
        if action in self._CONVERSATION_ACTIONS and isinstance(self.screen, (JarvisScreen, UpdateScreen)):
            return False
        # Em modal (ConfirmScreen, paleta, sessões) o Shift+Tab volta a ser "foco
        # anterior": trocar o modo atrás de um diálogo crítico ligava a voz sem querer.
        if action == "toggle_mode" and isinstance(self.screen, ModalScreen):
            return False
        # ^t no Copilot não faz sentido (a voz já está ligada): some do rodapé
        if action == "toggle_voice" and self.mode == "copilot":
            return False
        if action == "copilot_type" and (self.mode != "copilot" or isinstance(self.screen, ModalScreen)):
            return False
        return True

    def watch_critical(self, critical):
        self.main_screen.set_class(critical, "-critical")
        self._refresh_topbar()

    def watch_busy(self, _busy):
        self._refresh_status()

    # ---------------------------------------------------------- notificações
    def notify(self, message, *, title="", severity="information", timeout=None, markup=True, log_it=True):
        """Toast da TUI. Aviso e erro ficam NOTIFY_PERSIST_S na tela e vão para o
        /log (WCAG 3.3.1/4.1.3: antes sumiam em 5 s sem deixar rastro). Telas e
        widgets chamam self.notify, que chega aqui. `log_it=False` = o aviso veio
        do próprio log (_TuiLogHandler), não registra de novo."""
        if severity in ("warning", "error"):
            if timeout is None:
                timeout = NOTIFY_PERSIST_S
            if log_it:
                text = str(message)
                if markup:
                    text = _MARKUP_TAG.sub("", text)
                text = f"{title}: {text}" if title else text
                (log.error if severity == "error" else log.warning)(f"[TUI] {text}", shown=True)
        super().notify(message, title=title, severity=severity, timeout=timeout, markup=markup)

    # ---------------------------------------------------------------- actions
    def action_toggle_mode(self):
        self.mode = MODES[(MODES.index(self.mode) + 1) % len(MODES)]

    def action_new_session(self):
        if self.busy:
            return
        self.session_id = sessions.new_session_id()
        self.session_title = sessions.DEFAULT_TITLE
        self.edit_message_id = None
        self.log_view.remove_children()
        self._refresh_counts()
        self._refresh_topbar()
        self.add_system("Nova sessão iniciada.")

    def action_sessions(self):
        if self.busy:
            return
        self.push_screen(SessionPicker(sessions.get_recent_sessions(20), self.session_id, service=sessions),
                         self._open_session)

    def action_regen(self):
        if self.busy:
            return
        last_user = self._last_user_message()
        if not last_user:
            self.notify("Nada para regenerar.", severity="warning")
            return
        sessions.delete_history_from(self.session_id, last_user["id"])
        self.load_session(self.session_id)
        self.send(last_user["content"])

    def action_edit_last(self):
        if self.busy:
            return
        last_user = self._last_user_message()
        if not last_user:
            return
        self.edit_message_id = last_user["id"]
        prompt = self.main_screen.query_one("#prompt", PromptInput)
        prompt.value = last_user["content"]
        prompt.cursor_position = len(prompt.value)
        self.notify("Editando a última mensagem — Enter reenvia, Esc cancela.")

    def action_cancel(self):
        """Esc na conversa: cancela a edição → interrompe a resposta → sai (CRT; Esc de novo sai já)."""
        if self.edit_message_id is not None:
            self.edit_message_id = None
            self.main_screen.query_one("#prompt", PromptInput).value = ""
            return
        if self.busy:
            self.workers.cancel_group(self, "chat")
            return
        if self.copilot_typing:  # Esc no Copilot por texto volta à tela de voz, não sai
            self.action_copilot_type()
            return
        self.shutdown_jarvis()

    def action_clear(self):
        self.log_view.remove_children()

    def action_palette(self):
        """Ctrl+K / /menu: paleta "▶ SELECT" com comandos, modo, foco e skills."""
        if isinstance(self.screen, (CommandPalette, ConfirmScreen)):
            return
        try:
            from services.skill_settings import list_skills
            skills = list_skills()
        except Exception as e:
            log.debug(f"Skills fora da paleta: {e}")
            skills = []
        self.push_screen(CommandPalette(palette_entries(skills, self.mode)), self._palette_chosen)

    def _palette_chosen(self, entry):
        if entry is None:
            self._focus_prompt()
            return
        if entry.kind == "command":
            self.run_command(Command(entry.value))
        elif entry.kind == "prefill":
            prompt = self.main_screen.query_one("#prompt", PromptInput)
            prompt.value = entry.value
            prompt.cursor_position = len(prompt.value)
            prompt.focus()
        elif entry.kind == "mode":
            self.mode = entry.value
        elif entry.kind == "focus":
            self._focus_action((entry.value, None), "")
        elif entry.kind == "skill":
            intent, enable = entry.value
            self._skills(f"{'on' if enable else 'off'} {intent}")
        if entry.kind != "prefill":
            self._focus_prompt()

    def _focus_prompt(self):
        if self.mode == "chat" and not isinstance(self.screen, JarvisScreen):
            self.main_screen.query_one("#prompt", PromptInput).focus()

    def action_toggle_voice(self):
        """Voz = Copilot: ^t (ou /voice) entra no Copilot ou volta ao Chat."""
        self.mode = "chat" if self.mode == "copilot" else "copilot"

    def _set_voice(self, on):
        if on == state.voice_enabled:
            return
        state.voice_enabled = on
        if on:
            self._ensure_voice_thread()
            self.add_system("Copilot por voz ativo. Diga \"Jarvis\" e peça uma ação.")
        else:
            try:
                self.voice.pause()
            except Exception as e:
                log.debug(f"Falha ao pausar o microfone: {e}")
            self.add_system("Voz desativada — de volta ao Chat.")
        self._refresh_status()

    async def action_quit(self):
        self.shutdown_jarvis()

    # --------------------------------------------------------------- sessions
    def _open_session(self, session_id):
        if session_id:
            self.load_session(session_id)

    def load_session(self, session_id):
        self.session_id = session_id
        self.session_title = sessions.get_session_title(session_id)
        self.edit_message_id = None
        self.log_view.remove_children()
        for msg in sessions.get_chat_history(session_id, 50):
            meta = msg["time"] + (f" · anexo: {msg['attachment']}" if msg["attachment"] else "")
            self.add_message(msg["role"], msg["content"], meta=meta)
        self._refresh_counts()
        self._refresh_topbar()

    def _last_user_message(self):
        history = sessions.get_chat_history(self.session_id, 50)
        return next((m for m in reversed(history) if m["role"] == "user"), None)

    # ------------------------------------------------------------------ input
    def on_input_submitted(self, event: PromptInput.Submitted):
        text = event.value.strip()
        event.input.value = ""
        if not text:
            return
        dropped = dropped_paths(text)
        if dropped:  # terminal sem bracketed paste: o caminho chegou como teclas
            self._attach_dropped(dropped)
            return
        command = parse(text)
        if command:
            self.run_command(command)
            return
        if is_trigger(text):
            self.push_screen(HousePartyScreen())  # easter egg: não vai ao modelo
            return
        if self.busy:
            self.notify("Aguarde a resposta atual (Esc interrompe).", severity="warning")
            event.input.value = text
            return
        if self.edit_message_id is not None:
            sessions.delete_history_from(self.session_id, self.edit_message_id)
            self.edit_message_id = None
            self.load_session(self.session_id)
        self.send(unescape(text))

    def run_command(self, cmd):
        name, arg = cmd.name, cmd.arg
        if not cmd.known:
            self.notify(f"Comando desconhecido: /{name}. Ctrl+K lista todos.", severity="warning")
        elif name == "menu":
            self.action_palette()
        elif name == "new":
            self.action_new_session()
        elif name == "sessions":
            self.action_sessions()
        elif name == "rename":
            if not arg:
                self.notify("Uso: /rename <título>", severity="warning")
            elif sessions.update_session_title(self.session_id, arg):
                self.session_title = arg
                self._refresh_topbar()
        elif name == "pin":
            current = next((s for s in sessions.get_recent_sessions(50) if s["id"] == self.session_id), None)
            pinned = not (current and current["is_pinned"])
            if sessions.toggle_session_pin(self.session_id, pinned):
                self.notify("Sessão fixada." if pinned else "Sessão desafixada.")
        elif name == "regen":
            self.action_regen()
        elif name == "edit":
            self.action_edit_last()
        elif name == "attach":
            self._attach(arg)
        elif name == "detach":
            self.pending_note = None
            self.pending_docs = []
            self._set_pending_image(None)
        elif name == "mode":
            if arg in MODES:
                self.mode = arg
            elif arg:
                self.notify("Uso: /mode chat | copilot", severity="warning")
            else:
                self.action_toggle_mode()
        elif name == "voice":
            self.action_toggle_voice()
        elif name == "skills":
            self._skills(arg)
        elif name == "status":
            self.push_screen(StatusScreen())
        elif name == "log":
            self.push_screen(LogScreen())
        elif name == "vault":
            self.push_screen(VaultScreen(arg), self._use_note)
        elif name == "web":
            self._web(arg)
        elif name == "checar":
            self._checar(arg)
        elif name == "formulario":
            self._formulario(arg)
        elif name == "gh":
            self._gh(arg)
        elif name == "briefing":
            self.tool_reply("briefing", self._make_briefing, speak=True)
        elif name == "rota":
            self._rota(arg)
        elif name == "clip":
            self._clip(arg)
        elif name == "ideia":
            self._idea(arg)
        elif name == "lembrete":
            self._lembrete(arg)
        elif name == "vigiar":
            self._vigiar(arg)
        elif name == "rede":
            self._rede(arg)
        elif name == "email":
            self._email(arg)
        elif name in ("instalar", "baixar"):
            from services import software
            if not arg.strip():
                self.notify(f"Uso: /{name} <programa>", severity="warning")
            else:
                action = software.INSTALL if name == "instalar" else software.DOWNLOAD
                self.tool_reply(f"{name} · {arg.strip()}", software.request, arg.strip(), action)
        elif name == "focus":
            self._focus_action(parse_focus_arg(arg), "Uso: /focus [minutos|stop|skip|status]")
        elif name == "dnd":
            self._focus_action(parse_dnd_arg(arg), "Uso: /dnd [on|off|minutos]")
        elif name == "silent":
            self._silent(arg)
        elif name == "config":
            self.push_screen(SettingsScreen())
        elif name == "clear":
            self.action_clear()
        elif name == "quit":
            self.shutdown_jarvis()

    # ------------------------------------------------------- ferramentas (/web…)
    def tool_reply(self, meta, fn, *args, speak=False):
        """Bolha do JARVIS preenchida por `fn(*args)` rodando num worker de thread."""
        view = self.add_message("assistant", "_Processando…_", meta=meta)
        self._tool_worker(view, fn, args, speak)
        return view

    @work(thread=True, group="tools")
    def _tool_worker(self, view, fn, args, speak):
        try:
            text = fn(*args)
            if text is not None and not isinstance(text, str):   # stream (ex.: resumo de e-mail)
                text = "".join(chunk for chunk in text if chunk)
            text = text or "Nada a relatar, Senhor."
        except Exception as e:
            log.error(f"Ferramenta '{getattr(fn, '__name__', fn)}' falhou: {e}")
            text = f"**Erro:** `{e}`"
        self.call_from_thread(view.set_text, text)
        pending_action = state.pending_critical_action
        if pending_action and pending_action.get("on_confirm") and pending_action.get("owner", "local") == "local":
            # A ferramenta armou uma confirmação (ex.: enviar e-mail): abre o ConfirmScreen.
            self.call_from_thread(self._ask_pending_confirmation, pending_action.get("question", text))
        if speak:
            self._speak_always(text)

    BRIEFING_INTENT = "DAILY_BRIEFING"

    def _turn_was_briefing(self, command):
        turn = self.last_skill_turn
        return bool(turn and turn.get("command") == command and turn.get("intent") == self.BRIEFING_INTENT)

    def _speak_always(self, text):
        """Fala em qualquer modo (o briefing é sempre falado). Com a voz ligada
        o ouvido pausa durante a fala para não se escutar (wake word na resposta)."""
        listening = state.voice_enabled
        if listening:
            self.voice.pause()
        try:
            self.voice.speak(text, force=True)
        except Exception as e:
            log.warning(f"Não consegui falar a resposta: {e}")
        finally:
            if listening:
                self.voice.resume()

    def _silent(self, arg):
        """/silent — Modo Apresentação (services.presentation): só estado em memória, roda na UI."""
        from services import presentation
        action = parse_silent_arg(arg)
        if action is None:
            self.notify("Uso: /silent [on|off]", severity="warning")
            return
        text = presentation.toggle() if action == "toggle" else presentation.set_manual(action == "on")
        self.add_system(text)
        self._refresh_status()

    def _focus_action(self, parsed, usage):
        """Pomodoro/Não Perturbe (services.focus) num worker: mexe em registro e banco."""
        if parsed is None:
            self.notify(usage, severity="warning")
            return
        action, minutes = parsed
        self.tool_reply(f"foco · {action}", self._apply_focus, action, minutes)

    def _apply_focus(self, action, minutes):
        from services.focus import focus
        text = focus.apply(action, minutes)
        self._call_ui(self._refresh_status)
        return text

    @staticmethod
    def _focus_badge():
        try:
            from services import notify_filter
            from services.focus import focus
            return focus.badge() or notify_filter.badge()
        except Exception as e:
            log.debug(f"Selo de foco indisponível: {e}")
            return ""

    def _web(self, query):
        if not query:
            self.notify("Uso: /web <pergunta>", severity="warning")
            return
        from core import web
        self.tool_reply(f"web · {query[:40]}", web.research, query)

    _GH_ALIASES = {"prs": "open_prs", "pr": "open_prs", "issues": "issues", "issue": "issues",
                   "commit": "last_commit", "ci": "ci", "actions": "ci"}

    def _gh(self, arg):
        from core import github_client
        parts = arg.split()
        action = self._GH_ALIASES.get(parts[0].lower(), None) if parts else "open_prs"
        if action is None:
            self.notify("Uso: /gh [prs|issues|commit|ci] [dono/repo]", severity="warning")
            return
        repo = parts[1] if len(parts) > 1 else None
        self.tool_reply(f"github · {parts[0] if parts else 'prs'}", github_client.run_read, action, repo)

    @staticmethod
    def _make_briefing():
        from core import briefing
        from services import user_prefs
        text = briefing.generate(include_news=user_prefs.get("briefing_news"))
        briefing.mark_ran()
        return text

    def _rota(self, arg):
        from core import traffic
        parsed = parse_rota_arg(arg)
        if parsed is None:
            self.notify("Uso: /rota <local> <endereço> (ex.: /rota faculdade Av. Paulista, 1000)",
                        severity="warning")
        elif parsed[0] == "list":
            self.tool_reply("locais", traffic.places_text)
        else:
            self.tool_reply(f"rota · {parsed[1]}", traffic.set_place, parsed[1], parsed[2])

    # ------------------------------------------------------- aviso de saída
    def _check_commute_alert(self, now=None):
        """No tick da telemetria (sem timer próprio): clima + trânsito + 1º compromisso
        no horário escolhido em /config → ROTINAS, dias úteis, 1×/dia."""
        from core import traffic
        from services import user_prefs
        now = now or datetime.datetime.now()
        try:
            due = traffic.alert_due(user_prefs.get("commute_alert"), now, db.get_config(traffic.ALERT_LAST_KEY))
        except Exception as e:
            log.debug(f"Aviso de saída indisponível: {e}")
            return False
        if not due:
            return False
        db.save_config(traffic.ALERT_LAST_KEY, now.date().isoformat())
        self.tool_reply("aviso de saída", self._make_commute_alert, speak=not state.dnd_active)
        return True

    @staticmethod
    def _make_commute_alert():
        from core import google_calendar, traffic
        from core.weather import get_weather_context
        lines = ["**Hora de sair, Senhor.**"]
        for label, fn in (("Clima", get_weather_context), ("Trânsito", traffic.commute_line),
                          ("Agenda", google_calendar.summary)):
            try:
                value = fn()
            except Exception as e:
                log.warning(f"Aviso de saída: '{label}' falhou: {e}")
                value = None
            if value:
                lines.append(f"- **{label}:** {value}")
        if len(lines) == 1:
            lines.append("- Sem dados de clima, trânsito ou agenda agora.")
        return "\n".join(lines)

    # ---------------------------------------------------------------- lembretes
    def _poll_reminders(self):
        """Tick próprio (REMINDER_INTERVAL): a agenda faz HTTP, então nada disso roda na UI."""
        if not self._shutting_down:
            self.run_worker(self._check_reminders, thread=True, group="reminders", exclusive=True)

    def _check_reminders(self, now=None):
        from services import reminders
        for item in reminders.collect(now):
            self._deliver_reminder(item)

    def _deliver_reminder(self, item, meta="lembrete"):
        """Thread de lembretes: mostra o aviso na conversa e fala. Aviso comum (LEAD)
        respeita o silêncio — vai para o backlog do Não Perturbe; os urgentes (hora de
        sair, início iminente, lembrete pedido) sempre aparecem, só sem voz no silêncio."""
        from services import notify_filter
        from services.focus import remember_alert
        text = item["text"]
        ctx = notify_filter.context()
        prio = notify_filter.CRITICAL if item.get("urgent") else notify_filter.NORMAL
        if notify_filter.decide(prio, ctx) == notify_filter.DEFER:
            remember_alert(text)
            return
        self.call_from_thread(self.add_message, "assistant", text, f"{meta} · {_now_hhmm()}")
        if not notify_filter.quiet_reason(ctx):
            self._speak_always(text)

    _LEMBRETE_RM = ("rm", "remover", "remove", "cancelar", "cancela", "apagar", "apaga")

    def _lembrete(self, arg):
        """/lembrete — sem argumento lista; `rm <n>` remove; o resto cria (`em 30 min …`, `às 18h …`)."""
        from services import reminders
        word, _, rest = arg.strip().partition(" ")
        if not arg.strip() or word.lower() in ("lista", "list", "ls"):
            self.tool_reply("lembretes", reminders.list_text)
        elif word.lower() in self._LEMBRETE_RM:
            if not rest.strip().isdigit():
                self.notify("Uso: /lembrete rm <n> (número do /lembrete)", severity="warning")
            else:
                self.tool_reply("lembrete · remover", reminders.remove_text, int(rest))
        else:
            self.tool_reply("lembrete", reminders.create_from_text, arg.strip())

    # ---------------------------------------------------------------- fact-checking
    def _checar(self, arg):
        """/checar <afirmação> — veredito com fontes (core.factcheck) numa bolha de ferramenta."""
        from core import factcheck
        if not arg.strip():
            self.notify("Uso: /checar <afirmação>", severity="warning")
            return
        self.tool_reply(f"checagem · {arg.strip()[:30]}", factcheck.check, arg.strip())

    # ---------------------------------------------------------------- formulários
    def _formulario(self, arg):
        """/formulario [link] — preenche com o perfil numa janela do Edge e pergunta antes de enviar."""
        from services import form_fill
        self.tool_reply("formulário", form_fill.request, arg.strip())

    # ---------------------------------------------------------------- web watch
    def _poll_webwatch(self):
        """Tick do Web Watch (WEBWATCH_TICK): HTTP/GitHub em worker; cada item checa no seu intervalo."""
        if not self._shutting_down:
            self.run_worker(self._check_webwatch, thread=True, group="webwatch", exclusive=True)

    def _check_webwatch(self, now=None):
        from services import web_watch
        for item in web_watch.collect(now):
            self._deliver_reminder(item, meta="vigia")

    def _vigiar(self, arg):
        """/vigiar — sem argumento lista; `rm <n>` remove; link ou dono/repo começa a vigiar."""
        from services import web_watch
        word, _, rest = arg.strip().partition(" ")
        if not arg.strip() or word.lower() in ("lista", "list", "ls"):
            self.tool_reply("vigia", web_watch.list_text)
        elif word.lower() in self._LEMBRETE_RM:
            if not rest.strip().isdigit():
                self.notify("Uso: /vigiar rm <n> (número do /vigiar)", severity="warning")
            else:
                self.tool_reply("vigia · remover", web_watch.remove_text, int(rest))
        else:
            self.tool_reply("vigia", web_watch.create_from_text, arg.strip())

    def _maybe_daily_briefing(self):
        """1º boot do dia (pref `briefing_auto`): briefing sozinho, sempre falado (qualquer modo)."""
        from core import briefing
        from services import user_prefs
        if user_prefs.get("briefing_auto") and briefing.should_run_today():
            self._call_ui(lambda: self.tool_reply("briefing · automático", self._make_briefing, speak=True))

    # -------------------------------------------------------------- clipboard
    CLIP_SUGGEST_COOLDOWN = 30  # s entre avisos do monitor

    def _apply_a11y_prefs(self):
        """reduce_motion / high_contrast (WCAG 2.3.3 · 1.4.3). Valem na hora.
        Com NO_COLOR no ambiente o alto contraste liga sozinho: o Textual tira
        as cores e o tema -hc mantém tudo legível em branco no preto."""
        try:
            from services import user_prefs
            self.reduce_motion = bool(user_prefs.get("reduce_motion"))
            hc = bool(user_prefs.get("high_contrast"))
        except Exception as e:
            log.debug(f"Preferências de acessibilidade indisponíveis: {e}")
            hc = False
        self.high_contrast = hc or bool(os.environ.get("NO_COLOR"))
        self.set_class(self.high_contrast, "-hc")
        self.set_class(self.reduce_motion, "-reduce-motion")
        if self.reduce_motion:
            for orb_widget in self.query("JarvisOrb"):
                orb_widget.stop_animation()

    def on_pref_changed(self, key):
        """Chamado pelo /config ao mudar uma preferência."""
        if key in ("reduce_motion", "high_contrast"):
            self._apply_a11y_prefs()
        elif key == "clipboard_monitor":
            self._sync_clipboard_monitor()
        elif key == "net_monitor":
            self._sync_net_watch()
        elif key in ("remote_telegram", "remote_discord"):
            from core import messenger_ctl
            from services import user_prefs
            if user_prefs.get(key):
                messenger_ctl.start()   # desligar: a ponte percebe sozinha em até 30 s

    # ------------------------------------------------------------ vigia de rede
    def _sync_net_watch(self):
        """Liga/desliga o vigia (pref `net_monitor`): core.netwatch fotografa, services.net_guard decide."""
        from services import user_prefs
        if user_prefs.get("net_monitor"):
            if self._net_watch is None:
                from core.netwatch import NetworkWatch, identify_device
                from services import net_guard
                self._net_watch = NetworkWatch(net_guard.handle, net_guard.load_baseline, net_guard.save_baseline,
                                               on_snapshot=net_guard.remember_snapshot, identify=identify_device)
            self._net_watch.start()
        elif self._net_watch is not None:
            self._net_watch.stop()

    _REDE_TRUST = ("confiar", "confia", "trust", "ok")
    _REDE_BLOCK = ("bloquear", "bloqueia", "block")
    _REDE_KEPT = ("mantidos", "mantido", "kept")
    _REDE_FORGET = ("esquecer", "esquece", "forget")
    _REDE_BLOCKS = ("bloqueios", "bloqueados", "blocks")
    _REDE_UNBLOCK = ("desbloquear", "desbloqueia", "unblock")
    REDE_USAGE = ("Uso: /rede · /rede confiar <n> · /rede bloquear <ip> · /rede bloqueios · "
                  "/rede desbloquear <n|ip> · /rede mantidos · /rede esquecer <n> · /rede reset")

    def _rede(self, arg):
        """/rede — varredura agora; `confiar <n>` aceita um achado; `bloquear <ip>` e `reset` pedem confirmação."""
        from services import net_guard
        word, _, rest = arg.strip().partition(" ")
        word, rest = word.lower(), rest.strip()
        if not word:
            self.tool_reply("rede · varredura", net_guard.scan_text)
        elif word in self._REDE_TRUST and rest.isdigit():
            self.tool_reply("rede · confiar", net_guard.trust_text, int(rest))
        elif word in self._REDE_KEPT and not rest:
            from services import net_trust
            self.tool_reply("rede · mantidos", net_trust.list_text)
        elif word in self._REDE_FORGET and rest.isdigit():
            from services import net_trust

            def answer(confirmed, n=int(rest)):
                if confirmed:
                    self.tool_reply("rede · esquecer", net_trust.forget, n)
            self.push_screen(ConfirmScreen(f"Tirar o software {rest} da lista de mantidos? O próximo acesso dele "
                                           "volta a ser julgado.", title="VIGIA DE REDE", yes="Esquecer",
                                           no="Manter"), answer)
        elif word in self._REDE_BLOCK and rest:
            def answer(confirmed, ip=rest):
                if confirmed:
                    self.tool_reply(f"rede · bloquear {ip}", net_guard.block_ip, ip)
            self.push_screen(ConfirmScreen(f"Bloquear entrada e saída entre esta máquina e {rest} no Firewall "
                                           "do Windows?", title="FIREWALL", yes="Bloquear", no="Cancelar"), answer)
        elif word in self._REDE_BLOCKS and not rest:
            self.tool_reply("rede · bloqueios", net_guard.blocks_text)
        elif word in self._REDE_UNBLOCK and rest:
            def answer(confirmed, target=rest):
                if confirmed:
                    self.tool_reply(f"rede · desbloquear {target}", net_guard.unblock, target)
            self.push_screen(ConfirmScreen(f"Apagar o bloqueio {rest} do Firewall do Windows?",
                                           title="FIREWALL", yes="Desbloquear", no="Manter"), answer)
        elif word == "reset" and not rest:
            def answer(confirmed):
                if confirmed:
                    self.tool_reply("rede · reset", net_guard.reset_text)
            self.push_screen(ConfirmScreen("Apagar a linha de base da rede e reaprender do zero?",
                                           title="VIGIA DE REDE", yes="Reaprender", no="Manter"), answer)
        else:
            self.notify(self.REDE_USAGE, severity="warning")

    # ------------------------------------------------------------------ e-mail
    EMAIL_USAGE = ("Uso: /email · /email ler <n> · /email responder <n> <texto> · /email novo <para> <texto> · "
                   "/email apagar <n…|promoções> · /email organizar · /email vip <e-mail> · /email contato <apelido> <e-mail> · "
                   "/email assinatura <texto>")

    def _email(self, arg):
        """/email — Gmail por prioridade; ler/responder/novo/organizar; envio e organização pedem confirmação."""
        from services import email_compose, email_organize, mailbox
        word, _, rest = arg.strip().partition(" ")
        word, rest = word.lower(), rest.strip()
        n_text, _, tail = rest.partition(" ")
        if not word:
            self.tool_reply("email · prioridades", mailbox.priority_text)
        elif word in ("ler", "leia", "abrir") and rest.isdigit():
            self.tool_reply(f"email · ler {rest}", mailbox.read_text, int(rest))
        elif word in ("responder", "responde", "reply") and n_text.isdigit() and tail.strip():
            self.tool_reply(f"email · responder {n_text}", mailbox.reply_text, int(n_text), tail.strip())
        elif word in ("novo", "escrever", "new") and n_text and tail.strip():
            self.tool_reply(f"email · novo {n_text}", mailbox.new_text, n_text, tail.strip())
        elif word in ("apagar", "apaga", "excluir", "lixeira") and rest:
            from services import email_trash
            self.tool_reply("email · lixeira", email_trash.request, rest)
        elif word in ("organizar", "organiza", "organize") and not rest:
            self.tool_reply("email · organizar", email_organize.organize)
        elif word == "vip" and rest:
            self.tool_reply("email · vip", mailbox.add_vip, rest)
        elif word == "contato" and n_text and tail.strip():
            self.tool_reply("email · contato", mailbox.contact_text, n_text, tail.strip())
        elif word == "assinatura":
            self.tool_reply("email · assinatura", email_compose.set_signature, rest)
        else:
            self.notify(self.EMAIL_USAGE, severity="warning")

    def _sync_clipboard_monitor(self):
        from services import user_prefs
        if user_prefs.get("clipboard_monitor"):
            if self._clip_monitor is None:
                from core.clipboard import ClipboardMonitor
                from services import clip_history
                self._clip_monitor = ClipboardMonitor(self._on_clip_suggest, on_capture=clip_history.add)
            self._clip_monitor.start()
        elif self._clip_monitor is not None:
            self._clip_monitor.stop()

    def _on_clip_suggest(self, kind, _text):
        """Thread do monitor: aviso discreto, no máximo 1 a cada CLIP_SUGGEST_COOLDOWN."""
        from core.clipboard import SUGGESTION
        now = time.monotonic()
        if now - self._clip_last_suggest < self.CLIP_SUGGEST_COOLDOWN:
            return
        self._clip_last_suggest = now
        self._call_ui(self.add_system, SUGGESTION[kind])

    CLIP_USAGE = "Uso: /clip [explicar|traduzir|resumir|checar] [n] · hist · buscar <termo> · usar <n> · limpar"
    _CLIP_HIST = ("hist", "historico", "histórico")
    _CLIP_SEARCH = ("buscar", "busca", "search")
    _CLIP_USE = ("usar", "usa", "copiar", "use")
    _CLIP_CLEAR = ("limpar", "limpa", "clear")

    def _clip(self, arg):
        """/clip — age sobre o clipboard atual ou sobre um item do histórico (número do /clip hist)."""
        from core import clipboard
        word, _, rest = arg.strip().partition(" ")
        word, rest = word.lower(), rest.strip()
        if word in self._CLIP_HIST:
            self.tool_reply("clipboard · histórico", self._clip_history_markdown)
        elif word in self._CLIP_SEARCH:
            if not rest:
                self.notify("Uso: /clip buscar <termo>", severity="warning")
            else:
                self.tool_reply(f"clipboard · busca · {rest[:30]}", self._clip_search_markdown, rest)
        elif word in self._CLIP_USE:
            if not rest.isdigit():
                self.notify("Uso: /clip usar <n> (número do /clip hist)", severity="warning")
            else:
                self.tool_reply(f"clipboard · usar {rest}", self._clip_use, int(rest))
        elif word in self._CLIP_CLEAR:
            self.push_screen(ConfirmScreen("Apagar todo o histórico do clipboard?", title="HISTÓRICO",
                                           yes="Apagar", no="Manter"), self._clip_clear)
        elif word.isdigit() and not rest:
            self._clip_run("", int(word))
        elif (word and clipboard.resolve_action(None, word) is None) or (rest and not rest.isdigit()):
            self.notify(self.CLIP_USAGE, severity="warning")
        else:
            self._clip_run(word, int(rest) if rest else None)

    @work(thread=True, group="tools")
    def _clip_run(self, word, index):
        """Lê o alvo fora da thread da UI e decide: explicar vira turno do Chat
        (dá para continuar perguntando); traduzir/resumir enchem uma bolha de ferramenta."""
        from core import clipboard
        text = self._clip_text(index)
        action = clipboard.resolve_action(clipboard.classify(text), word)
        if action == "explain" and text.strip():
            source = f"clipboard · item {index}" if index else "clipboard"
            self.call_from_thread(self.explain_snippet, text, source)
            return
        meta = "clipboard" + (f" · {word}" if word else "") + (f" · item {index}" if index else "")
        self.call_from_thread(self.tool_reply, meta, self._clip_act, word, index)

    @staticmethod
    def _clip_text(index=None):
        """Texto alvo: o clipboard atual ou o item `index` do histórico ('' se não existe)."""
        from core import clipboard
        if index is None:
            return clipboard.read()
        from services import clip_history
        item = clip_history.get(index)
        return item["text"] if item else ""

    @classmethod
    def _clip_act(cls, arg, index=None):
        from core import clipboard
        text = cls._clip_text(index)
        if index is not None and not text:
            return f"Não há item {index} no histórico, Senhor. `/clip hist` lista os números."
        return clipboard.act(clipboard.resolve_action(clipboard.classify(text), arg), text)

    @staticmethod
    def _clip_history_markdown():
        from services import clip_history
        items = clip_history.recent()
        if not items:
            return "Nada no histórico. Ligue o **Monitor de clipboard** no `/config`."
        return clip_history.to_markdown(items, "Últimas cópias:")

    @staticmethod
    def _clip_search_markdown(term):
        from services import clip_history
        items = clip_history.search(term)
        if not items:
            return f"Nenhuma cópia com **{term}** no histórico, Senhor."
        lines = [f"**Cópias com “{term}”:**", ""]
        for item in items:
            preview = " ".join(item["text"].split())[:200].replace("`", "'")
            lines.append(f"- *{clip_history.KIND_LABELS.get(item['kind'], item['kind'])}* · `{preview}`")
        return "\n".join(lines)

    @staticmethod
    def _clip_use(index):
        from core import selection
        from services import clip_history
        item = clip_history.get(index)
        if not item:
            return f"Não há item {index} no histórico, Senhor. `/clip hist` lista os números."
        if not selection.write_clipboard(item["text"]):
            return "Não consegui escrever no clipboard agora, Senhor."
        return f"Item {index} de volta ao clipboard ({len(item['text'])} caracteres). É só colar."

    def _clip_clear(self, confirmed):
        if confirmed:
            from services import clip_history
            self.add_system(f"Histórico do clipboard apagado ({clip_history.clear()} cópias).")

    # ------------------------------------------------------------ attachments
    def _attach(self, path):
        from core.uploads import load_any
        if not path:
            self.notify("Uso: /attach <caminho do arquivo>", severity="warning")
            return
        try:
            upload = load_any(path)
        except ValueError as e:
            self.notify(str(e), severity="error")
            return
        if upload["kind"] == "document":
            self._add_pending_doc(upload)
        elif upload["kind"] == "image":
            self._set_pending_image(upload)
        else:
            self.notify(f"Transcrevendo {upload['name']}…")
            self._transcribe(upload)

    def on_prompt_input_files_dropped(self, event: PromptInput.FilesDropped):
        self._attach_dropped(event.paths)

    def _attach_dropped(self, paths):
        """Arquivos soltos no terminal = /attach. Uma imagem por mensagem
        (fica a primeira); documentos vão juntos (até MAX_DOCS); áudios são transcritos."""
        images = [p for p in paths if is_image_path(p)]
        others = [p for p in paths if not is_image_path(p)]
        if images:
            self._attach(images[0])
            if len(images) > 1:
                name = os.path.basename(images[0])
                self.notify(f"Só uma imagem por mensagem — anexei {name}.", severity="warning")
        for path in others:
            self._attach(path)
        self.main_screen.query_one("#prompt", PromptInput).focus()

    def _add_pending_doc(self, doc):
        if any(d["name"] == doc["name"] for d in self.pending_docs):
            self.notify(f"{doc['name']} já está anexado.")
            return
        if len(self.pending_docs) >= MAX_DOCS:
            self.notify(f"No máximo {MAX_DOCS} documentos por mensagem — {doc['name']} ficou de fora.",
                        severity="warning")
            return
        self.pending_docs.append(doc)
        if doc.get("truncated"):
            self.notify(f"{doc['name']} é grande: vão os primeiros {len(doc['content'])} caracteres.",
                        severity="warning")
        self._refresh_attachbar()

    def _set_pending_image(self, upload):
        self.pending_image = upload
        self._refresh_attachbar()

    def _use_note(self, note):
        """Callback do /vault: a nota escolhida vai junto da próxima mensagem."""
        if note:
            self.pending_note = note
            self._refresh_attachbar()
            self.main_screen.query_one("#prompt", PromptInput).focus()

    def _refresh_attachbar(self):
        parts = []
        if self.pending_image:
            parts.append(f"📎 {self.pending_image['name']}")
        parts += [f"📄 {doc['name']}" for doc in self.pending_docs]
        if self.pending_note:
            parts.append(f"▣ nota {self.pending_note['path'].rsplit('/', 1)[-1]}")
        bar = self.main_screen.query_one("#attachbar", Static)
        bar.display = bool(parts)
        if parts:
            bar.update(f" {' · '.join(parts)} — vai junto com a próxima mensagem   [dim]/detach remove[/]")

    def _with_docs(self, text, docs):
        """Documentos anexados viram contexto da mensagem (prompts/file_context.md). Tratados como
        dados: a mensagem vai direto ao modelo (force_chat), nunca vira skill nem confirmação."""
        if not docs:
            return text
        from core.prompts import load_prompt
        blocks = "\n\n".join(load_prompt("file_block.md", name=d["name"], content=d["content"],
                                           note=" (cortado: arquivo maior que o limite)" if d.get("truncated") else "")
                               for d in docs)
        return load_prompt("file_context.md", files=blocks, message=text)

    def _with_note(self, text, note):
        """Texto que vai ao modelo: a mensagem + a nota do vault como contexto
        (prompt em backend/prompts/vault_note_context.md). O histórico guarda só a mensagem."""
        if not note:
            return text
        from core.prompts import load_prompt
        return load_prompt("vault_note_context.md", note_path=note["path"],
                           note_content=note["content"][:NOTE_CONTEXT_MAX], message=text)

    @work(thread=True, group="transcribe")
    def _transcribe(self, upload):
        from core.transcription import transcribe_audio_file
        from core.uploads import save_base64_upload
        saved = save_base64_upload(upload["data"], upload["mime"], upload["name"], kind="audio")
        text = transcribe_audio_file(str(saved)) if saved else None
        self.call_from_thread(self._fill_prompt_from_transcription, text)

    def _fill_prompt_from_transcription(self, text):
        if not text:
            self.notify("Falha na transcrição do áudio.", severity="error")
            return
        prompt = self.main_screen.query_one("#prompt", PromptInput)
        prompt.value = (prompt.value + " " + text).strip()
        prompt.cursor_position = len(prompt.value)
        prompt.focus()

    # ----------------------------------------------------------------- skills
    def _skills(self, arg):
        from services.skill_settings import set_enabled
        action, _, target = arg.partition(" ")
        if action in ("on", "off") and target:
            kind = set_enabled(target.strip(), action == "on")
            if kind:
                self.notify(f"{kind} '{target}' {'ativada' if action == 'on' else 'desativada'}.")
                self._refresh_counts()
                self._refresh_topbar()
            else:
                self.notify(f"Skill/categoria não encontrada: {target}", severity="error")
            return
        self.push_screen(SkillsScreen(), self._skills_closed)

    def _skills_closed(self, _result=None):
        self._refresh_counts()
        self._refresh_topbar()

    # ------------------------------------------------------------------- chat
    def send(self, text):
        image, note, docs = self.pending_image, self.pending_note, self.pending_docs
        self.pending_image = self.pending_note = None
        self.pending_docs = []
        self._refresh_attachbar()
        now = _now_hhmm()
        names = ([image["name"]] if image else []) + [d["name"] for d in docs]
        meta = now + (f" · anexo: {', '.join(names)}" if names else "")
        meta += f" · nota: {note['path'].rsplit('/', 1)[-1]}" if note else ""
        reply = self._begin_turn(text, user_meta=meta)
        model_text = self._with_docs(self._with_note(text, note), docs)
        self._stream(text, image, self.mode, self.session_id, reply, model_text, bool(docs))

    def _begin_turn(self, text, user_meta):
        """Bolha do usuário + bolha vazia da resposta; marca a TUI como ocupada."""
        now = _now_hhmm()
        self.add_message("user", text, meta=user_meta)
        reply = self.add_message("assistant", "", meta=f"copilot · {now}" if self.mode == "copilot" else now)
        self.busy = True
        return reply

    @work(thread=True, exclusive=True, group="chat")
    def _stream(self, text, image, mode, session_id, reply, model_text=None, force_chat=False):
        full = self._run_turn(text, image, mode, session_id, reply, worker=get_current_worker(),
                              model_text=model_text, force_chat=force_chat)
        if full == "PROTOCOL_SHUTDOWN":
            self.call_from_thread(self.shutdown_jarvis)
        elif full and self._turn_was_briefing(text):
            self._speak_always(full)  # skill DAILY_BRIEFING no Chat: briefing é sempre falado

    def _run_turn(self, text, image, mode, session_id, reply, worker=None, on_output=None, model_text=None,
                  force_chat=False):
        """Roda UMA mensagem pelo brain numa thread de fundo e pinta a resposta.
        Usado pelo Chat (worker) e pelo Copilot por voz. on_output() avisa o
        1º sinal de resposta (skill roteada ou 1º trecho) — a orb passa a 'respondendo'.
        Retorna o texto final ('PROTOCOL_SHUTDOWN' se o brain pediu desligamento)."""
        full = ""
        base_meta = reply.meta
        skill = []  # intent da skill acionada (Copilot), p/ o badge no cabeçalho
        started = []

        def output_started():
            if on_output and not started:
                started.append(True)
                on_output()

        def on_route(intent):
            skill.append(intent)
            self.last_skill_turn = {"command": text, "intent": intent, "status": "run",
                                    "voice": on_output is not None, "time": _now_hhmm()}
            output_started()
            self.call_from_thread(reply.set_meta, f"{base_meta} · ▚ [{intent}] executando…")

        try:
            images, att_type, att_path = None, None, None
            if image:
                from core.uploads import save_base64_upload
                saved = save_base64_upload(image["data"], image["mime"], image["name"], kind="image")
                if saved:
                    images = [image["data"]]
                    att_type, att_path = "image", str(saved.relative_to(settings.DIR_UPLOADS))
            db.log_interaction("user", text, session_id, att_type, att_path, mode=mode)

            last_flush = 0.0
            extra = {"force_chat": True} if force_chat and _accepts(self._stream_fn, "force_chat") else {}
            for chunk in self._stream_fn(model_text or text, session_id, images, mode, on_route=on_route, **extra):
                if worker is not None and worker.is_cancelled:
                    full += "\n\n_(interrompido)_"
                    break
                if chunk:
                    output_started()
                full += chunk or ""
                now = time.monotonic()
                if now - last_flush >= STREAM_FLUSH_S:
                    self.call_from_thread(reply.set_text, full)
                    last_flush = now

            if full.strip() == "PROTOCOL_SHUTDOWN":
                return "PROTOCOL_SHUTDOWN"
            empty = not full.strip()
            # Placeholder só na bolha: não é resposta e não vai para o histórico
            self.call_from_thread(reply.set_text, NO_REPLY_TEXT if empty else full)
            if skill:
                self.call_from_thread(reply.set_meta, f"{base_meta} · ■ [{skill[0]}] ✓")
                self._finish_skill_turn("ok", full)
            if empty:
                return ""
            db.log_interaction("assistant", full, session_id, mode=mode)
            if not skill and not force_chat and not image:
                self._maybe_capture_insight(text, full)
        except LLMError as e:
            # Falha do modelo (#54): mostra o parcial + o erro, mas não grava no
            # histórico nem vira insight — senão volta ao modelo como resposta.
            shown = (full.rstrip() + "\n\n") if full.strip() else ""
            self.call_from_thread(reply.set_text, f"{shown}**Erro:** o modelo não respondeu (`{e}`).")
            full = LLM_FAILED_SPEECH if on_output is not None else ""
        except Exception as e:
            log.error(f"Erro no stream do chat: {e}")
            self.call_from_thread(reply.set_text, f"**Erro:** `{e}`")
            if skill:
                self.call_from_thread(reply.set_meta, f"{base_meta} · ■ [{skill[0]}] ✗")
                self._finish_skill_turn("fail", str(e))
            full = ""
        finally:
            self.call_from_thread(self._stream_done, session_id)
        return full

    # ------------------------------------------------------ registro de insights
    @staticmethod
    def _default_insight(user_text, reply, origin):
        from services import insights, user_prefs
        if not user_prefs.get("auto_insights"):
            return None
        return insights.capture(user_text, reply, origin)

    def _maybe_capture_insight(self, user_text, reply):
        """Fim de um turno de conversa (sem skill): numa thread própria, o modelo diz
        se o usuário trouxe uma ideia; se sim, ela vai para 🧠 Brainstorms no vault."""
        if self._insight_fn is None or self._shutting_down:
            return
        self._call_ui(self._insight_worker, user_text, reply, self.session_title)

    @work(thread=True, exclusive=True, group="insights")
    def _insight_worker(self, user_text, reply, origin):
        try:
            title = self._insight_fn(user_text, reply, origin)
        except Exception as e:
            log.debug(f"Registro de insight falhou: {e}")
            return
        if title and not self._shutting_down:
            self.call_from_thread(self.notify, title, title="Insight registrado em 🧠 Brainstorms")

    def _idea(self, text):
        """/ideia <texto> — anota na hora, sem passar pelo detector."""
        if not text:
            self.notify("Uso: /ideia <texto>", severity="warning")
            return
        from services import insights
        self.tool_reply("ideia", insights.save_text, text, self.session_title)

    def _finish_skill_turn(self, status, result):
        turn = self.last_skill_turn
        if turn:
            self.last_skill_turn = {**turn, "status": status,
                                    "result": " ".join(str(result or "").split())[:60]}

    def _stream_done(self, session_id):
        self.busy = False
        pending = state.pending_critical_action
        if pending and pending.get("on_confirm"):
            # Skill do Copilot pediu confirmação (ex.: criar issue no GitHub)
            self._ask_pending_confirmation(pending.get("question", "Confirma a ação?"))
        try:
            if session_id == self.session_id:
                if self.session_title == sessions.DEFAULT_TITLE:
                    self.session_title = sessions.get_session_title(session_id)
                self._refresh_counts()
                self._refresh_topbar()
            self.log_view.scroll_end(animate=False)
        except NoMatches:
            return  # app fechando: o stream terminou depois da tela da conversa ser desmontada

    # ------------------------------------------------------- alerts / announce
    def _announce_from_any_thread(self, text):
        self._call_ui(self._show_announcement, text)

    def _show_announcement(self, text):
        self.add_system(text)
        self._ask_pending_confirmation(text)

    def _ask_pending_confirmation(self, text):
        """Abre o ConfirmScreen (30 s) se há ação crítica pendente e nenhum aberto."""
        pending = state.pending_critical_action
        if pending and not isinstance(self.screen, ConfirmScreen):
            self.main_screen.query_one("#voice-stage", VoiceStage).set_awaiting(True)
            # O id vai junto: se a pendência for trocada enquanto a pergunta está na
            # tela, o "s" não executa a ação nova (core/pending.py).
            pending_id = pending.get("id")
            yes, no = confirm_labels(pending.get("type"))
            from core import pending as pending_mod
            self.push_screen(ConfirmScreen(plain_confirm_text(text), deadline=pending.get("timeout"),
                                           yes=yes, no=no,
                                           # "+" no modal estende a própria pendência (WCAG 2.2.1)
                                           on_extend=lambda s, pid=pending_id: pending_mod.extend(pid, s)),
                             lambda approved, pid=pending_id: self._resolve_critical(approved, pid))

    def _resolve_critical(self, approved, pending_id=None):
        self.main_screen.query_one("#voice-stage", VoiceStage).set_awaiting(False)
        self._confirm_worker(bool(approved), pending_id)

    @work(thread=True, group="confirm")
    def _confirm_worker(self, approved, pending_id=None):
        from services.brain import confirm_pending_action
        result = confirm_pending_action(approved, pending_id=pending_id)
        self.call_from_thread(self.add_system, result or ("Ação cancelada." if not approved else "Nada a fazer."))

    def _on_system_alert(self, message, is_proactive=False, is_status_signal=False):
        """brain_callback do SystemInfo (roda na thread do monitor)."""
        if is_status_signal:
            if message in ("CRITICAL_START", "CRITICAL_END"):
                self._call_ui(setattr, self, "critical", message == "CRITICAL_START")
            return
        from core.alerts import process_system_alert
        process_system_alert(message, is_proactive)  # anuncia via state.announce

    # -------------------------------------------------------------- telemetry
    def _poll_telemetry(self):
        self.run_worker(self._read_telemetry, thread=True, group="telemetry", exclusive=True)

    def _read_telemetry(self):
        mon = state.sys_monitor
        values, net_split = {}, None
        try:
            cpu = (mon.get_cpu_detailed() or {}).get("usage", 0) or 0
            ram = (mon.get_ram_usage() or {}).get("percent", 0) or 0
            gpu = (mon.get_gpu_info() or {}).get("load", 0) or 0
            values = {"CPU": cpu, "RAM": ram, "GPU": gpu}
            net_fn = getattr(mon, "get_network_speed", None)
            if callable(net_fn):
                net = net_fn() or {}
                net_split = (net.get("download_bps", 0) or 0, net.get("upload_bps", 0) or 0)
                values["REDE"] = sum(net_split)
            text = "   ".join(f"{name} {block_bar(value)} {value:.0f}%"
                              for name, value in (("CPU", cpu), ("RAM", ram), ("GPU", gpu)))
            watts = self._power_fn(cpu) if self._power_fn else None
            if watts is not None:
                values["ENERGIA"] = watts
                text += f"   ⚡ {watts:.0f}W"
        except Exception as e:
            log.debug(f"Telemetria indisponível: {e}")
            text = "telemetria indisponível"
        self.call_from_thread(self._set_telemetry, text, values, net_split)

    def _read_power(self, cpu):
        """Watts estimados (core/power.py) + kWh do dia. Roda no worker da telemetria."""
        from core import power
        try:
            reading = power.estimate(cpu, power.gpu_watts())
            power.meter.add(reading)
            return reading["total"]
        except Exception as e:
            log.debug(f"Energia indisponível: {e}")
            return None

    def _set_telemetry(self, text, values=None, net_split=None):
        self._telemetry = text
        if net_split is not None:
            self.last_net = net_split  # (↓ B/s, ↑ B/s) p/ o /status
        for name, value in (values or {}).items():
            self.telemetry_history.setdefault(name, deque(maxlen=TELEMETRY_HISTORY)).append(value)
        self._refresh_status()
        self._check_commute_alert()
        if self._start_services:
            self.run_worker(self._poll_auto_quiet, thread=True, group="auto-quiet", exclusive=True)

    def _poll_auto_quiet(self):
        """Silêncio automático (reunião/tela cheia) — fora da thread da UI: a agenda faz HTTP."""
        from services import notify_filter
        before = state.auto_quiet
        summary = notify_filter.poll_auto_quiet()
        if state.auto_quiet != before:
            self.call_from_thread(self._refresh_status)
        if summary:
            from core.alerts import _announce  # mostra na TUI e fala se a voz estiver ligada
            _announce(summary)

    # ----------------------------------------------------------------- health
    def _poll_health(self):
        self.run_worker(self._read_health, thread=True, group="health", exclusive=True)

    def _read_health(self):
        from core import health
        result = health.run_all()
        self.call_from_thread(self._set_health, result)

    def _set_health(self, result):
        from core.health import CHECKS, newly_failed
        for key in newly_failed(self.health, result):
            name = CHECKS.get(key, (key,))[0]
            self.notify(f"{name}: {result[key][1]}", severity="warning")
        self.health = dict(result)
        self._refresh_status()

    # ------------------------------------------------------------------ voice
    def _ensure_voice_thread(self):
        if self._voice_thread and self._voice_thread.is_alive():
            try:
                self.voice.resume()
            except Exception as e:
                log.debug(f"Falha ao retomar o microfone: {e}")
            return
        self._voice_thread = threading.Thread(target=self._voice_loop, daemon=True)
        self._voice_thread.start()

    def _listen_with_level(self):
        """voice.listen com o nível do mic indo p/ a barra de voz (se a voz
        injetada aceitar `on_level`; os fakes antigos dos testes não aceitam)."""
        try:
            accepts = "on_level" in inspect.signature(self.voice.listen).parameters
        except (TypeError, ValueError):
            accepts = False
        if not accepts:
            return self.voice.listen()
        return self.voice.listen(on_level=lambda lvl: self._call_ui(self._set_voice_level, lvl))

    def _set_voice_level(self, level):
        if not self.is_running:
            return
        self.main_screen.query_one("#voice-stage", VoiceStage).set_level(level)

    def _set_orb(self, orb_state):
        self.main_screen.query_one("#voice-stage", VoiceStage).set_state(orb_state)

    def _set_transcript(self, text):
        self.main_screen.query_one("#voice-stage", VoiceStage).set_transcript(text)

    def _voice_loop(self):
        """Copilot por voz: ouve → mesmo pipeline de stream do Copilot → fala.
        Grava na sessão atual (aparece no Ctrl+O). Estados da orb:
        ouvindo (mic aberto) → pensando (comando recebido) → respondendo
        (1º trecho ou skill roteada, até o fim da fala) → ouvindo."""
        while not self._voice_stop.is_set():
            try:
                if not state.voice_enabled or _presentation_silent():
                    time.sleep(0.3)  # voz desligada ou Modo Apresentação: mic fica fechado
                    continue
                self._call_ui(self._set_orb, "ouvindo")
                command = self._listen_with_level()
                if not command or not state.voice_enabled:
                    time.sleep(0.05)
                    continue
                self._call_ui(self._set_voice_level, None)  # saiu de "ouvindo": barras zeram
                self._call_ui(self._set_orb, "pensando")
                self._call_ui(self._set_transcript, command)  # a fala vai para o centro da tela de voz
                session_id = self.session_id
                reply = self._call_ui(self._begin_turn, command, f"voz · {_now_hhmm()}")
                full = self._run_turn(command, None, "copilot", session_id, reply,
                                      on_output=lambda: self._call_ui(self._set_orb, "respondendo"))
                self._call_ui(self._set_orb, "respondendo")
                self.voice.pause()
                try:
                    if full == "PROTOCOL_SHUTDOWN":
                        self.voice.speak("Desativando núcleo de força. Até logo, Senhor.")
                        self._call_ui(self.shutdown_jarvis)
                        return
                    if full:
                        # Briefing (skill DAILY_BRIEFING) fala até se o modo mudou no meio do turno
                        self.voice.speak(full, force=self._turn_was_briefing(command))
                finally:
                    self.voice.resume()
            except Exception as e:
                if self._voice_stop.is_set() or not self.is_running:
                    return  # app encerrado no meio do turno
                log.error(f"Erro no loop de voz: {e}")
                time.sleep(1)

    def on_unmount(self):
        self._voice_stop.set()
        if self._clip_monitor is not None:
            self._clip_monitor.stop()
        if self._net_watch is not None:
            self._net_watch.stop()
        if self._power_fn is not None:
            from core import power
            power.meter.flush()  # kWh do dia até agora
        self._stop_focus()  # X do terminal/erro: notificações do Windows voltam
        self._unregister_presence()

    # ------------------------------------------------------------------- boot
    @work(thread=True, group="boot")
    def _boot_greeting(self):
        try:
            from services.focus import focus
            focus.restore_after_crash()  # caiu com o Não Perturbe ligado na última vez?
        except Exception as e:
            log.debug(f"Restauração do Não Perturbe falhou: {e}")
        try:
            from core import obsidian
            name = obsidian.get_memory("nome") or "Senhor"
        except Exception:
            name = "Senhor"
        self.call_from_thread(self.add_system, f"`[ OK ]` Sistemas online. Bem-vindo de volta, {name}.")
        try:
            self._maybe_daily_briefing()
        except Exception as e:
            log.warning(f"Briefing automático falhou: {e}")

    def shutdown_jarvis(self):
        """Encerra com o desligamento CRT; chamado de novo (Esc duas vezes) sai na hora."""
        if self._shutting_down:
            self._exit_now()
            return
        self._shutting_down = True
        log.info("Aplicação encerrada pela TUI.")
        self._stop_focus()
        self._unregister_presence()
        self._voice_stop.set()
        state.announce = None
        self.push_screen(ShutdownScreen(self._exit_now))

    def _stop_focus(self):
        """Fecha o Pomodoro e devolve as notificações do Windows ao sair."""
        if not self._start_services:
            return
        try:
            from services.focus import focus
            focus.stop()
        except Exception as e:
            log.debug(f"Falha ao encerrar o foco: {e}")

    def _exit_now(self):
        self._shutting_down = True
        self._voice_stop.set()
        state.announce = None
        self.exit()


_ANSI = re.compile(r"\x1b\[[0-9;]*m")


class _TuiLogHandler(logging.Handler):
    """Leva WARNING+ do JarvisLogger para as notificações da TUI."""

    def __init__(self, app):
        super().__init__(level=logging.WARNING)
        self._app = app

    def emit(self, record):
        try:
            if getattr(record, "tui_shown", False):
                return  # o toast já saiu pelo JarvisApp.notify
            msg = _ANSI.sub("", record.getMessage())[:300]
            severity = "error" if record.levelno >= logging.ERROR else "warning"
            self._app._call_ui(lambda: self._app.notify(msg, severity=severity, log_it=False))
        except Exception:
            pass  # handler de log: logar aqui entraria em recursão
