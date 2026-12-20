import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from app import knowledge as kb

class Tests(TestCase):
    def test_runbooks(self):
        rows=json.loads(Path(kb.__file__).with_name("runbooks.json").read_text())
        self.assertEqual(len({r[0] for r in rows}),10)

    def test_bad_embedding(self):
        with patch.object(kb,"ollama",return_value={"embeddings":[[1]]}):
            with self.assertRaises(kb.HTTPException):
                kb.embed(["timeout"])

    def test_prefix(self):
        with patch.object(kb,"ollama",return_value={"embeddings":[[1]*768]}) as mock:
            kb.embed(["timeout"],True)
            self.assertEqual(mock.call_args.args[1]["input"],["search_query: timeout"])

    def report(self,number):
        answer=dict(hypothesis="Possible saturation",sentence_id=number)
        docs=[dict(code="DB-01",guidance="Review active connections.")]
        with patch.object(kb,"search",return_value=docs),patch.object(kb,"ollama",
                return_value={"message":{"content":json.dumps(answer)}}):
            return kb.grounded(dict(id=2,title="Timeout",description="Checkout"),"Active connections 100/100")

    def test_valid(self):
        result=self.report(1)
        self.assertEqual(result["pool_utilization_percent"],[100.0])
        self.assertEqual(result["citation"],dict(code="DB-01",quote="Review active connections."))
        self.assertEqual(result["citation_status"],"matched")

    def test_abstention(self):
        result=self.report(0)
        self.assertIsNone(result["citation"])
        self.assertEqual(result["citation_status"],"abstained")

    def test_mapping(self):
        refs=kb.choices_for([dict(code="A",guidance="One. Two."),dict(code="B",guidance="Three.")])
        self.assertEqual(refs[3],dict(code="B",quote="Three."))

    def test_invented(self):
        result=self.report(99)
        self.assertEqual(result["citation_status"],"invalid_id")
        self.assertIsNone(result["citation"])
        self.assertIsNone(self.report(-1)["citation"])
