"""Draw the forecast and send dates for the third eligible upstream episode."""
import csv
import sys
from datetime import date, timedelta
from pathlib import Path
from figure_style import POLICY_LINES, model_symbol, tex_colors

ROOT = Path(__file__).resolve().parents[1]
REPO = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT
SOURCE = REPO / "data" / "derived"
H, K = 15, 7


def matches(row):
    return (row["mode"], row["model"], row["seed"], row["threshold"], row["horizon"]) == (
        "P1", "LSTM_F4F2_A_CLIM", "11", "4.0", str(H)
    )


with (SOURCE / "episode_warnings.csv").open() as stream:
    records = [r for r in csv.DictReader(stream) if matches(r)]
onset = sorted({date.fromisoformat(r["onset"]) for r in records})[2]
start = onset - timedelta(days=H)
with (SOURCE / "notification_trace.csv").open() as stream:
    eligible = sorted(
        (date.fromisoformat(r["issue_date"]) - start).days
        for r in csv.DictReader(stream)
        if matches(r) and r["policy"] == "daily" and r["retrospective_preventive"] == "True"
        and float(r["latest_input_level"]) <= float(r["threshold"])
        and start <= date.fromisoformat(r["issue_date"]) <= onset - timedelta(days=K)
    )
timely = {}
for r in records:
    if r["onset"] == onset.isoformat():
        dates = [date.fromisoformat(t) for t in r["warning_dates"].split("|") if t]
        timely[r["policy"]] = sorted((t - start).days for t in dates if (t - start).days in eligible)
daily, spaced = timely["daily"], timely["cooldown7"]
assert len(eligible) == 9 and len(daily) == 4 and spaced == daily[:1]
issue = daily[0]
text = [r"% E3 under P1, LSTM C, seed 11.", r"\begingroup", tex_colors(),
        r"\begin{tikzpicture}[x=6.25mm,y=1mm,>=latex,font=\footnotesize,text=ink,draw=ink]",
        r"\path[use as bounding box](-5.5,-4) rectangle (20.5,48);",
        r"\draw[->](-.5,25)--(19.8,25);",
        r"\foreach \x in {0,...,19}{\draw (\x,24.3)--(\x,25.7);}",
        rf"\draw[ink,line width=.55pt] ({H},0)--({H},42);",
        rf"\draw[ink,densely dashed,thin] ({H-K},0)--({H-K},34);",
        rf"\draw[ink,thin] ({issue},0)--({issue},34);"]
for x, label, name in [(0, "s-H", "First issue"), (issue, "t", "Issue"),
                       (H-K, "s-k", "Deadline"), (H, "s", "Onset")]:
    text += [rf"\node[fill=paper,inner sep=1pt] at ({x},28.4){{$ {label} $}};",
             rf"\node[fill=paper,inner sep=1pt] at ({x},32.6){{{name}}};"]
text.extend([
    rf"\fill[water,rounded corners=.7mm]({issue+.65},36)rectangle({issue+H+.35},42.5);",
    rf"\draw[ink,thick,|-|] ({issue+1},36)--({issue+H},36);",
    rf"\node at ({issue+(H+1)/2},39.2){{Forecast window on day $t$}};",
    rf"\node at ({issue+1},45){{$t+1$}}; \node at ({issue+H},45){{$t+H$}};",
    r"\foreach \y/\lab in {18/{Days before onset},12.5/{Eligible dates $J_s(7)$},7/{Daily $D_s(7)$},1.5/{CD-7 $D_s(7)$}}{\node[anchor=east] at (-.65,\y){\lab};}",
    rf"\foreach \x in {{0,...,{H}}}{{\node at (\x,18){{\pgfmathparse{{int({H}-\x)}}\pgfmathresult}};}}"])
for x in eligible:
    text.append(rf"\draw[ink,fill=paper,line width=.55pt]({x},12.5)circle[radius=.88mm];")
for positions, y, linestyle, note in [(daily, 7, POLICY_LINES["Daily"], "Four timely sends"),
                                        (spaced, 1.5, POLICY_LINES["CD-7"], "First send kept")]:
    # The leader carries the policy pattern and the sends carry the LSTM C colour.
    text += [rf"\draw[ink,{linestyle},->] (13.9,{y})--({positions[-1]+.36},{y});",
             rf"\node[anchor=west] at (15.25,{y}){{{note}}};"]
    for x in positions:
        text.extend([rf"\begin{{scope}}[shift={{({x},{y})}},x=1mm,y=1mm]",
                     model_symbol("LSTM C", 0, 0, 1.24), r"\end{scope}"])
text.extend([r"\end{tikzpicture}", r"\endgroup"])
(ROOT / "figures" / "timeline.tex").write_text("\n".join(text) + "\n")
