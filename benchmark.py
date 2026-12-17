"""Run the public development suite. No model requests unless --live is passed."""
import argparse
import json
import math
import time
from pathlib import Path
import pandas as pd
from engine import load, query

ROOT = Path(__file__).resolve().parent
LIVE = ["T01","T02","T03","T04"]
BAD = {"T01":'SELECT SUM("销售净额") FROM data',
       "T02":'SELECT 国家, SUM(净额) FROM data ORDER BY 2 DESC LIMIT 5',
       "T03":'SELECT 日期, SUM(数量) FROM orders GROUP BY 日期 ORDER BY 日期'}


def rows(table):
    return json.loads(table.to_json(orient="values",double_precision=10))


def match(actual,expected):
    def equal(a,b):
        if isinstance(b,(float,int)) and isinstance(a,(float,int)):
            return math.isclose(a,b,rel_tol=0,abs_tol=.005001)
        return a==b
    return len(actual)==len(expected) and all(len(x)==len(y) and all(equal(a,b) for a,b in zip(x,y))
                                                for x,y in zip(actual,expected))


def cases(d):
    data={}
    def add(q,sql,expected):
        data[f"T{len(data)+1:02}"]=dict(question=q,reference_sql=sql,expected=expected)
    add("全部交易的净额合计是多少？只返回一列，保留两位小数。","SELECT ROUND(SUM(净额),2) FROM data",[[round(float(d.净额.sum()),2)]])
    add("按净额合计降序列出前五个国家，返回国家、净额合计两列，保留两位小数。",
        "SELECT 国家,ROUND(SUM(净额),2) FROM data GROUP BY 国家 ORDER BY 2 DESC LIMIT 5",
        rows(d.groupby("国家").净额.sum().nlargest(5).round(2).reset_index()))
    add("按日期升序统计每日数量之和，仅返回日期和数量之和，含负数，列出全部有记录的日期。",
        "SELECT 日期,SUM(数量) FROM data GROUP BY 日期 ORDER BY 日期",rows(d.groupby("日期").数量.sum().reset_index()))
    best=d.groupby("国家").净额.sum().idxmax()
    add("先按净额合计确定第一名国家，再只在这个国家按商品名称汇总数量。最终返回商品名称和数量之和两列，按数量降序取前三，含负数。",
        f"SELECT 商品名称,SUM(数量) FROM data WHERE 国家='{best}' GROUP BY 商品名称 ORDER BY 2 DESC LIMIT 3",
        rows(d[d.国家==best].groupby("商品名称").数量.sum().nlargest(3).reset_index()))
    for field in ["国家","商品名称","发票号","客户编号"]:
        add(f"{field}非空去重后有多少种？",f'SELECT COUNT(DISTINCT "{field}") FROM data',[[int(d[field].nunique())]])
        add(f"{field}为空的记录数？",f'SELECT COUNT(*) FROM data WHERE "{field}" IS NULL',[[int(d[field].isna().sum())]])
    for name in ["France","Germany","United Kingdom","EIRE","Spain","Japan"]:
        part=d[d.国家==name]
        where=f"FROM data WHERE 国家='{name}'"
        add(f"{name} 有多少行交易明细？","SELECT COUNT(*) "+where,[[len(part)]])
        add(f"{name} 的数量合计是多少？","SELECT SUM(数量) "+where,[[int(part.数量.sum())]])
        add(f"{name} 单行净额的平均值，保留两位小数。","SELECT ROUND(AVG(净额),2) "+where,[[round(float(part.净额.mean()),2)]])
        add(f"{name} 中数量为负的明细行数？","SELECT COUNT(*) "+where+" AND 数量<0",[[int((part.数量<0).sum())]])
    return data


def run_one(df,case,mode,bad=None):
    from agent import analyze
    from analysis_tools import advanced
    from model import call
    q=case["question"]
    start=time.monotonic()
    log=dict(mode=mode,executed=False,correct=False,queries=[],observed=[],trace=[])
    try:
        if mode=="native":
            r=advanced(df,q,retry=False)
        elif mode=="repair":
            log["injected"]=bad
            def inject(prompt,schema):
                if "修正提示" in prompt:
                    return call(prompt,schema)
                return {"steps":[dict(tool="query",title="受控故障",chart="none",sql=bad)]}
            r=analyze(df,q,invoke=inject,retry=True)
            assert r["attempts"]==2
        else:
            r=analyze(df,q,retry=False)
        log["queries"]=[s["sql"] for s in r["steps"] if s["sql"]]
        log["trace"]=r["trace"]
        if not r["error"]:
            tables=[o["table"] for s,o in zip(r["steps"],r["outputs"]) if s["sql"] and o["table"] is not None]
            if tables:
                log["executed"]=True
                log["observed"]=rows(tables[-1])
                log["correct"]=match(log["observed"],case["expected"])
    except Exception as exc:
        log["error"]=type(exc).__name__
    log["seconds"]=round(time.monotonic()-start,2)
    return log


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--live",action="store_true",help="使用 Codex 额度，最多 11 个会话")
    parser.add_argument("--out",type=Path,default=ROOT/"runs")
    args=parser.parse_args()
    df=load((ROOT/"sample/retail.csv").read_bytes(),"retail.csv")
    suite=cases(df)
    for key,case in suite.items():
        if not match(rows(query(df,case["reference_sql"])),case["expected"]):
            raise ValueError(key)
    print("Reference checks passed:",len(suite),flush=True)
    args.out.mkdir(exist_ok=True,parents=True)
    (args.out/"cases.json").write_text(json.dumps(suite,ensure_ascii=False,indent=2),encoding="utf8")
    if not args.live:
        return
    path=args.out/"live.jsonl"
    with path.open("x",encoding="utf8") as f:
        for mode,ids in [("plan",LIVE),("native",LIVE),("repair",BAD)]:
            for key in ids:
                entry=run_one(df,suite[key],mode,BAD.get(key))
                entry["id"]=key
                print(json.dumps(entry,ensure_ascii=False),file=f,flush=True)
                print(mode,key,entry["executed"],entry["correct"],entry["seconds"],entry.get("error",""),flush=True)


if __name__=="__main__":
    main()
