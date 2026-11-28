"""Vizual'nyy test: risuyem golovu robota i sokhranyaem kak PNG."""

import pygame
import sys
import os

# Dobavlyaem koren' proekta v sys.path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

pygame.init()

from app.fonts import FontManager
from app.robot_head import CozmoHead
from app.tty_grid import TTYTextGrid
from app.theme import Theme

try:
    # Sozdayom shrift
    fonts = FontManager()
    base_font = fonts.get_default_font()
    
    # Sozdayom golovu robota
    head = CozmoHead()
    
    # Poluchaem styled-linii golovy
    head_styled = head.compose_styled()
    
    # Sozdayom TTY-setku
    cols = 40
    rows = 15
    grid = TTYTextGrid(cols, rows)
    
    # Zapisyvaem golovu v setku (nachinaya so stroki 2, kolonki 2)
    start_row = 2
    start_col = 2
    for i, segments in enumerate(head_styled):
        if start_row + i < rows:
            grid.put_styled(start_row + i, start_col, segments)
    
    # Sozdayom poverkhnost' dlya renderinga
    cell_w = fonts.cell_width
    cell_h = fonts.cell_height
    surface_w = cols * cell_w + 2 * Theme.MARGIN_X
    surface_h = rows * cell_h + 2 * Theme.MARGIN_Y
    surface = pygame.Surface((surface_w, surface_h))
    surface.fill(Theme.BG)
    
    # Renderim setku
    glyph_cache = {}
    grid.render(
        surface,
        base_font,
        Theme.MARGIN_X,
        Theme.MARGIN_Y,
        glyph_cache,
    )
    
    # Sokhranyaem kak PNG
    output_path = "logs/robot_head_test.png"
    pygame.image.save(surface, output_path)
    print(f"OK: Izobrazhenie sokhraneno v {output_path}")
    print(f"Razmer: {surface_w}x{surface_h} px")
    print(f"Razmer kletki: {cell_w}x{cell_h} px")
    
    # Takzhe proveryaem put' k shriftu
    print(f"\nPut' k shriftu: {fonts._base_path}")
    
except Exception as e:
    print(f"ERROR: {e}")
    import traceback
    traceback.print_exc()

pygame.quit()
