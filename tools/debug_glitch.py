import sys
sys.stdout.reconfigure(encoding='utf-8')
T='\u2554'; B='\u255a'; H='\u2550'; V='\u2551'; X='\u2557'; D='\u255d'
RIGHT='\u2512'; BACK='\u250c'; BLOCK='\u2588'; LIGHT='\u2591'
ef=T+H*5+X; bf=B+H*5+D; s7='       '
lines=[
    ef+s7+ef,
    V+'     '+V+s7+V+'   '+RIGHT+' '+V,
    V+BACK+BLOCK+'   '+V+s7+V+' '+BLOCK+BLOCK+'  '+V,
    V+'  '+RIGHT+'  '+V+s7+V+'     '+V,
    bf+s7+bf,
]
with open('logs\\glitch_debug2.txt','w',encoding='utf-8') as f:
    for i,l in enumerate(lines):
        f.write(f'glitch[{i}]: len={len(l)}\n')
