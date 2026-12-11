"""Colors, symbols and notification policy strokes used in the figures."""
from math import cos, pi, sin

INK = "#1A1A1A"
RIVER = "#2F5D84"
WATER = "#E6EDF3"
WHITE = "#FFFFFF"

COLORS = {
    "ink": INK, "river": RIVER, "water": WATER, "paper": WHITE,
    "ridgeU": "#1F4E79", "ridgeP": "#4F7FB0",
    "lstmC": "#A86A00", "lstmN": "#C08A2E",
    "tfUni": "#914646", "tfCov": "#C0716B",
    "persistence": "#3A3A3A", "climatology": "#8C8C8C",
}
MODEL_INKS = {
    "Ridge U": "ridgeU", "Ridge P": "ridgeP", "LSTM C": "lstmC",
    "LSTM N": "lstmN", "TF2.5 U": "tfUni", "TF3 U": "tfUni",
    "TF2.5 XReg": "tfCov", "TF3 P": "tfCov",
    "Persistence": "persistence", "Climatology": "climatology",
}
MODEL_COLORS = {name: COLORS[ink] for name, ink in MODEL_INKS.items()}
# Each symbol is (shape, solid fill). Circle and upward triangle identify
# the two TimesFM generations. Within each pair, the fill identifies inputs.
MODEL_MARKERS = {
    "Ridge U": ("pentagon", True), "Ridge P": ("pentagon", False),
    "LSTM C": ("triangle-down", True), "LSTM N": ("triangle-down", False),
    "TF2.5 U": ("circle", True), "TF2.5 XReg": ("circle", False),
    "TF3 U": ("triangle-up", True), "TF3 P": ("triangle-up", False),
    "Persistence": ("square", True), "Climatology": ("diamond", False),
}
POLICY_LINES = {
    "Daily": "solid", "CD-7": "dash pattern=on 3.2pt off 2pt",
    "CD-3": "densely dotted",
    "Confirm-2": "dash pattern=on 3.6pt off 1.5pt on .65pt off 1.5pt",
}


def tex_colors():
    return "\n".join((r"\definecolor{%s}{HTML}{%s}" % (name, value[1:])) + "%"
                     for name, value in COLORS.items())


def model_symbol(name, x, y, radius=.68):
    """Return one TikZ symbol in millimetres for a millimetre coordinate system."""
    shape, solid = MODEL_MARKERS[name]
    ink = MODEL_INKS[name]
    style = f"draw={ink},fill={ink if solid else 'paper'},line width=.62pt,solid"
    if shape == "circle":
        return r"\draw[%s] (%.4f,%.4f) circle[radius=%.3fmm];" % (style, x, y, radius)
    sides, start = {
        "square": (4, pi/4), "diamond": (4, pi/2), "pentagon": (5, pi/2),
        "triangle-down": (3, -pi/2), "triangle-up": (3, pi/2),
    }[shape]
    points = [(x+radius*cos(start+2*pi*n/sides), y+radius*sin(start+2*pi*n/sides)) for n in range(sides)]
    return r"\draw[%s] " % style + "--".join("(%.4f,%.4f)" % p for p in points) + "--cycle;"
