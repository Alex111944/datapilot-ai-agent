"""In-memory data preparation and query layer for a single-user dashboard."""
import io
import re
import threading
from pathlib import Path
from zipfile import ZipFile

import duckdb
import pandas as pd
import sqlglot
from sqlglot import exp

MAX_ROWS = 100_000
MAX_CELLS = 2_000_000


def workbook(raw):
    if raw.startswith(b"PK"):
        with ZipFile(io.BytesIO(raw)) as z:
            if sum(x.file_size for x in z.infolist()) > 100_000_000:
                raise ValueError("工作簿解压后超过 100 MB，请拆分文件。")
    return pd.ExcelFile(io.BytesIO(raw))


def load(raw, name, sheet=0):
    if len(raw) > 20 * 1024**2:
        raise ValueError("请上传不超过 20 MB 的文件。")
    ext = Path(name).suffix.lower()
    opts = dict(nrows=MAX_ROWS+1, keep_default_na=False, na_values=[""])
    if ext == ".csv":
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("gb18030")
        import csv
        try:
            sep = csv.Sniffer().sniff(text[:8192], delimiters=",;\t").delimiter
        except csv.Error:
            sep = ","
        headers = pd.read_csv(io.StringIO(text), sep=sep, nrows=0).columns
        types = {c:"string" for c in headers if re.search(r"编号|编码|号码|邮编|发票号|订单号|id$|code$",c,re.I)}
        df = pd.read_csv(io.StringIO(text), sep=sep, dtype=types, **opts)
    elif ext in (".xlsx", ".xls"):
        with workbook(raw) as book:
            df = book.parse(sheet, **opts)
    else:
        raise ValueError("仅支持 CSV、XLS 和 XLSX。")
    if df.empty:
        raise ValueError("没有可分析的数据行。")
    if len(df) > MAX_ROWS or df.size > MAX_CELLS or len(df.columns)>300:
        raise ValueError("单表上限为 10 万行、300 列、200 万个单元格。请先拆分。")
    df.columns = [str(x).strip() for x in df.columns]
    if len(set(c.casefold() for c in df.columns)) != len(df.columns) or "" in df.columns:
        raise ValueError("请检查空白列名和重复列名。")
    for col in df.select_dtypes(include="object"):
        df[col] = df[col].astype("string").replace(r"^\s*$", pd.NA, regex=True)
    return df


def profile(df):
    missing = df.isna().sum()
    numeric = df.select_dtypes(include="number")
    info = pd.DataFrame({"字段":df.columns, "类型":df.dtypes.astype(str).values,
                         "非空唯一值":df.nunique().values, "缺失数":missing.values,
                         "缺失率 (%)":(100*missing/len(df)).round(2).values})
    if numeric.empty:
        return info, pd.DataFrame()
    stats = numeric.describe().T
    width = 1.5*(stats["75%"]-stats["25%"])
    flags = numeric.lt(stats["25%"]-width) | numeric.gt(stats["75%"]+width)
    stats.columns = ["有效数","均值","标准差","最小值","下四分位","中位数","上四分位","最大值"]
    stats["离群候选数"] = flags.sum()
    return info, stats.round(3)


def aggregate(df, dim, metric, op, limit, chronological=False):
    group = df.groupby(dim, dropna=False)
    if op == "行数":
        values = group.size()
    elif op == "合计":
        values = group[metric].sum(min_count=1)
    else:
        values = group[metric].agg({"均值":"mean","最大值":"max","最小值":"min"}[op])
    values = values.dropna()
    if chronological:
        values = values.sort_index().tail(limit)
    else:
        values = values.nlargest(limit)
    return pd.DataFrame({"分组":values.index.astype("string").fillna("（缺失）"),
                         "结果":values.to_numpy()})


def query(df, sql):
    """Allow one select on the registered frame. Not a public SQL sandbox."""
    if not sql.strip() or len(sql)>4000:
        raise ValueError("请输入 1 到 4000 字的查询。")
    trees = sqlglot.parse(sql, read="duckdb")
    if len(trees)!=1 or not isinstance(trees[0], exp.Select):
        raise ValueError("仅接受单条 SELECT。")
    tree = trees[0]
    allowed = set("""Select Column Alias Limit From Where Group Order Ordered Identifier
        Literal Table TableAlias Star Distinct Having And Or Not Is Null Boolean In Between
        EQ NEQ GT GTE LT LTE Like ILike Sum Count Avg Min Max Median Stddev StddevPop
        Round Abs Add Sub Mul Div Mod Neg Paren Case If Nullif Coalesce Cast TryCast
        DataType DateTrunc TimestampTrunc Year Month Day Extract Var Lower Upper""".split())
    if any(type(node).__name__ not in allowed for node in tree.walk()):
        raise ValueError("仅支持基础查询、筛选和统计函数。")
    tables = list(tree.find_all(exp.Table))
    if (len(tables)!=1 or tables[0].name.lower()!="data"
            or not isinstance(tables[0].this, exp.Identifier)
            or tables[0].db or tables[0].catalog or tree.find(exp.Join, exp.Into, exp.Subquery)):
        raise ValueError("仅允许从 data 单表查询。")
    if tree.find(exp.Anonymous, exp.Unnest):
        raise ValueError("不支持该函数，请使用基础统计函数。")
    with duckdb.connect(config={"enable_external_access":"false","threads":"2",
                                "memory_limit":"384MB","allow_unsigned_extensions":"false"}) as db:
        # DuckDB's direct pandas string scan can turn pd.NA into a literal.
        import pyarrow as pa
        db.register("data",pa.Table.from_pandas(df,preserve_index=False))
        timer = threading.Timer(6, db.interrupt)
        timer.start()
        try:
            return db.execute("SELECT * FROM ("+tree.sql(dialect="duckdb")+") AS result LIMIT 501").df()
        finally:
            timer.cancel()
            timer.join()
