"""Breakpoints da TUI (lógica pura): o layout reflui com o tamanho do terminal.

WCAG 1.4.10 (refluxo): no terminal, "zoom de 200 %" = fonte maior = menos
colunas e linhas. Um 120×36 vira ~60×18. Em vez de cortar texto ou esconder
painéis sem aviso, cada tela recebe classes CSS e o `jarvis.tcss` reorganiza:

- `-narrow`: menos de NARROW_COLS colunas (80×24 cai aqui)
- `-tiny`:   menos de TINY_COLS colunas (zoom 200 %); sempre junto de `-narrow`
- `-short`:  menos de SHORT_ROWS linhas (sprites grandes saem)
"""
NARROW_COLS = 100
TINY_COLS = 70
SHORT_ROWS = 24

BREAKPOINT_CLASSES = ("-narrow", "-tiny", "-short")


def breakpoints(width, height):
    """Classes que valem para um terminal width×height."""
    classes = set()
    if width < NARROW_COLS:
        classes.add("-narrow")
    if width < TINY_COLS:
        classes.add("-tiny")
    if height < SHORT_ROWS:
        classes.add("-short")
    return classes


def apply_breakpoints(node, width, height):
    """Põe/tira as classes de breakpoint em `node` (uma Screen). Devolve as ativas."""
    active = breakpoints(width, height)
    for cls in BREAKPOINT_CLASSES:
        node.set_class(cls in active, cls)
    return active


def grid_columns(width, wide=4):
    """Colunas de uma grade de cartões: `wide` no largo, 2 no estreito, 1 no mínimo."""
    if width < TINY_COLS:
        return 1
    if width < NARROW_COLS:
        return min(2, wide)
    return wide
