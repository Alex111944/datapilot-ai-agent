"""Session-local chat and exports."""
import pandas as pd
import streamlit as st

from agent import analyze
from analysis_tools import advanced, memory
from exports import html_report


def report(r):
    lines = ["# DataPilot 分析报告",r["question"],r["scope"],""]
    if r.get("summary"):
        lines.extend(["## 模型解读",r["summary"]])
    if r.get("error"):
        lines.append("未完成："+r["error"])
    for t,o in zip(r["steps"],r["outputs"]):
        lines.extend(["## "+t["title"],o["text"]])
        if t["sql"]:
            lines += ["\n```sql",t["sql"],"```"]
        if o["table"] is not None:
            lines += ["\n```csv",o["table"].to_csv(index=False),"```"]
    return "\n\n".join(lines)


def render(df,source,chart,demo=False):
    context = (source,df.index.to_numpy().tobytes())
    if st.session_state.get("conversation") != context:
        st.session_state.conversation = context
        st.session_state.turns = []
        st.session_state.prompt_text = ""
    turns = st.session_state.turns
    left,right = st.columns([5,1])
    left.subheader("向数据提问")
    if right.button("清空对话"):
        turns.clear()
        st.session_state.prompt_text = ""
    native = st.radio("分析方式",["单次规划","多步分析"],horizontal=True,key="agent_mode",label_visibility="collapsed")=="多步分析"
    if native:
        st.info("多步分析允许 Codex 连续调用本地工具。每步最多回传前 8 行、6 列统计结果，包含分组标签，也会带上最近两轮结果预览。请仅用于可分享的数据。")
    else:
        st.caption("提交后使用 Codex 额度，发送问题、字段名与类型、最近两轮同模式的问题及计划。切换数据范围会清空对话。")
    if not turns:
        samples = ["按销售净额列出前五个国家，画柱状图","按日期分析净额趋势","检查缺失值和重复记录"] if "净额" in df else [
            "统计总行数","检查缺失值和重复记录","按第一列分组统计行数，列出前十"]
        if native and {"国家","商品名称","净额","数量"}<=set(df.columns):
            samples[0]="先找净额最高的国家，再画该国销量前五商品柱状图"
        for c,s in zip(st.columns(3),samples):
            if c.button(s,use_container_width=True):
                st.session_state.prompt_text = s
    with st.form("analysis"):
        q = st.text_input("分析需求",placeholder="例如：列出销售净额最高的五个国家",key="prompt_text",max_chars=500)
        a,b = st.columns([3,1])
        retry = a.checkbox("工具报错后允许一次修正" if native else "查询报错时允许额外调用一次 Codex 修正",value=native)
        go = b.form_submit_button("开始分析",type="primary",use_container_width=True)
    if go and q.strip():
        history = [memory(t,native) for t in turns if not t["error"] and (native or not t.get("mode"))][-2:]
        try:
            with st.spinner("正在分析，请勿重复提交。多步任务可能需要约两分钟。"):
                r = (advanced if native else analyze)(df,q.strip(),history,retry=retry)
            r.pop("history",None)
            name=st.session_state.get("filter")
            vals=st.session_state.get("filter_values") if name else None
            scope = str(name)+" = "+", ".join(map(str,vals)) if vals else "全表"
            r["scope"] = f"筛选范围 {scope} · {len(df):,} 行"
            turns.append(r)
            del turns[:-6]
        except Exception as exc:
            st.error("分析失败。"+str(exc)[:280])
    if not turns and demo:
        st.subheader("每日销售净额")
        st.caption("当前筛选范围 · 本地计算 · 仅展示有交易记录的日期")
        daily=df.groupby("日期",as_index=False)["净额"].sum()
        daily.columns=["分组","结果"]
        chart(daily,"折线图","净额（英镑）","local_trend")
    for i,r in enumerate(reversed(turns)):
        with st.container(border=True):
            st.text(r["question"])
            st.caption(r["scope"]+(f" · 原生工具请求 {len(r['trace'])} 次" if r.get("mode") else f" · 单次规划 · 模型调用 {r['attempts']} 次"))
            if r.get("summary"):
                st.caption("模型解读 · 请对照结果核验")
                st.text(r["summary"])
            if r["error"]:
                st.warning(r["error"])
            for j,(step,out) in enumerate(zip(r["steps"],r["outputs"])):
                if step["tool"]!="clarify":
                    st.subheader(step["title"])
                st.text(out["text"])
                if step["tool"]=="clarify" and len(r["steps"])>1:
                    st.info("后一步需要前一步的具体结果时，可切到多步分析并重新提交原问题。")
                table = out["table"]
                if table is None:
                    continue
                show = (step["chart"]!="none" and
                        len(table)>1 and table.shape[1]>=2 and pd.api.types.is_numeric_dtype(table.iloc[:,1]))
                if show:
                    view = table.iloc[:50,:2].copy()
                    view.columns = ["分组","结果"]
                    view["分组"] = view["分组"].astype(str)
                    chart(view,"折线图" if step["chart"]=="line" else "柱状图",str(table.columns[1]),f"answer{i}-{j}")
                    if len(table)>50:
                        st.caption("图表仅展示前 50 行。")
                st.dataframe(table,hide_index=True,use_container_width=True)
            with st.expander("执行记录与 SQL"):
                st.text("\n".join(r["trace"]))
                for t in r["steps"]:
                    if t["sql"]:
                        st.code(t["sql"],language="sql")
            if r["outputs"]:
                a,b=st.columns(2)
                a.download_button("下载图文报告",html_report(r),"DataPilot.html","text/html",key=f"html{i}")
                b.download_button("下载 Markdown",report(r),"DataPilot.md","text/markdown",key=f"report{i}")
