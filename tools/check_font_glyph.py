"""Proverka nalichiya glifa ◉ (U+25C9) v ispol'zuemom shrifte."""

import pygame
import sys
import os

# Dobavlyaem koren' proekta v sys.path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

pygame.init()

# Sozdayom FontManager kak v prilozhenii
from app.fonts import FontManager

try:
    fonts = FontManager()
    print("OK: FontManager uspeshno sozdan")
    
    # Poluchaem bazovyy shrift
    base_font = fonts.get_default_font()
    print(f"Shrift: {base_font}")
    
    # Proveryaem simvol ◉ (U+25C9)
    test_char = chr(0x25C9)  # ◉
    surf = base_font.render(test_char, True, (255, 255, 255))
    
    print(f"\nProverka simvola '{test_char}' (U+{0x25C9:04X}):")
    print(f"  Shirina rendera: {surf.get_width()} px")
    print(f"  Vysota rendera: {surf.get_height()} px")
    
    # Sravnivaem s zavedomo podderzhivaemym simvolom ● (U+25CF)
    test_char2 = chr(0x25CF)  # ●
    surf2 = base_font.render(test_char2, True, (255, 255, 255))
    print(f"\nSravnenie s '{test_char2}' (U+{0x25CF:04X}):")
    print(f"  Shirina rendera: {surf2.get_width()} px")
    print(f"  Vysota rendera: {surf2.get_height()} px")
    
    # Sravnivaem s ? (placeholder)
    test_char3 = "?"
    surf3 = base_font.render(test_char3, True, (255, 255, 255))
    print(f"\nSravnenie s '{test_char3}':")
    print(f"  Shirina rendera: {surf3.get_width()} px")
    print(f"  Vysota rendera: {surf3.get_height()} px")
    
    if surf.get_width() == surf3.get_width() and surf.get_width() < surf2.get_width():
        print("\nVNIMANIE: ◉ renderitsya kak placeholder (? v kruzhke)")
    else:
        print("\nOK: Glif ◉ prisutstvuet v shrifte")
    
    # Proveryaem al'ternativnye simvoly
    alternatives = [
        ('●', 0x25CF, 'BLACK CIRCLE'),
        ('○', 0x25CB, 'WHITE CIRCLE'),
        ('◉', 0x25C9, 'FISHEYE'),
        ('◘', 0x25D8, 'INVERSE BULLET'),
    ]
    
    print("\nAl'ternativnye simvoly:")
    for char, code, name in alternatives:
        surf_alt = base_font.render(char, True, (255, 255, 255))
        print(f"  {char} (U+{code:04X}, {name}): {surf_alt.get_width()}x{surf_alt.get_height()} px")
    
except Exception as e:
    print(f"ERROR: {e}")
    import traceback
    traceback.print_exc()

pygame.quit()
