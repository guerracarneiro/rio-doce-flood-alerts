"""Rebuild the budget curves, horizon, coverage, delivery and station figures."""
import argparse
import csv
import io
import os
import subprocess
import tempfile
from datetime import date
from pathlib import Path
from zipfile import ZipFile

from figure_style import MODEL_INKS, MODEL_MARKERS, POLICY_LINES, model_symbol, tex_colors

ROOT = Path(__file__).resolve().parents[1]
MODELS = {"LSTM C":"LSTM_F4F2_A_CLIM", "Ridge P":"RIDGE_R_NP",
          "TF2.5 XReg":"TF25_XREG", "TF3 P":"TF30_P34_PAST",
          "Persistence":"B_MAX_PERS", "Climatology":"B_MAX_CLIM"}
MODEL_COLUMNS = {"LSTM C":"LSTM", "Ridge P":"Ridge", "Climatology":"Clim"}
POLICIES = {"Daily":"daily", "CD-7":"cooldown7"}
TIKZ_BEGIN = r"\begin{tikzpicture}[x=1mm,y=1mm,text=ink,font=\fontsize{7.3}{8.1}\selectfont,line cap=round,line join=round]"
TIKZ_END = r"\end{tikzpicture}"


def draw(points, style="ink,line width=.44pt"):
    if len(points) < 2:
        raise ValueError("A line requires at least two points.")
    return r"\draw[%s] " % style + "--".join("(%.4f,%.4f)" % p for p in points)+";"


def text_at(x, y, label, options=""):
    return r"\node[inner sep=.5pt,%s] at (%.4f,%.4f) {%s};" % (options, x, y, label)


class Axis:
    """Linear plot coordinates and labelled ticks in a fixed figure rectangle."""
    def __init__(self, left, bottom, width, height, xlim, ylim):
        self.left, self.bottom, self.width, self.height = left, bottom, width, height
        self.xlim, self.ylim = xlim, ylim

    def point(self, x, y):
        a,b = self.xlim
        c,d = self.ylim
        return (self.left+self.width*(x-a)/(b-a), self.bottom+self.height*(y-c)/(d-c))

    def axes(self, xticks, yticks, xlabel="", ylabel="", show_y=True):
        x, y = self.left, self.bottom
        out = [draw([(x,y+self.height),(x,y),(x+self.width,y)])]
        for val,label in xticks:
            u = self.point(val,self.ylim[0])[0]
            out += [draw([(u,y),(u,y-.8)]), text_at(u,y-2.8,label)]
        for val,label in yticks:
            v = self.point(self.xlim[0],val)[1]
            out.append(draw([(x-.8,v),(x,v)]))
            if show_y:
                out.append(text_at(x-1.5,v,label,"anchor=east"))
        if xlabel:
            out.append(text_at(x+self.width/2,y-7.1,xlabel))
        if ylabel:
            out.append(text_at(x-10.4,y+self.height/2,ylabel,"rotate=90"))
        return out


def ticks(values):
    return [(v, str(v)) for v in values]


def series(axis, model, data, policy="Daily", markers=None):
    coords = [axis.point(x,y) for x,y in data]
    style = f"{MODEL_INKS[model]},{POLICY_LINES[policy]},line width=.85pt"
    out = [draw(coords, style)]
    if markers is None:
        markers = data
    out.extend(model_symbol(model, *axis.point(x,y)) for x,y in markers)
    return out


def comparison_curves(axis, curves, policy="Daily"):
    """Keep coincident segments and nearby symbols visible at their true coordinates."""
    groups = {}
    marks = {}
    for name, values in curves.items():
        for segment in zip(values,values[1:]):
            groups.setdefault(segment,[]).append(name)
        for x,y in values:
            marks.setdefault(x,[]).append((name,axis.point(x,y)))
    out = []
    for segment, names in groups.items():
        points = [axis.point(*p) for p in segment]
        for i,name in enumerate(names):
            width=.82+.78*(len(names)-i-1)
            out.append(draw(points,f"{MODEL_INKS[name]},{POLICY_LINES[policy]},line width={width:.2f}pt"))
    for values in marks.values():
        # Nest symbols that would otherwise obscure one another in print.
        # The center of every symbol remains at the measured value.
        clusters = []
        for entry in sorted(values,key=lambda t:t[1][1]):
            if not clusters or entry[1][1]-clusters[-1][-1][1][1]>1.1:
                clusters.append([])
            clusters[-1].append(entry)
        for cluster in clusters:
            cluster.sort(key=lambda t:(MODEL_MARKERS[t[0]][1],t[0]!="Ridge P",t[0]))
            for i,(name,(x,y)) in enumerate(cluster):
                radius=.64+.58*(len(cluster)-i-1)
                out.append(model_symbol(name,x,y,radius=radius))
    return out


def legend_entry(x,y,model,policy="Daily",label=None):
    style = f"{MODEL_INKS[model]},{POLICY_LINES[policy]},line width=.85pt"
    return [draw([(x,y),(x+4.8,y)],style),
            model_symbol(model,x+2.4,y),
            text_at(x+6,y,model if label is None else label,"anchor=west")]


def tikz(body):
    return "\n".join([r"\begingroup%", tex_colors(), TIKZ_BEGIN, *body, TIKZ_END, r"\endgroup", ""])


def write_budget(steps_path, output_path):
    with steps_path.open() as f:
        rows = list(csv.DictReader(f))
    by_model = {}
    for row in rows:
        by_model.setdefault(row["model"], []).append((float(row["F_limit"]),100*float(row["C7"])))
    groups = [
        ("Ridge regression", ("Ridge U","Ridge P","Persistence","Climatology")),
        ("Recurrent networks", ("LSTM C","LSTM N","Persistence")),
        ("TimesFM 2.5", ("TF2.5 U","TF2.5 XReg","Persistence")),
        ("TimesFM 3", ("TF3 U","TF3 P","Persistence")),
    ]
    body = []
    for i,(heading,models) in enumerate(groups):
        x, y = 82*(i%2), 49*(1-i//2)
        axis = Axis(x,y,65,28,(0,12),(0,100))
        body.extend(axis.axes(ticks((0,2,4,6,8,10,12)),ticks((0,20,40,60,80,100))))
        body.append(text_at(x,y+40.8,heading,"anchor=west,font=\\small\\bfseries"))
        for j,model in enumerate(models):
            body.extend(legend_entry(x+32*(j%2), y+35.9-3.7*(j//2),model))
            points = sorted((a,b) for a,b in by_model[model] if a<=12)
            if points[0][0] != 0:
                raise ValueError(f"Missing zero-budget coverage for {model}")
            step = [points[0]]
            jumps = []
            for a,b in points[1:]:
                if b != step[-1][1]:
                    step += [(a,step[-1][1]),(a,b)]
                    jumps.append((a,b))
            step.append((12,step[-1][1]))
            body.extend(series(axis,model,step,markers=jumps))
    body.append(text_at(73.5,-8.5,"False-alarm budget per 100 preventive dates"))
    body.append(text_at(-10.4,41,"Seven-day coverage (\\%)","rotate=90"))
    output_path.write_text(tikz(body))


def data_rows(data_root, relative):
    if data_root.is_dir():
        with (data_root/relative).open(encoding="utf-8-sig") as stream:
            return list(csv.DictReader(stream))
    with ZipFile(data_root) as archive:
        with archive.open("JISA_RioDoce_GV/"+relative) as raw:
            return list(csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig")))


def matching(rows, **filters):
    values = [row for row in rows if all(row[k]==str(v) for k,v in filters.items())]
    if len(values)!=1:
        raise ValueError((filters,len(values)))
    return values[0]


def metric_figures(data_root):
    subset = dict(mode="P1",threshold="4.0",horizon=15)
    horizons = data_rows(data_root,"data/derived/max_horizon.csv")
    policies = data_rows(data_root,"data/derived/service_summary.csv")
    deliveries = data_rows(data_root,"data/derived/delivery_reliability.csv")
    outages = data_rows(data_root,"data/derived/blackout_coverage.csv")
    x_leads = (1,3,7,15)
    metrics = {}
    horizon_models = ("LSTM C","Ridge P","TF2.5 XReg","TF3 P","Persistence")
    coverage_models = ("LSTM C","Ridge P","TF2.5 XReg","Climatology")
    for name,models,x_label,x_key,y_label,ylim,yticks in (
        ("max_horizon",horizon_models,"Forecast window (days)","h","RMSE of maximum level (m)",(0,1.20),(0,.3,.6,.9,1.2)),
        ("lead_coverage",coverage_models,"Required preparation lead (days)","k","Episodes covered (\\%)",(0,100),(0,20,40,60,80,100)),
    ):
        rows = []
        for k in x_leads:
            row = {x_key:k}
            for model in models:
                key = MODELS[model]
                if name=="max_horizon":
                    row[key] = float(matching(horizons,mode="P1",population="wet",model=key,horizon=k)["rmse"])
                else:
                    row[key] = 100*float(matching(policies,**subset,model=key,policy="daily")["C"+str(k)])
            rows.append(row)
        axis = Axis(0,0,62,31,(.65,15.35),ylim)
        body = axis.axes(ticks(x_leads),ticks(yticks),x_label,y_label)
        curves = {}
        for j,model in enumerate(models):
            body.extend(legend_entry(21*(j%3),40-4.2*(j//3),model))
            values=[(r[x_key],r[MODELS[model]]) for r in rows]
            assert all(ylim[0]<=v<=ylim[1] for _,v in values)
            curves[model]=values
        body.extend(comparison_curves(axis,curves))
        metrics[name] = rows,tikz(body)

    for name, xs, x_key, x_label, y_label, source, selector, output in (
        ("delivery_coverage",(0.,.1,.25,.5),"p","Independent loss probability","Expected coverage (\\%)",
         deliveries,"loss_probability","expected_coverage"),
        ("blackout_coverage",(0,1,2,3,7),"b","Outage duration (days)","Protected episodes (\\%)",
         outages,"blackout_days","guaranteed_coverage"),
    ):
        rows = []
        for value in xs:
            row={x_key:value}
            for model, prefix in MODEL_COLUMNS.items():
                for policy, key in POLICIES.items():
                    record=matching(source,**subset,model=MODELS[model],policy=key,min_lead=1,**{selector:value})
                    row[prefix+"_"+key]=100*float(record[output])
            rows.append(row)
        if x_key=="p":
            xt = [(0,"0"),(.1,".1"),(.25,".25"),(.5,".5")]
            ylim=(35,90)
            yt=ticks((40,50,60,70,80,90))
        else:
            xt=ticks(xs)
            ylim=(0,100)
            yt=ticks((0,20,40,60,80,100))
        body=[]
        for j,(policy,key) in enumerate(POLICIES.items()):
            axis=Axis(35*j,0,31,28,(xs[0],xs[-1]),ylim)
            body+=axis.axes(xt,yt,ylabel=y_label if j==0 else "",show_y=(j==0))
            body.append(text_at(axis.left+axis.width/2,31,policy,"font=\\bfseries"))
            curves={model:[(r[x_key],r[prefix+"_"+key]) for r in rows]
                    for model,prefix in MODEL_COLUMNS.items()}
            body.extend(comparison_curves(axis,curves,policy))
        for j,model in enumerate(MODEL_COLUMNS):
            # Legend symbols identify models. Panels label the line policy.
            symbol_x = 23*j
            body += [model_symbol(model,symbol_x,36.2),text_at(symbol_x+2,36.2,model,"anchor=west")]
        body.append(text_at(33,-7.6,x_label))
        metrics[name] = rows,tikz(body)
    return metrics


def station_figure(data_root):
    start, end = date(2023,1,1),date(2026,9,30)
    records = data_rows(data_root,"data/gv/gv_daily_products.csv")
    reports = data_rows(data_root,"data/gv/gv_documentary_case_details.csv")
    impacts=sorted({(r["event_id"],date.fromisoformat(r["documentary_anchor"])) for r in reports})
    offset=lambda d:(d-start).days
    rows=[]
    for r in records:
        d=date.fromisoformat(r["date"])
        if start<=d<=end:
            def level(key):
                return float(r[key])/100 if r[key] else "nan"
            rows.append({"x":offset(d),"qc":level("qc_mean_primary_cm"),
                         "rawmax":level("raw_paired_secondary_cm") if d.year>=2024 else "nan"})
    if [r["x"] for r in rows]!=list(range(offset(end)+1)):
        raise ValueError("The city figure requires an uninterrupted calendar index.")
    axis=Axis(0,0,148,36,(0,offset(end)),(.6,5.5))
    ticks_x=[(offset(date(y,1,1)),"Jan "+str(y)) for y in range(2023,2027)]+[(offset(end),"Sep 2026")]
    body=axis.axes(ticks_x,ticks((1,2,3,4,5)),"Calendar date","City gauge level (m)")
    first_missing=1+max(r["x"] for r in rows if r["qc"]!="nan" or r["rawmax"]!="nan")
    x0,y0=axis.point(first_missing,.6)
    x1,y1=axis.point(offset(end),5.5)
    body.append(r"\fill[ink!6!paper] (%.4f,%.4f) rectangle (%.4f,%.4f);"%(x0,y0,x1,y1))
    body.append(text_at((x0+x1)/2,16,"No exported values","rotate=90,font=\\scriptsize"))
    transition = offset(date(2024,1,1))
    assert max(r["x"] for r in rows if r["qc"]!="nan") < transition
    assert min(r["x"] for r in rows if r["rawmax"]!="nan") == transition
    x_transition = axis.point(transition,.6)[0]
    body.append(draw([(x_transition,0),(x_transition,33)],"ink,line width=.29pt"))
    body.append(text_at(x_transition,35.2,"Series change"))
    # Distinct observed series use the same ink. Open symbols are added at
    # monthly intervals to the later series for a second visual cue.
    for key in ("qc","rawmax"):
        points=[]
        marks=[]
        for r in rows:
            value=r[key]
            if value=="nan":
                if len(points)>=2: body.append(draw(points,"ink,line width=.51pt"))
                points=[]
            else:
                points.append(axis.point(r["x"],value))
                if key=="rawmax" and date.fromordinal(start.toordinal()+r["x"]).day==1:
                    marks.append(points[-1])
        if len(points)>=2: body.append(draw(points,"ink,line width=.51pt"))
        for x,y in marks:
            body.append(r"\draw[ink,fill=paper,line width=.4pt] (%.4f,%.4f) circle[radius=.36mm];"%(x,y))
    body.append(draw([axis.point(0,3.6),axis.point(offset(end),3.6)],"ink,thin,dashed"))
    for i,(event,day) in enumerate(impacts):
        pos=axis.point(offset(day),0)[0]
        body.append(draw([(pos,0),(pos,33)],"ink,line width=.36pt"))
        body.append(r"\fill[ink] (%.4f,33.7)--(%.4f,32.4)--(%.4f,33.7)--cycle;"%(pos-.65,pos,pos+.65))
        body.append(text_at(pos,35.2,event,"anchor=west" if i==0 else ""))
    for pos,label,marker,sty in ((0,"Quality-controlled daily mean",False,"solid"),
                                (47,"Maximum of 07h and 17h readings",True,"solid"),
                                (106,"Station reference (3.60 m)",False,"dashed")):
        body.append(draw([(pos,40.4),(pos+5,40.4)],"ink,line width=.6pt,"+sty))
        if marker:
            body.append(r"\draw[ink,fill=paper,line width=.4pt] (%.4f,40.4) circle[radius=.55mm];" % (pos+2.5))
        body.append(text_at(pos+6.2,40.4,label,"anchor=west"))
    return rows,tikz(body)


def pdf_document(body):
    # A natural-size PDF page requires only the LaTeX and TikZ packages
    # also used to typeset the manuscript.
    return r"""\documentclass{article}
\usepackage[T1]{fontenc}
\usepackage{lmodern}
\renewcommand{\rmdefault}{ptm}
\usepackage{tikz}
\pagestyle{empty}
\begin{document}
\setbox0=\hbox{""" +body.strip()+r"""}
\setbox0=\hbox{\kern1mm\vbox{\kern1mm\hbox{\box0}\kern1mm}\kern1mm}
\pdfpagewidth=\wd0
\pdfpageheight=\dimexpr\ht0+\dp0\relax
\pdfhorigin=0pt
\pdfvorigin=0pt
\shipout\box0
\end{document}
"""


def compile_pdf(source, destination):
    with tempfile.TemporaryDirectory() as directory:
        pdfdir=Path(directory)
        path=pdfdir/(destination.stem+".tex")
        path.write_text(source)
        env=dict(os.environ)
        env.setdefault("SOURCE_DATE_EPOCH","946684800")
        env["FORCE_SOURCE_DATE"]="1"
        built=subprocess.run(["pdflatex","-halt-on-error","-interaction=batchmode",
                              "-no-shell-escape",path.name],cwd=pdfdir,env=env,
                             stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        if built.returncode:
            raise RuntimeError((pdfdir/(destination.stem+".log")).read_text()[-3000:])
        destination.write_bytes((pdfdir/(destination.stem+".pdf")).read_bytes())


def source_root():
    if (ROOT/"data/derived").is_dir():
        return ROOT
    return ROOT/"repositorio_completo.zip"


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root",type=Path,default=source_root())
    parser.add_argument("--figures",type=Path,default=ROOT/"figures")
    parser.add_argument("--sources",type=Path,default=None,help="Save plot CSVs and self-contained TeX files.")
    parser.add_argument("--group",choices=("all","upstream","city"),default="all")
    args=parser.parse_args()
    args.figures.mkdir(parents=True,exist_ok=True)
    sources = args.sources or (ROOT/"plot_sources" if (ROOT/"plot_sources").is_dir() else None)
    if sources:
        sources.mkdir(parents=True,exist_ok=True)
    metrics={}
    if args.group!="city":
        write_budget(ROOT/"analysis/false_budget_steps.csv",args.figures/"budget.tex")
        metrics.update(metric_figures(args.data_root))
    if args.group!="upstream":
        metrics["gv_hydrometry"]=station_figure(args.data_root)
    for name,(rows,body) in metrics.items():
        source=pdf_document(body)
        if sources:
            with (sources/(name+".csv")).open("w",newline="") as f:
                writer=csv.DictWriter(f,fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            (sources/(name+".tex")).write_text(source)
        compile_pdf(source,args.figures/(name+".pdf"))


if __name__=="__main__":
    main()
