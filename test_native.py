import json
import unittest
import pandas as pd
from analysis_tools import advanced, memory, preview
from exports import html_report


class ToolTests(unittest.TestCase):
    def setUp(self):
        self.df = pd.DataFrame({"地区":["上海","深圳","深圳"],"销量":[4,2,6]})
        self.compare=dict(dimension="地区",metric="销量",operation="SUM")

    def test_dependent(self):
        def runner(prompt,specs,call):
            ok,text=call("compare_groups",self.compare)
            self.assertTrue(ok,text)
            name=json.loads(text)["rows"][0][0]
            sql=f"""SELECT SUM("销量") FROM data WHERE "地区"='{name}'"""
            self.assertTrue(call("query_data",dict(title="冠军",sql=sql))[0])
            self.assertEqual(name,"深圳")
            self.assertTrue(call("visualize_data",dict(step=1,kind="bar"))[0])
            self.assertTrue(call("generate_report",dict(summary="深圳最高"))[0])
        r=advanced(self.df,"分析",runner=runner)
        self.assertEqual(r["outputs"][1]["table"].iloc[0,0],8)
        self.assertIn("深圳",str(memory(r,True)["results"]))
        self.assertNotIn("results",memory(r,False))
        r["scope"]="测试"
        self.assertIn("<svg",html_report(r))

    def test_stats(self):
        def runner(prompt,specs,call):
            for tool in ("quality","describe_data","detect_outliers"):
                self.assertTrue(call(tool,{})[0])
        r=advanced(self.df,"检查",runner=runner)
        self.assertEqual(len(r["outputs"]),3)
        self.assertEqual(r["outputs"][-1]["table"].iloc[0,1],0)

    def test_correct(self):
        def runner(prompt,specs,call):
            self.assertFalse(call("query_data",dict(title="错误",sql="SELECT SUM(bad) FROM data"))[0])
            self.assertTrue(call("query_data",dict(title="合计",sql="SELECT SUM(销量) FROM data"))[0])
        r=advanced(self.df,"修正",runner=runner)
        self.assertFalse(r["error"])
        self.assertEqual(r["failures"],1)

    def test_no_retry(self):
        def runner(prompt,specs,call):
            self.assertFalse(call("query_data",dict(title="明细",sql="SELECT * FROM data"))[0])
            call("quality",{})
        with self.assertRaises(RuntimeError):
            advanced(self.df,"失败",retry=False,runner=runner)

    def test_preview(self):
        rows=preview(pd.DataFrame([["a"*100]*10]*12))
        self.assertEqual((len(rows),len(rows[0]),len(rows[0][0])),(8,6,90))

    def test_escape(self):
        def runner(prompt,specs,call):
            call("compare_groups",self.compare)
            return "<script>bad()</script>"
        r=advanced(self.df,"<script>x</script>",runner=runner)
        r["scope"]="test"
        self.assertNotIn("<script>",html_report(r))
