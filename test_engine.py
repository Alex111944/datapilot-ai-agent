import io
import unittest
import pandas as pd
from pathlib import Path
from engine import aggregate, load, profile, query


class Analytics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df = load((Path(__file__).parent/"sample"/"retail.csv").read_bytes(),"retail.csv")

    def test_sample(self):
        self.assertEqual(len(self.df),42481)
        self.assertTrue((self.df["数量"]<0).any())
        self.assertTrue(self.df["客户编号"].isna().any())

    def test_sql_matches_pandas(self):
        result=query(self.df,'SELECT "国家", sum("净额") AS total FROM data GROUP BY "国家"')
        expected=self.df.groupby("国家")["净额"].sum()
        for country, total in result.itertuples(index=False):
            self.assertAlmostEqual(expected[country],total,places=5)
        self.assertEqual(len(result),len(expected))

    def test_blocked(self):
        for sql in ["DROP TABLE data","SELECT * FROM data; SELECT 1",
                    "SELECT * FROM read_csv('x.csv')","SELECT * FROM data JOIN data USING(a)"]:
            with self.subTest(sql=sql),self.assertRaises(ValueError):
                query(self.df,sql)

    def test_bound(self):
        self.assertEqual(len(query(self.df,"select * from data")),501)

    def test_chinese_csv(self):
        data=load("地区,订单额\n北京,2\n北京,2\n上海,\n".encode("gb18030"),"a.csv")
        self.assertEqual(data.duplicated().sum(),1)
        info,stats=profile(data)
        self.assertEqual(info["缺失数"].sum(),1)
        self.assertEqual(stats.loc["订单额","均值"],2)
        self.assertEqual(aggregate(data,"地区","订单额","合计",10)["结果"].tolist(),[4])

    def test_excel(self):
        buf=io.BytesIO()
        with pd.ExcelWriter(buf,engine="openpyxl") as writer:
            pd.DataFrame({"名字":["first"]}).to_excel(writer,sheet_name="A",index=False)
            pd.DataFrame({"数量":[20]}).to_excel(writer,sheet_name="B",index=False)
        self.assertEqual(load(buf.getvalue(),"a.xlsx","B").iloc[0,0],20)

    def test_no_numbers(self):
        data=load(b"City\nParis\nLondon\nParis","x.csv")
        self.assertTrue(profile(data)[1].empty)
        self.assertEqual(aggregate(data,"City",None,"行数",1).iloc[0,1],2)

    def test_empty(self):
        with self.assertRaises(ValueError):
            load(b"empty\n","e.csv")


if __name__ == "__main__":
    unittest.main()
