"""Project generalized cartographic data into an editable, vector TikZ location map.
Run after trace.py and locator.py. Python 3.9+, standard library only.
See fontes.md for bibliographic records and spatial limits.
"""
from pathlib import Path
from math import pi, cos, radians, sin, asin, hypot
import csv
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from figure_style import tex_colors

root=Path(__file__).resolve().parent
def load(name):
    with (root/(name+'.csv')).open() as fh:
        return [(float(row['longitude']),float(row['latitude'])) for row in csv.DictReader(fh)]
R=6371.0088
# Coordinates of the intake (SEMAD, 2023), municipal seats (IBGE)
# and GV gauge (Freire and Pinto, 2022). The private gauge is not geolocated.
intake=(-42-23/60-46/3600,-19-19/60-37/3600)
gv=(-41-57/60-3.2/3600,-18-52/60-59.8/3600)
bo=(-42.49,-19.22)
seat=(-41.95,-18.86)
def dist(a,b):
    (x,y),(u,v)=[tuple(map(radians,p)) for p in (a,b)]
    return 2*R*asin(hypot(sin((v-y)/2), (cos(y)*cos(v))**.5*sin((x-u)/2)))
print('Great circle km, intake to city gauge',dist(intake,gv),'Belo Oriente seat to intake',dist(bo,intake))
assert round(dist(intake,gv))==68
# Approximate tributaries digitized from Fig. 1 of the same source as trace.py.
tributaries=[
[(503,373),(513,379),(518,382),(526,396),(531,393),(531,382),(537,378),(542,379),(544,384),(554,384),(563,395),(579,393),(587,393),(598,398),(603,403),(609,406),(619,409),(622,411),(631,412)],
[(509,307),(520,312),(526,325),(541,329),(558,335),(564,341),(584,343),(595,340),(603,335),(613,336),(616,343),(626,350),(629,345),(648,353),(653,351),(659,352),(664,361),(670,364)]]
def cart(p):
    return (-42+(p[0]-703)/241,-19+(354-p[1])/240.5)
# Equirectangular projection. 1.17 mm per km on the original figure at 19.1 S.
def local(x,y):
    return (56+1.17*R*pi/180*cos(radians(19.1))*(x+42.746),
            1+1.17*R*pi/180*(y+19.41))
def overview(x,y):
    return (3.2+(x+74)*1.135,33.7+(y+34)*1.135)
def pt(p):
    return '(%.3f,%.3f)' % p
def path(data,transform=local):
    return '--'.join(pt(transform(*p)) for p in data)
out=[]
add=out.append
add(r"""% TikZ locator map. Projected vertices generated in analysis/map/draw_map.py.
\begingroup
""" + tex_colors() + r"""
\begin{tikzpicture}[x=1mm,y=1mm,font=\sffamily\footnotesize,text=ink,inner sep=.55mm,
  line cap=round,line join=round,>=latex,
  city/.style={font=\sffamily\bfseries\fontsize{9}{10}\selectfont},
  smalltxt/.style={font=\sffamily\fontsize{7.3}{8.5}\selectfont},
  ticks/.style={font=\sffamily\fontsize{6.5}{7.5}\selectfont,text=ink}]
\useasboundingbox (0,0) rectangle (168,82);
\path[fill=paper] (56,1) rectangle (167.7,81.5);
\draw[ink!30,line width=.4pt] (51.3,2)--(51.3,81);
""")
add(r'\path[fill=ink!4,draw=ink,line width=.45pt] '+path(load('br'),overview)+'--cycle;')
add(r'\path[fill=ink!25,draw=ink,line width=.5pt] '+path(load('mg'),overview)+'--cycle;')
add(r'\coordinate (study) at '+pt(overview(-42.18,-19.1))+';')
add(r"""\node[font=\sffamily\bfseries\small] at (25.1,60.1) {Brazil};
\fill[ink,draw=paper,line width=.7pt] (study) circle (1.25);
\draw[ink,line width=.5pt] (35.7,51.4)--(31,46.0)--(22.5,46.0);
\node[smalltxt,text=ink,anchor=east] at (22,46.0) {Minas Gerais};
\draw[ink,line width=.55pt] (study)--(42.4,43.2)--(42.4,40.2);
\node[smalltxt,text=ink,anchor=north] at (40.9,40) {Study area};
\draw[ink!30,line width=.4pt] (1.4,31.6)--(48.2,31.6);
\node[anchor=west,font=\sffamily\bfseries\fontsize{10}{11}\selectfont,text=ink] at (1.0,27) {85.8 km};
\node[anchor=west,smalltxt,align=left] at (1.0,20.7) {Along the river between\\public gauges};
\node[anchor=west,font=\sffamily\bfseries\fontsize{10}{11}\selectfont] at (1.0,11.1) {68 km};
\node[anchor=west,smalltxt,align=left] at (1.0,4.8) {Direct distance from the intake\\to the downstream gauge};
\begin{scope}
\clip (56,1) rectangle (167.7,81.5);
""")
for x in [-42.6,-42.4,-42.2,-42.0]:
    xx=local(x,-19)[0]
    add(r'\draw[ink!12,line width=.28pt] (%.3f,1)--(%.3f,81.5);'%(xx,xx))
    add(r'\node[ticks,fill=paper] at (%.3f,79.0){%.1f$^\circ$W};'%(xx,-x))
for y in [-19.2,-19.0]:
    yy=local(-42,y)[1]
    add(r'\draw[ink!12,line width=.28pt] (56,%.3f)--(167.7,%.3f);'%(yy,yy))
    add(r'\node[ticks,fill=paper,anchor=west] at (56.7,%.3f){%.1f$^\circ$S};'%(yy,-y))
for tr in tributaries:
    add(r'\draw[river,line width=.78pt] '+path([cart(t) for t in tr])+';')
line=path(load('rio'))
add(r'\draw[paper,line width=3.3pt] '+line+';')
add(r'\draw[river,line width=2.1pt] '+line+';')
add(r'\draw[water,line width=.5pt] '+line+';')
for k,p in [('plant',intake),('station',gv),('town',bo),('down',seat)]:
    add(r'\coordinate ('+k+') at '+pt(local(*p))+';')
    print(k,local(*p))
add(r"""\end{scope}
\draw[ink!30,line width=.4pt] (56,1) rectangle (167.7,81.5);
\node[smalltxt,text=ink,rotate=-7] at (94.0,58.2) {\itshape Rio Corrente Grande};
\node[smalltxt,text=ink,rotate=-9] at (94,36.8) {\itshape Rio Santo Antônio};
\fill[ink,draw=paper,line width=.8pt] (town) circle (1.15);
\node[city,anchor=east] at ([xshift=-1.5mm]town) {Belo Oriente};
\fill[ink,draw=paper,line width=.8pt] (down) circle (1.15);
\node[city,anchor=east] at ([xshift=-1.6mm]down) {Governador Valadares};
\fill[ink,draw=paper,line width=.8pt] ([shift={(-1.45mm,-1.45mm)}]plant) rectangle ([shift={(1.45mm,1.45mm)}]plant);
\draw[ink,line width=.5pt] (plant)--(107,7.4)--(110,7.4);
\node[align=left,anchor=west,smalltxt] at (110.5,7.4) {\textcolor{ink}{\textbf{CENIBRA water intake}}\\Near gauge 56719998};
\draw[draw=ink,fill=paper,line width=.9pt] (station) circle (1.45);
\draw[ink,line width=.55pt] (station)--(158,59.6)--(158,54.0);
\node[smalltxt,anchor=north east,text=ink] at (165.8,53.8) {\textbf{Gauge 56850000}};
\node[text=ink,font=\sffamily\bfseries\itshape\small,rotate=44] at (127.5,32.9) {Rio Doce};
\draw[river,line width=.7pt,->] (125.7,26.3)--(134.4,34.7);
\begin{scope}[shift={(62.8,10.0)}]
\fill[ink] (0,5)--(-1.8,-1.8)--(0,-.35)--(1.8,-1.8)--cycle;
\node[smalltxt] at (0,7){\textbf{N}};
\end{scope}
\begin{scope}[shift={(141.3,6.4)}]
\draw[ink,line width=.5pt] (0,0)rectangle(23.4,1.35);
\fill[ink] (0,0)rectangle(11.7,1.35);
\node[ticks] at (0,-2.2){0};
\node[ticks] at (11.7,-2.2){10};
\node[ticks] at (23.4,-2.2){20};
\node[ticks] at (11.7,3.4){km};
\end{scope}
\end{tikzpicture}%
\endgroup""")
out[0]=out[0].replace('}\n\\definecolor','}%\n\\definecolor').replace('}\n\\begin{tikzpicture}','}%\n\\begin{tikzpicture}').replace('begingroup\n','begingroup%\n')
(root.parents[1]/'figures'/'rio_doce.tex').write_text('\n'.join(out)+'\n')

