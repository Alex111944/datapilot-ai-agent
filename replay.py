"""Offline audit of bundled runs. Recomputes actual SQL against the public sample."""
import json
from statistics import median
import pandas as pd
from benchmark import ROOT, cases, load, match, query, rows

LABELS={"plan":"单次规划","native":"多步分析","repair":"受控纠错"}


def bundle():
    folder=ROOT/"evaluation"
    suite=json.loads((folder/"cases.json").read_text(encoding="utf8"))
    records=[json.loads(x) for x in (folder/"live.jsonl").read_text(encoding="utf8").splitlines()]
    return suite,records


def sample():
    return load((ROOT/"sample/retail.csv").read_bytes(),"retail.csv")


def audit(df,case,entry):
    tables=[query(df,sql) for sql in entry["queries"]]
    return tables,[match(rows(t),case["expected"]) for t in tables]


def summarize(records):
    groups=[]
    for mode,label in LABELS.items():
        group=[r for r in records if r["mode"]==mode]
        if group:
            groups.append({"策略":label,"题次":len(group),"产出结果":sum(r["executed"] for r in group),
                           "末表匹配":sum(r["correct"] for r in group),
                           "耗时中位数 (秒)":round(median(r["seconds"] for r in group),2)})
    return pd.DataFrame(groups)


def panel():
    import streamlit as st
    suite,records=bundle()
    st.subheader("离线复盘")
    st.caption("固定使用完整公开样例，不读取上传文件或当前筛选。以下是留存记录，重跑 SQL 不会调用模型。")
    st.dataframe(summarize(records),use_container_width=True,hide_index=True)
    st.caption("前两组为相同四题，第三组由人工注入三条错误 SQL。末表匹配要求最后一张查询表与参考值按行列顺序一致。")
    ids=list(dict.fromkeys(r["id"] for r in records))
    key=st.selectbox("选择问题",ids,index=ids.index("T04"),format_func=lambda k:k+"　"+suite[k]["question"])
    selected=[r for r in records if r["id"]==key]
    rerun=st.button("在公开样例上重新执行 SQL",type="primary")
    if rerun:
        df=sample()
    for entry in selected:
        with st.container(border=True):
            st.subheader(LABELS[entry["mode"]]+"　·　"+("末表匹配" if entry["correct"] else "末表未匹配"))
            st.caption(f"原始耗时 {entry['seconds']:.2f} 秒")
            if entry.get("injected"):
                st.text("注入的错误语句")
                st.code(entry["injected"],language="sql")
            with st.expander("原始执行记录"):
                st.text("\n".join(entry["trace"]))
            if rerun:
                tables,checks=audit(df,suite[key],entry)
            for i,sql in enumerate(entry["queries"]):
                st.code(sql,language="sql")
                if rerun:
                    st.caption("此表与参考结果一致" if checks[i] else "此表与目标结果不同")
                    st.dataframe(tables[i],hide_index=True,use_container_width=True)
    with st.expander("查看参考结果与计算方式"):
        st.code(suite[key]["reference_sql"],language="sql")
        st.dataframe(pd.DataFrame(suite[key]["expected"]),hide_index=True,use_container_width=True)


if __name__=="__main__":
    suite,records=bundle()
    df=sample()
    assert cases(df)==suite
    print(summarize(records).to_string(index=False))
    for r in records:
        tables,checks=audit(df,suite[r["id"]],r)
        print(r["mode"],r["id"],checks,r["seconds"])
        if tables:
            assert match(rows(tables[-1]),r["observed"])
            assert checks[-1]==r["correct"]
