"""Render the published station comparison from the single supplied graphical source.

The source preserves observation layers as pixel masks, fit segments and interval
endpoints as vector paths, and counts and estimates as labels. Rendering these
objects does not recover individual dates or re-estimate a regression.
Requires Poppler (pdfimages and pdftotext), pdfLaTeX and TikZ.
"""
import argparse
import hashlib
import os
import re
import shutil
import struct
import subprocess
import tempfile
import zlib
from pathlib import Path
from figure_style import INK, tex_colors

ROOT = Path(__file__).resolve().parents[1]
SOURCE_NAME = "figura_02_associacao_por_periodo.pdf"
SOURCE_HASH = "069c160fb9b76ec2259a98360ac0bc3bdde0e86f3144418573b65fd90e0d66d9"
CITY_REFERENCES = ("3.00", "3.20", "3.60")
NUMBER = r"([\d.]+)"
SEGMENT = rf"\n{NUMBER} {NUMBER} m\n{NUMBER} {NUMBER} l\n\n([BS])"
IMAGE = rf"q {NUMBER} 0 0 {NUMBER} {NUMBER} {NUMBER} cm /I(\d) Do Q"
CLIP = rf"q {NUMBER} {NUMBER} {NUMBER} {NUMBER} re W n"


def source_panels(source):
    data = source.read_bytes()
    if hashlib.sha256(data).hexdigest() != SOURCE_HASH:
        raise ValueError("The archived figure differs from the supplied source.")
    page = re.search(rb"/Type /Page\s.*?/Contents (\d+) 0 R", data, re.S)
    stream = re.search(rb"\n" + page[1] + rb" 0 obj\s.*?stream\n(.*?)\nendstream", data, re.S)
    contents = zlib.decompress(stream[1]).decode("latin1")
    images = list(re.finditer(IMAGE, contents))
    if len(images) != 4:
        raise ValueError("Expected one observation layer in each panel.")
    result = []
    for i, image in enumerate(images):
        end = images[i + 1].start() if i < 3 else len(contents)
        panel = contents[image.end():end]
        bounds = tuple(map(float, re.search(CLIP, panel).groups()))
        # Read tick and fit coordinates directly from the plotting commands.
        segments = [(tuple(map(float, (x, y, u, v))), paint)
                    for x, y, u, v, paint in re.findall(SEGMENT, panel)]
        left, bottom, width, height = bounds
        xticks = sorted({x for (x, y, u, v), _ in segments if abs(y-bottom) < .001
                         and abs(x-u) < .001 and abs(y-v-3.5) < .001})
        # On right panels, y-axis labels are shared; recover tick positions from gridlines.
        yticks = sorted({y for (x, y, u, v), _ in segments if abs(left-x) < .001
                         and abs(u-x-width) < .001 and abs(y-v) < .001
                         and bottom+.01 < y < bottom+height-.01})
        fits = [coords for coords, paint in segments if i >= 2 and paint == "S"
                and abs(coords[0]-coords[2]) > 1 and abs(coords[1]-coords[3]) > 1
                and bottom <= coords[1] <= bottom+height and bottom <= coords[3] <= bottom+height]
        centers = [(x+u)/2 for x, y, u, v in fits]
        intervals = [(x, y, v) for (x, y, u, v), paint in segments if paint == "S"
                     and abs(x-u) < .001 and any(abs(x-c)<.001 for c in centers)
                     and bottom < y < v < bottom+height]
        assert len(xticks) == (7 if i < 2 else 6)
        assert len(yticks) == (4 if i < 2 else 5)
        assert len(fits) == len(intervals) == (0 if i < 2 else 3)
        layer = tuple(map(float, image.groups()[:4]))
        result.append((bounds, xticks, yticks, fits, intervals, layer))
    return result


def cloud(mask, output):
    """Use the archived soft mask to draw the observation layer on white."""
    data = mask.read_bytes()
    header = re.match(rb"P6\s+(\d+)\s+(\d+)\s+255\s", data)
    w, h = map(int, header.groups())
    pixels = data[header.end():]
    if len(pixels) != 3*w*h or pixels[::3] != pixels[1::3] or pixels[::3] != pixels[2::3]:
        raise ValueError("Expected a grayscale soft mask from pdfimages.")
    ink = int(INK[1:3], 16)
    assert INK[1:3] == INK[3:5] == INK[5:7]
    ramp = bytes(round(255 - a*(255-ink)*.74/255) for a in range(256))
    values = pixels[::3].translate(ramp)
    rows = b"".join(b"\0" + values[i:i+w] for i in range(0, len(values), w))

    def chunk(name, payload):
        return (struct.pack(">I", len(payload)) + name + payload
                + struct.pack(">I", zlib.crc32(name+payload)))
    output.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">2I5B", w,h,8,0,0,0,0))
                       + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))


def marker(shape, x, y, solid):
    style = "draw=ink,fill=" + ("ink" if solid else "paper") + ",line width=.75pt"
    if shape == 0:
        return rf"\draw[{style}] ({x},{y}) circle[radius=2.45bp];"
    if shape == 1:
        return rf"\draw[{style}] ({x-2.18},{y-2.18}) rectangle ({x+2.18},{y+2.18});"
    return rf"\draw[{style}] ({x},{y+3.1})--({x+2.85},{y-2.1})--({x-2.85},{y-2.1})--cycle;"


def draw(panels, counts):
    code = [r"""\documentclass{article}
\usepackage[T1]{fontenc}
\usepackage{lmodern,graphicx,tikz}
\pdfinfoomitdate=1\pdftrailerid{}\pdfsuppressptexinfo=15
\begin{document}
\hoffset=-1in\voffset=-1in
\setbox0=\hbox{""", tex_colors(),
            r"""\begin{tikzpicture}[x=1bp,y=1bp,draw=ink,text=ink,
font=\sffamily\fontsize{9.3}{10}\selectfont,inner sep=0pt,outer sep=0pt]
\path[use as bounding box](0,15)rectangle(427,399);
"""]
    prior = []
    for i,(bounds, xs, ys, fits, intervals, layer) in enumerate(panels):
        left,bottom,width,height = bounds
        lw,lh,lx,ly = layer
        upper = i<2
        title = [
            f"A   2000 to 2018 ({counts[0]:,} pairs)",
            f"B   2018 to 2026 ({counts[1]:,} pairs)",
            "C   2000 to 2018", "D   2018 to 2026"
        ][i]
        code += [rf"\node[anchor=south west,font=\sffamily\bfseries\fontsize{{9.3}}{{10}}\selectfont] at ({left},{bottom+height+(4 if upper else 12)}){{{title}}};",
                 r"\begin{scope}",
                 rf"\clip ({left},{bottom}) rectangle ({left+width},{bottom+height});",
                 rf"\node[anchor=south west] at ({lx},{ly}){{\includegraphics[width={lw}bp,height={lh}bp]{{cloud{i}.png}}}};"]
        if not upper:
            for j, ((x,y,u,v),(c,low,high)) in enumerate(zip(fits, intervals)):
                assert abs((x+u)/2-c)<.001
                cy = (y+v)/2
                code += [rf"\draw[ink,thin,dashed] ({c},{bottom})--({c},{bottom+height});",
                         rf"\draw[ink,line width=1.15pt] ({x},{y})--({u},{v});",
                         rf"\draw[ink,line width=.75pt] ({c},{low})--({c},{high});",
                         rf"\draw[ink,line width=.75pt] ({c-3},{low})--({c+3},{low}) ({c-3},{high})--({c+3},{high});",
                         marker(j,c,cy,True)]
                if i == 2:
                    prior.append(cy)
                else:
                    code.append(marker(j,c,prior[j],False))
                value = 3 + (cy-ys[0])/(ys[1]-ys[0])
                code += [rf"\node[fill=paper,anchor=west,inner sep=.6bp] at ({c+4},{cy-6.5}){{{value:.2f}}};"]
        code += [r"\end{scope}",
                 rf"\draw[ink,line width=.65pt] ({left},{bottom+height})--({left},{bottom})--({left+width},{bottom});"]
        if not upper:
            for j, (x,y,u,v) in enumerate(fits):
                code.append(rf"\node[anchor=south] at ({(x+u)/2},{bottom+height+1}){{{CITY_REFERENCES[j]}}};")
        for j,x in enumerate(xs):
            value = str(j) if upper else f"{2.75+j*.25:.2f}"
            code += [rf"\draw ({x},{bottom})--({x},{bottom-2.6});",
                     rf"\node[anchor=north] at ({x},{bottom-4.3}){{{value}}};"]
        for j,y in enumerate(ys):
            if i%2 == 0:
                value = 2+2*j if upper else 3+j
                code += [rf"\draw ({left},{y})--({left-2.6},{y});",
                         rf"\node[anchor=east] at ({left-4.5},{y}){{{value}}};"]
        if i%2 == 0:
            code.append(rf"\node[rotate=90] at (10,{bottom+height/2}){{Upstream level (m)}};")
        code.append(rf"\node at ({left+width/2},{bottom-22}){{City level (m)}};")
    for j in range(len(CITY_REFERENCES)):
        code.append(marker(j,53+11*j,36,True))
    code.extend([r"\node[anchor=west] at (82,36){Local estimates};",
                 r"\draw[ink] (272,32)--(272,40) (269,32)--(275,32) (269,40)--(275,40);",
                 r"\node[anchor=west] at (279,36){95\% interval};",
                 r"\node[anchor=west] at (50,22){Earlier estimates in D};"])
    for j,reference in enumerate(CITY_REFERENCES):
        x = 162+62*j
        code.extend([marker(j,x,22,False),
                     rf"\node[anchor=west] at ({x+6},22){{{reference} m}};"])
    code.extend([r"\end{tikzpicture}}",
                 r"\pdfpagewidth=\wd0\pdfpageheight=\ht0\advance\pdfpageheight by\dp0",
                 r"\shipout\box0\end{document}"])
    return "\n".join(code)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path, nargs="?", default=ROOT)
    source = parser.parse_args().repo.resolve() / "source_gv_association" / SOURCE_NAME
    panels = source_panels(source)
    labels = subprocess.check_output(["pdftotext", "-layout", str(source), "-"]).decode()
    counts = [int(n.replace(".","")) for n in re.findall(r"n\s*=\s*([\d.]+)", labels)]
    assert len(counts)==2
    with tempfile.TemporaryDirectory() as temporary:
        tmp = Path(temporary)
        subprocess.run(["pdfimages", str(source), "layer"], cwd=tmp, check=True)
        for i in range(4):
            cloud(tmp/f"layer-{2*i+1:03}.ppm", tmp/f"cloud{i}.png")
        (tmp/"figure.tex").write_text(draw(panels, counts))
        env = dict(os.environ, SOURCE_DATE_EPOCH="946684800")
        build = subprocess.run(["pdflatex","-halt-on-error","-interaction=nonstopmode","figure.tex"],
                               cwd=tmp, env=env, capture_output=True, text=True)
        if build.returncode:
            raise RuntimeError(build.stdout[-1800:])
        destination = ROOT/"figures"/"gv_ind_association.pdf"
        shutil.copyfile(tmp/"figure.pdf", destination)
        print(destination)


if __name__ == "__main__":
    main()
