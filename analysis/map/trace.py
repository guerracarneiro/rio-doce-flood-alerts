"""Generalized Rio Doce trace. Manual digitization of line midpoints on Fig. 1 of
Freire and Pinto (2022, p. 4), supplied PDF p. 10. The source map is credited to
CPRM (2021). Approximate geography only. Do not measure along-channel distance
or infer the coordinates of the industrial monitoring instrument from this line.
Use pdfimages -f 10 -l 10 -j Freire_Pinto_2022.pdf sc to inspect 1371x956 sc-000.jpg.
"""
import csv
from pathlib import Path
from math import radians,asin,cos,hypot,sin
# Geographic grid ticks. Origin at upper left. Pixel precision ~0.44 km in this reach.
# -43° and -42° at x 462.0,703.0. -18° and -19° at y 113.5,354.0.
def xy(x,y):
    return (-42+(x-703)/241,-19+(354-y)/240.5)
def dist(a,b):
    x,y=map(radians,a)
    u,v=map(radians,b)
    return 2*6371.0088*asin(hypot(sin((y-v)/2),(cos(y)*cos(v))**0.5*sin((x-u)/2)))
# The station markers and labels obscure small segments near both endpoints.
# Insert the documented intake and gauge as fixed geographic reference points,
# not pixel readings from the basin-scale figure.
intake=(-42-23/60-46/3600, -19-19/60-37/3600)
gauge=(-41-57/60-3.2/3600, -18-52/60-59.8/3600)
# Midpoints of river (where both banks are resolved). No decorative curves.
points=[(577,475),(585,472),(590,470),(592,467),(598,465),(599,459),(601,451),
(603,448),(601,445),(603,441),(602,435),(604,433),'intake',
(613,432),(616,428),(617,426),(618,422),(622,419),(624,416),(631,412),
(632,410),(632,407),(634,405),(638,403),(640,400),(644,396),(645,394),
(648,392),(651,391),(655,389),(659,386),(662,382),(664,379),(666,377),
(666,373),(669,372),(670,369),(670,364),(674,359),(678,356),(680,352),
(680,348),(682,346),(686,345),(690,342),(693,338),(695,336),(700,336),
(703,335),(706,332),(708,330),(712,328),'gauge',
(718,320),(722,318),(726,317),(731,318),(735,319),(742,321),(747,322)]
rows=[]
for pt in points:
    tag=pt if isinstance(pt,str) else 'CPRM'
    lon,lat=intake if tag=='intake' else gauge if tag=='gauge' else xy(*pt)
    rows.append((f'{lon:.6f}',f'{lat:.6f}',tag))
with Path(__file__).with_name('rio.csv').open('w',newline='') as fp:
    w=csv.writer(fp)
    w.writerow(['longitude','latitude','reference'])
    w.writerows(rows)
print('Geodetic approximation, direct distance in km',dist(intake,gauge))
