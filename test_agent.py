import unittest
import pandas as pd
from unittest.mock import Mock
from agent import analyze
from panel import report

def step(sql="",tool="query"):
    return dict(title="分组统计",sql=sql,chart="bar",tool=tool)

class AgentTest(unittest.TestCase):
    def setUp(self):
        self.df = pd.DataFrame({"地区":["上海","北京","北京"],"收入":[2,3,4]})
        self.good = step('SELECT 地区, SUM(收入) AS 合计 FROM data GROUP BY 地区 ORDER BY 2 DESC')

    def test_repair(self):
        mock = Mock(side_effect=[{"steps":[step("SELECT typo FROM data")]},{"steps":[self.good]}])
        r = analyze(self.df,"收入排行",invoke=mock)
        self.assertEqual(r["attempts"],2)
        self.assertEqual(r["outputs"][0]["table"].iloc[0,1],7)
        self.assertNotIn("北京",mock.call_args.args[0])
        r["scope"]="sample"
        self.assertIn("北京",report(r))

    def test_limit(self):
        mock = Mock(return_value={"steps":[step("DROP TABLE data")]})
        self.assertTrue(analyze(self.df,"test",invoke=mock)["error"])
        self.assertEqual(mock.call_count,2)
        self.assertEqual(analyze(self.df,"test",invoke=mock,retry=False)["attempts"],1)

    def test_multiple(self):
        mock = Mock(return_value={"steps":[self.good,step(tool="quality")]})
        r = analyze(self.df,"另外检查质量",[{"question":"上一个问题"}],invoke=mock)
        self.assertIn("上一个问题",mock.call_args.args[0])
        self.assertEqual(len(r["outputs"]),2)

    def test_clarify(self):
        r = analyze(self.df,"利润",invoke=lambda *_:{"steps":[step(tool="clarify")]})
        self.assertIsNone(r["outputs"][0]["table"])

    def test_block_reader(self):
        r = analyze(self.df,"test",invoke=lambda *_:{"steps":[step("SELECT * FROM read_csv('file.csv')")]})
        self.assertTrue(r["error"])
