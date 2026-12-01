"""Ctrl+K — paleta de comandos estilo seletor de cartucho ("▶ SELECT").

Moldura centralizada sobre a conversa: filtro no topo, lista agrupada
(COMANDOS, MODO, FOCO, SKILLS) com busca fuzzy (frontend.commands) e cursor ▶.
Enter executa, ↑↓ navegam, Esc fecha. O dismiss devolve a PaletteEntry
escolhida (ou None) e o JarvisApp despacha.
"""
from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Input, Label, OptionList
from textual.widgets.option_list import Option

from frontend.commands import filter_entries
from frontend.screens.skills import glyph_for

_GROUP_GLYPH = {"COMANDOS": "›", "MODO": "⇄", "FOCO": "◷"}
_GROUP_TITLE = {"COMANDOS": "comandos", "MODO": "modo", "FOCO": "foco", "SKILLS": "skills"}
LABEL_WIDTH = 26


def entry_glyph(entry):
    return glyph_for(entry.label) if entry.group == "SKILLS" else _GROUP_GLYPH.get(entry.group, "◆")


def entry_prompt(entry):
    """Uma linha por item: ícone · nome (coluna fixa, "…" se passar) · descrição.
    A categoria vai no cabeçalho do grupo, não em cada linha; a descrição
    longa é cortada com "…" pelo CSS (text-wrap: nowrap) — nunca quebra para
    a coluna 0, que embaralhava a leitura."""
    label = entry.label if len(entry.label) <= LABEL_WIDTH else entry.label[:LABEL_WIDTH - 1] + "…"
    text = Text(no_wrap=True, overflow="ellipsis", end="")
    text.append(f"{entry_glyph(entry)} ", style="bold")
    text.append(label.ljust(LABEL_WIDTH), style="bold")
    text.append(f" {entry.desc}", style="dim")
    return text


def group_header(group):
    """Cabeçalho (desabilitado: o cursor pula) — "── COMANDOS ──"."""
    return Text(f"── {_GROUP_TITLE.get(group, group.lower()).upper()} ──", style="bold", end="")


def palette_options(matches, grouped=True):
    """Options da lista: cabeçalho a cada troca de grupo (sem busca) + itens.
    O id do item é o índice em `matches`; cabeçalho não tem id."""
    options, last = [], None
    for i, entry in enumerate(matches):
        if grouped and entry.group != last:
            options.append(Option(group_header(entry.group), disabled=True))
            last = entry.group
        options.append(Option(entry_prompt(entry), id=str(i)))
    return options


class CommandPalette(ModalScreen):
    BINDINGS = [
        Binding("escape", "dismiss(None)", "Fechar"),
        Binding("down", "cursor(1)", show=False, priority=True),
        Binding("up", "cursor(-1)", show=False, priority=True),
    ]

    def __init__(self, entries):
        super().__init__()
        self.entries = list(entries)
        self.matches = list(self.entries)

    def compose(self) -> ComposeResult:
        with Vertical(id="palette"):
            yield Label("▶ SELECT", id="palette-title")
            search = Input(placeholder="buscar comando, skill ou ação…", id="palette-filter")
            search.border_title = "busca ›"  # rótulo visível (WCAG 3.3.2)
            yield search
            yield OptionList(id="palette-list")
            yield Label("↑↓ navega · Enter executa · Esc fecha", id="palette-hint", classes="hint")

    def on_mount(self):
        self._fill()
        self.query_one("#palette-filter", Input).focus()

    def _fill(self, query=""):
        options = self.query_one("#palette-list", OptionList)
        options.clear_options()
        # Com busca a lista vem por relevância: cabeçalhos repetidos só atrapalhariam
        options.add_options(palette_options(self.matches, grouped=not query.strip()))
        self._move_to(0, 1)

    def on_input_changed(self, event: Input.Changed):
        self.matches = filter_entries(self.entries, event.value)
        self._fill(event.value)

    def _move_to(self, start, step):
        """Destaca o 1º item habilitado a partir de `start` (dá a volta, pula cabeçalhos)."""
        options = self.query_one("#palette-list", OptionList)
        count = options.option_count
        for k in range(count):
            index = (start + k * step) % count
            if not options.get_option_at_index(index).disabled:
                options.highlighted = index
                return

    def action_cursor(self, step):
        options = self.query_one("#palette-list", OptionList)
        if not self.matches or not options.option_count:
            return
        self._move_to((options.highlighted or 0) + step, step)

    def _choose(self, index):
        options = self.query_one("#palette-list", OptionList)
        if index is None or not 0 <= index < options.option_count:
            return
        option_id = options.get_option_at_index(index).id
        if option_id is not None:
            self.dismiss(self.matches[int(option_id)])

    def on_input_submitted(self, event: Input.Submitted):
        event.stop()
        self._choose(self.query_one("#palette-list", OptionList).highlighted)

    def on_option_list_option_selected(self, event: OptionList.OptionSelected):
        event.stop()
        self._choose(event.option_index)
