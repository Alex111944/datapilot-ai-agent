import hashlib
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from engine import aggregate, load, profile, query, workbook

st.set_page_config(page_title="DataPilot · 分析工作台", page_icon="◈", layout="wide")
st.markdown("""<style>
.block-container{padding:2rem 3rem 3rem;max-width:1500px}
header[data-testid=stHeader]{background:transparent;height:1.5rem}
[data-testid=stAppDeployButton]{display:none}
[data-testid=stMain] [data-testid=stVerticalBlock]{gap:.8rem}
[data-testid=stMain] [data-testid=stForm]{background:#fff;border-radius:16px;padding:16px 20px}
[data-testid=stMain] [data-testid=stMetric]{border-top:3px solid #7fc2b4}
[data-testid=stMain] [data-testid=stColumn]:nth-child(2) [data-testid=stMetric]{border-top-color:#137f75}
[data-testid=stMain] [data-testid=stColumn]:nth-child(3) [data-testid=stMetric]{border-top-color:#e1b269}
[data-testid=stMain] [data-testid=stColumn]:nth-child(4) [data-testid=stMetric]{border-top-color:#db8b6d}
[data-testid=stMain] [data-testid=stBaseButton-secondary]{border-color:#c4d8d7;background:white;border-radius:11px}
[data-testid=stMain] [data-testid=stBaseButton-secondary]:hover{background:#e1f3ef}
.flag{float:right;border-radius:18px;background:#dceee9;color:#137366;font:600 13px sans-serif;letter-spacing:0;padding:7px 14px}
[data-testid=stSidebar]{background:#102e38;min-width:264px;max-width:290px}
[data-testid=stSidebar] :is(h2,p,small,label){color:#e1f2f1}
[data-testid=stSidebar] [data-testid=stFileUploaderDropzone]{background:#244550}
[data-testid=stFileUploaderDropzone] span,[data-testid=stSidebar] [data-testid=stCaptionContainer] p,[data-testid=stFileUploaderFileName]{color:#d6eeee!important}
[data-testid=stMain] h1{font-size:2rem;padding-top:0}
[data-testid=stMain] h3{font-size:1.22rem}
[data-testid=stMainBlockContainer]{padding-top:3rem}
[data-testid=stSidebar] button p{color:#183d44}
[data-testid=stMetric]{background:white;padding:15px 20px;border-radius:14px;border:1px solid #e0e8ea}
[data-testid=stMetricValue]{font-size:1.65rem;font-weight:650;letter-spacing:-.7px}
[data-testid=stMetricLabel] p{color:#57747a}
[data-testid=stVerticalBlockBorderWrapper]{border-radius:15px}
h1{font-size:1.8rem;letter-spacing:-.5px;padding:0 0 .35rem}h3{font-size:1.08rem}
.brand{font:700 25px Arial;color:white;margin-bottom:18px}.brand b{color:#67dcc8;margin-right:10px}
.tag{color:#00796c;font:700 12px Arial;letter-spacing:1.6px;margin-bottom:10px}
[data-baseweb=tab-list]{gap:24px}button[data-baseweb=tab] p{font-size:15px}
@media(max-width:740px){.block-container{padding:3rem 1rem}}
</style>""",unsafe_allow_html=True)


def csv_bytes(frame):
    return frame.to_csv(index=False).encode("utf-8-sig")


def display(frame):
    st.dataframe(frame, use_container_width=True, hide_index=True)


def chart(table, kind, label, key=None):
    x, y = table["分组"].tolist(), table["结果"].tolist()
    fig = go.Figure()
    if kind == "折线图":
        fig.add_scatter(x=x, y=y, mode="lines+markers", line=dict(color="#008c80",width=3),
                        fill="tozeroy", fillcolor="rgba(0,140,128,.10)", marker_size=6)
    elif max(map(lambda v:len(str(v)),x),default=0)>17 and len(x)<=12:
        fig.add_bar(y=[f"{i+1}  {str(v)[:23]}" for i,v in enumerate(x)],x=y,customdata=x,
                    orientation="h",marker_color=["#087c70"]+["#69b8ad"]*(len(x)-1),
                    hovertemplate="%{customdata}<br>%{x:,.2f}<extra></extra>")
        fig.update_layout(height=max(275,32*len(x)),margin=dict(l=0,r=22,t=5,b=10),
                          paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",
                          xaxis_title=label,yaxis_autorange="reversed")
        st.plotly_chart(fig,use_container_width=True,theme=None,key=key,config={"displaylogo":False})
        return
    else:
        fig.add_bar(x=x, y=y, marker_color=["#ea835e" if v<0 else "#13887e" for v in y])
    fig.update_traces(hovertemplate="%{x}<br>%{y:,.2f}<extra></extra>")
    fig.update_layout(height=310, margin=dict(l=4,r=10,t=15,b=12), template="plotly_white",
                      font=dict(color="#42646a"), paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", yaxis_title=label)
    fig.update_xaxes(type="category", nticks=9, tickangle=-15, showgrid=False)
    fig.update_yaxes(gridcolor="#dce6ea", tickformat=",.2~f")
    st.plotly_chart(fig, use_container_width=True, theme=None, key=key, config={"displaylogo":False})


with st.sidebar:
    st.markdown('<div class="brand"><b>◈</b>DataPilot</div>',unsafe_allow_html=True)
    st.markdown("**数据源**")
    upload = st.file_uploader("上传本地文件",type=["csv","xlsx","xls"])
    demo = upload is None
    if demo:
        raw = (Path(__file__).parent/"sample"/"retail.csv").read_bytes()
        name = "retail.csv"
        st.markdown("**正在使用 · 英国电商样例**")
        st.caption("UCI Online Retail · 2010 年 12 月")
    else:
        raw, name = upload.getvalue(), upload.name
    sheet = 0
    try:
        if name.lower().endswith((".xlsx",".xls")):
            with workbook(raw) as book:
                sheet = st.selectbox("工作表",book.sheet_names)
        key = hashlib.sha256(raw).hexdigest()+str(sheet)+name
        if st.session_state.get("source") != key:
            frame = load(raw,name,sheet)
            st.session_state.frame = frame
            st.session_state.summary = profile(frame)
            st.session_state.source = key
            for k in ("sql","result","dim","metric","op","kind","limit","sort","filter","filter_values"):
                st.session_state.pop(k,None)
    except Exception as exc:
        st.error("读取失败，请检查表头、格式和文件内容。"+str(exc)[:180])
        st.stop()
    df = st.session_state.frame
    st.divider()
    st.markdown("**分析范围**")
    options = [x for x in df if 1 < df[x].nunique() <= 100]
    col = st.selectbox("筛选字段", [None]+options,format_func=lambda x:x or "全部记录",key="filter")
    if col:
        chosen = st.multiselect("保留以下值（空选为全部）",df[col].dropna().unique().tolist(),key="filter_values")
        if chosen:
            df = df[df[col].isin(chosen)]
    st.caption(f"已选 {len(df):,} / {len(st.session_state.frame):,} 行")
    st.divider()
    st.caption("本地计算 · DuckDB + Pandas")
    st.caption("仅在提交智能分析问题时调用 Codex。")
    with st.expander("使用帮助"):
        st.write("上传 CSV 或 Excel 后可选工作表、筛选范围。移除上传文件即可恢复样例。")
        st.write("单次规划适合简单统计，多步分析可引用实际查询结果。手动查询的表名为 data。")

st.markdown('<div class="tag">DATAPILOT　 /　 ANALYTICS <span class="flag">●　'+("公开样例" if demo else "本地文件")+'</span></div>',unsafe_allow_html=True)
st.title("零售交易分析" if demo else "数据分析工作台")
if demo:
    st.caption("2010 年 12 月　·　金额单位为英镑　·　净额为数量 × 单价，含负数交易，保留原始重复记录")
else:
    st.text(name + ("  /  "+str(sheet) if sheet else ""))
info, stats = st.session_state.summary if len(df)==len(st.session_state.frame) else profile(df)
dups = df.duplicated()
missing = int(df.isna().sum().sum())
a,b,c,d = st.columns(4)
a.metric("交易明细" if demo else "记录数",f"{len(df):,}")
b.metric("销售净额" if demo else "字段数",f"£{df['净额'].sum():,.2f}" if demo else len(df.columns))
c.metric("缺失单元格占比",f"{missing/df.size:.2%}")
d.metric("重复行 · 不含首条",f"{dups.sum():,}")
assistant, overview, preview, quality, sqltab, replaytab = st.tabs(["智能分析","图表分析","数据预览","数据质量","SQL 查询","评测回放"])
with replaytab:
    from replay import panel
    panel()
with assistant:
    from panel import render
    render(df,key,chart,demo)
with overview:
    nums = list(stats.index)
    dims = [x for x in df if x not in nums] + nums
    if demo:
        dims.remove("日期")
        dims.insert(0,"日期")
        nums.remove("净额")
        nums.insert(0,"净额")
    a,b,c,d = st.columns(4)
    dim = a.selectbox("分组字段",dims,key="dim")
    metric = b.selectbox("指标",nums or ["无数值列"],key="metric")
    op = c.selectbox("统计方式",["合计","均值","最大值","最小值","行数"] if nums else ["行数"],key="op")
    kind = d.selectbox("图表类型",["折线图","柱状图"] if demo else ["柱状图","折线图"],key="kind")
    a,b = st.columns([2,1])
    by_key = a.radio("排序",["按分组升序","按结果降序"],index=0 if demo else 1,horizontal=True,key="sort",label_visibility="collapsed")=="按分组升序"
    limit = b.select_slider("分组上限",[5,10,20,31,50],value=31 if demo else 10,key="limit")
    table = aggregate(df,dim,metric,op,limit,by_key)
    label = "行数" if op=="行数" else metric+" · "+op
    if table.empty:
        st.info("没有可用的数值，请切换指标或选择行数。")
    else:
        graph,side = st.columns([2.3,1])
        with graph:
            st.subheader(f"{dim} × {label}")
            chart(table,kind,label)
        with side:
            st.subheader("分组明细")
            display(table.rename(columns={"分组":dim,"结果":label}).head(8))
        st.caption(f"图中展示 {len(table)} 组，按分组升序时保留末尾 {limit} 组，按结果降序时保留前 {limit} 组。")
        st.download_button("导出图表数据",csv_bytes(table),"groups.csv","text/csv")
with preview:
    st.caption("最多预览 500 行，导出包含当前筛选范围内的全部记录。")
    display(df.head(500))
    st.download_button("导出筛选结果",csv_bytes(df),"filtered.csv","text/csv")
    if not stats.empty:
        st.subheader("数值统计")
        display(stats.reset_index(names="字段"))
with quality:
    st.subheader("字段完整度")
    display(info)
    st.caption("重复以当前表全部字段判断。离群候选按 1.5 倍四分位距标记，详见数据预览中的数值统计。不会自动删除记录。")
    issue = st.radio("查看问题行",["含缺失值","重复行"],horizontal=True)
    rows = df[df.isna().any(axis=1) if issue=="含缺失值" else dups]
    st.caption(f"{len(rows):,} 条，最多显示 200 条")
    display(rows.head(200))
with sqltab:
    st.caption("当前筛选结果注册为 data。仅支持单表 SELECT，最多展示 500 行。")
    default = 'SELECT "国家", ROUND(SUM("净额"), 2) AS "销售净额" FROM data GROUP BY "国家" ORDER BY 2 DESC' if demo else "SELECT * FROM data LIMIT 20"
    sql = st.text_area("DuckDB SQL",default,key="sql")
    if st.button("运行查询",type="primary"):
        try:
            result = query(df,sql)
            if len(result)>500:
                st.warning("仅展示前 500 行。")
            display(result.head(500))
            st.download_button("下载查询结果",csv_bytes(result.head(500)),"query.csv","text/csv")
        except Exception as exc:
            st.error(str(exc)[:400])
if demo:
    st.caption("数据来源 · [Chen, D. (2015). Online Retail, UCI](https://doi.org/10.24432/C5BW33) · CC BY 4.0 · 已截取月份、日期化并计算净额")
