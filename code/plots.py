"""Redraw manuscript figures or a subset by article number."""
from chart_style import *
def figures(ids):
    from schematic import workflow,pooled
    from reader_panels import ambiguity,extraction
    from risk_panels import budgets,ranking
    from review_panels import limits,funds
    functions=[workflow,ambiguity,budgets,pooled,limits,extraction,ranking,funds]
    for n in ids:
        if n<1 or n>len(functions): raise ValueError(n)
        functions[n-1]()
if __name__=='__main__':figures(list(map(int,sys.argv[1:]))or list(range(1,9)))
