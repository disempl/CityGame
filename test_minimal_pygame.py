#!/usr/bin/env python
"""Минимальный тест pygame окна."""
import sys
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')

import pygame
print("[1] Pre-init mixer...", flush=True)
pygame.mixer.pre_init(44100, -16, 2, 512)

print("[2] Init pygame...", flush=True)
pygame.init()

print("[3] Set display...", flush=True)
screen = pygame.display.set_mode((1280, 720))
pygame.display.set_caption("TEST CRT")
pygame.mouse.set_visible(False)

print("[4] Main loop...", flush=True)
clock = pygame.time.Clock()
running = True
frames = 0

while running and frames < 60:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
    
    screen.fill((5, 5, 5))
    font = pygame.font.Font(None, 48)
    text = font.render("CRT TERMINAL OK", True, (70, 255, 120))
    screen.blit(text, (100, 300))
    
    pygame.display.flip()
    clock.tick(60)
    frames += 1

print(f"[5] Exited loop after {frames} frames", flush=True)
pygame.quit()
print("[6] Done", flush=True)
