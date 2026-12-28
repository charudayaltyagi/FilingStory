"""Run: python -m unittest discover -s tests -v (no third-party packages)."""
import json
import unittest
from pathlib import Path
from story import analyze, analyze_json

TODAY="2026-12-28"
SAMPLE=(Path(__file__).resolve().parents[1]/"assets/filings.json").read_text()
def run(obj):
    return analyze(json.dumps(obj),TODAY)
def filing(id="A1",form="Accounts",filed="2024-10-30",fy="2023-24",**fields):
    return {"id":id,"form":form,"filed":filed,"financial_year":fy,**fields}
def company(records):
    return {"company":"Example Private Limited","filings":records}

class FilingStoryTests(unittest.TestCase):
    def test_sample_counts_and_revision(self):
        m=analyze(SAMPLE,TODAY)
        self.assertEqual(len(m["records"]),19)
        self.assertEqual(m["unique_count"],18)
        self.assertEqual(len(m["years"]),9)
        self.assertEqual(sum(y["state"]=="Reported" for y in m["years"]),8)
        rows={y["label"]:y for y in m["years"]}
        self.assertEqual(rows["2020-21"]["state"],"Not reported")
        self.assertIsNone(rows["2020-21"]["revenue"])
        self.assertIsNone(rows["2021-22"]["revenue_yoy"])
        self.assertEqual(rows["2021-22"]["revenue"],41290000)
        self.assertEqual(rows["2021-22"]["profit"],2980000)
        self.assertEqual(rows["2021-22"]["refs"],[13])
        self.assertEqual(rows["2023-24"]["revenue"],891000)
        self.assertEqual(rows["2024-25"]["revenue"],112460000)
        self.assertEqual(rows["2024-25"]["profit"],10230000)
        self.assertAlmostEqual(rows["2024-25"]["revenue_yoy"],12521.7733,places=3)
        self.assertEqual(rows["2024-25"]["comparison_refs"],[17])
        self.assertTrue(rows["2023-24"]["warning"])
        self.assertTrue(m["records"][7]["duplicate"])
        self.assertTrue(m["records"][12]["superseded"])
        self.assertEqual(m["quality"],{"critical":1,"warning":10,"info":6})
        self.assertIsNone(m["company"]["cin"])
        self.assertIsNone(m["company"]["status"])
    def test_raw_input_unchanged(self):
        raw=json.loads(SAMPLE);m=analyze(SAMPLE,TODAY)
        self.assertEqual([r["raw"] for r in m["records"]],raw["filings"])
        self.assertEqual(m["records"][6]["date"],"2019-10-29")
        self.assertEqual(m["records"][6]["raw"]["filed"],"29/10/2019")
        self.assertEqual(m["metadata"]["note"],raw["note"])
    def test_empty_and_malformed(self):
        for t in ["","   ","{}",json.dumps(company([]))]:
            self.assertEqual(json.loads(analyze_json(t,TODAY))["state"],"empty")
        for t in ["{","[]",'{"company":"Example"}','{"filings":[]}', '{"company":"a","company":"b","filings":[]}', '{"company":"a","filings":[NaN]}']:
            self.assertEqual(json.loads(analyze_json(t,TODAY))["state"],"error")
    def test_sort_loan_contradiction(self):
        m=analyze(SAMPLE,TODAY)
        order=[m["records"][i]["date"] for group in m["timeline"] for i in group["refs"]]
        self.assertEqual(order,sorted(order))
        found=next(i for i in m["issues"] if i["title"]=="Possible loan chronology contradiction")
        self.assertEqual(set(found["refs"]),{8,14})
    def test_valid_number_strings(self):
        m=run(company([filing(unit="rupees",revenue="1,00,000",profit="-2,000")]))
        self.assertEqual(m["latest"]["revenue"],100000)
        self.assertEqual(m["latest"]["profit"],-2000)
        self.assertTrue(any(i["title"]=="Numeric string normalized" for i in m["issues"]))
    def test_unknown_units_and_invalid_number(self):
        m=run(company([filing(unit="thousands",revenue=10,profit=9)]))
        self.assertIsNone(m["latest"])
        self.assertTrue(any(i["title"]=="Unknown financial unit" for i in m["issues"]))
        m=run(company([filing(unit="lakhs",revenue="1,2",profit=None)]))
        self.assertIsNone(m["latest"])
        self.assertTrue(any(i["title"]=="Missing or invalid revenue" for i in m["issues"]))
    def test_future_invalid_and_preinc(self):
        rs=[filing("inc","Incorporation","2020-01-01",None,directors=["A"],capital_inr=1),
            filing("pre","Accounts","2019-10-20","2018-19",unit="rupees",revenue=1,profit=1),
            filing("bad","Accounts","2022-02-31","2021-22",unit="rupees",revenue=1,profit=1),
            filing("future","Accounts","2099-01-01","2026-27",unit="rupees",revenue=1,profit=1)]
        m=run(company(rs));titles={i["title"] for i in m["issues"]}
        self.assertTrue({"Filing before incorporation","Missing or invalid filing date","Future filing date"}<=titles)
        self.assertIsNone(m["latest"])
    def test_conflicts_not_guessed(self):
        records=[filing("same",unit="lakhs",revenue=1,profit=2),filing("same",unit="lakhs",revenue=2,profit=2)]
        m=run(company(records));self.assertIsNone(m["latest"])
        self.assertTrue(any(i["title"]=="Conflicting filing ID" for i in m["issues"]))
        records[1]["id"]="different";m=run(company(records));self.assertIsNone(m["latest"])
        self.assertTrue(any(i["title"]=="Unresolved conflicting accounts" for i in m["issues"]))
    def test_no_false_revision(self):
        m=run(company([filing("A",unit="lakhs",revenue=1,profit=1),filing("B",filed="2024-11-01",note="Not revised",unit="lakhs",revenue=2,profit=2)]))
        self.assertIsNone(m["latest"])
    def test_sign_transition_no_percentage(self):
        m=run(company([filing("A",filed="2023-10-30",fy="2022-23",unit="lakhs",revenue=0,profit=-1),
                       filing("B",unit="lakhs",revenue=10,profit=1)]))
        self.assertIsNone(m["latest"]["revenue_yoy"]);self.assertIsNone(m["latest"]["profit_yoy"])
        self.assertEqual(m["latest"]["profit_delta"],200000)
    def test_director_conflict_and_missing(self):
        m=run(company([filing("inc","Incorporation","2018-01-01",None,directors=["A"],capital_inr=10),
                       filing("D","Director left","2020-02-01",None,name="Unknown"),
                       filing("E","Director joined","2020-02-02",None,name="A")]))
        titles={i["title"] for i in m["issues"]}
        self.assertTrue({"Director departure without known appointment","Possible duplicate director appointment"}<=titles)
    def test_many_records(self):
        records=[filing(str(i),"Miscellaneous","2021-04-01",None,description="x"*150) for i in range(5000)]
        m=run(company(records))
        self.assertEqual(m["unique_count"],5000)
        self.assertEqual(len(m["timeline"][0]["refs"]),5000)
    def test_non_object_records(self):
        m=run(company([None,"bad",1]))
        self.assertEqual(len(m["records"]),3)
        self.assertEqual(len(m["timeline"][0]["refs"]),3)
        self.assertEqual(sum(i["title"]=="Invalid filing record" for i in m["issues"]),3)

if __name__=="__main__":unittest.main()
