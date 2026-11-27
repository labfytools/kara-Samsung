"""Create new parser fixtures with authored text and explicitly synthetic times."""
from pathlib import Path
from lrc import export
if __name__=='__main__':
    export(Path('examples/format'),['Une note claire','Une syllabe incertaine','La voix revient'],
           [dict(start=s,end=e) if s is not None else None for s,e in [(1.02,1.30),(1.36,1.60),(1.71,2.02),(2.11,2.28),(None,None),(2.65,3.02),(4.04,4.23),(4.28,4.59),(4.71,5.06)]],
           {'type':'Fixture de format','clock':'Synthétique, choisi pour tester les arrondis et abstentions','text':'Création originale CHRONOS'})
