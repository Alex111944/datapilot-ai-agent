import unittest
from benchmark import match,cases,rows,query
from replay import sample,bundle,audit


class EvaluationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df=sample()

    def test_string_nulls(self):
        result=query(self.df,"SELECT COUNT(*) FROM data WHERE 客户编号 IS NULL")
        self.assertEqual(result.iloc[0,0],15631)
        self.assertEqual(result.iloc[0,0],self.df.客户编号.isna().sum())

    def test_reference(self):
        suite,_=bundle()
        self.assertEqual(len(suite),36)
        self.assertEqual(cases(self.df),suite)
        for key,case in suite.items():
            with self.subTest(case=key):
                self.assertTrue(match(rows(query(self.df,case["reference_sql"])),case["expected"]))

    def test_replay(self):
        suite,records=bundle()
        self.assertEqual(len(records),11)
        for entry in records:
            tables,checks=audit(self.df,suite[entry["id"]],entry)
            if entry["executed"]:
                self.assertTrue(match(rows(tables[-1]),entry["observed"]))
                self.assertEqual(checks[-1],entry["correct"])

    def test_scoring(self):
        self.assertFalse(match([[2],[1]],[[1],[2]]))
        self.assertFalse(match([[1]],[[1,2]]))
        self.assertTrue(match([[4.001]],[[4]]))
        self.assertFalse(match([[4.1]],[[4]]))

    def test_injected_errors(self):
        _,records=bundle()
        for entry in records:
            if entry["mode"]=="repair":
                with self.assertRaises(Exception):
                    query(self.df,entry["injected"])
