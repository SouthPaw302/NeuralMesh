"""Finite pure computational workers with explicit contracts."""
import math,statistics
def numeric(p,key,maxn=10000):
    if not isinstance(p,dict) or set(p)!={key}:raise ValueError("invalid fields")
    v=p[key]
    if not isinstance(v,list) or not 1<=len(v)<=maxn or any(type(x) not in (int,float) or not math.isfinite(x) or abs(x)>1e12 for x in v):raise ValueError("invalid numeric values")
    return v
def descriptive(p):
    v=numeric(p,"values")
    return {"mean":statistics.mean(v),"median":statistics.median(v),"population_variance":statistics.pvariance(v),"count":len(v)}
def dot_product(p):
    if not isinstance(p,dict) or set(p)!={"left","right"}:raise ValueError("invalid fields")
    a=numeric({"v":p["left"]},"v");b=numeric({"v":p["right"]},"v")
    if len(a)!=len(b):raise ValueError("dimension mismatch")
    return {"dot":math.fsum(x*y for x,y in zip(a,b))}
def temperature(p):
    if not isinstance(p,dict) or set(p)!={"celsius"}:raise ValueError("invalid fields")
    v=p["celsius"]
    if type(v) not in (int,float) or not math.isfinite(v) or not -273.15<=v<=1e6:raise ValueError("invalid temperature")
    return {"fahrenheit":v*9/5+32,"kelvin":v+273.15}
def threshold(p):
    if not isinstance(p,dict) or set(p)!={"value","limit"}:raise ValueError("invalid fields")
    a,b=numeric({"v":[p["value"],p["limit"]]},"v")
    return {"passed":a>=b,"difference":a-b}
WORKERS={"descriptive":descriptive,"dot_product":dot_product,"temperature":temperature,"threshold":threshold}
