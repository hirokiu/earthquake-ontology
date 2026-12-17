from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
import sys
import unittest

from pyshacl import validate
from rdflib import Graph, Literal, OWL, URIRef

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from earthquake_ontology.namespaces import JPE
from earthquake_ontology.model import Hypocenter
from earthquake_ontology.rdf_builder import RdfBuilder


class OriginTerms(unittest.TestCase):
    def test_spelling(self):
        graph = Graph().parse(ROOT / "ontology/jp-earthquake.ttl")
        for old, new in [
            ("detarminatedWith", "determinedWith"),
            ("detarminatedBy", "determinedBy"),
            ("detarminatedWay", "determinationMethod"),
            ("determinatedWay", "determinationMethod"),
            ("observedStaionNum", "observedStationNum"),
        ]:
            self.assertIn((JPE[old], OWL.deprecated, Literal(True)), graph)
            self.assertIn((JPE[old], OWL.equivalentProperty, JPE[new]), graph)
        for left, right in [(JPE.estimatedWith, JPE.determinedWith),
                            (JPE.determinedWith, JPE.estimatedWith)]:
            self.assertNotIn((left, OWL.equivalentProperty, right), graph)

    def test_output_and_retrieval(self):
        builder = RdfBuilder()
        graph = builder.new_graph()
        origin = builder.add_hypocenter(graph, Hypocenter(
            "urn:test:x", datetime(2016, 1, 1, tzinfo=timezone.utc),
            Decimal(35), Decimal(139), "urn:test:src",
            determined_by_uri="urn:test:org", determination_method="M",
        ))
        agency = URIRef("urn:test:org")
        self.assertEqual(graph.value(origin, JPE.determinedBy), agency)
        self.assertEqual(graph.value(origin, JPE.determinationMethod), Literal("M"))
        for predicate in (JPE.determinedWith, JPE.estimatedWith, JPE.detarminatedBy,
                          JPE.determinatedWay, JPE.detarminatedWay):
            self.assertIsNone(graph.value(origin, predicate))

        def conforms():
            return validate(graph, shacl_graph=str(ROOT / "shapes/core.shacl.ttl"))[0]

        self.assertTrue(conforms())
        graph.remove((origin, JPE.determinedBy, agency))
        graph.add((origin, JPE.detarminatedBy, agency))
        self.assertTrue(conforms())
        graph.add((origin, JPE.determinedBy, agency))
        self.assertTrue(conforms())
        wave = URIRef("urn:test:w")
        for predicate in (JPE.detarminatedWith, JPE.determinedWith, JPE.estimatedWith):
            graph.add((origin, predicate, wave))
        query = (ROOT / "config/smoke-queries/13-origin-terms.rq").read_text()
        rows = list(graph.query(query))
        self.assertEqual(len(rows), 4)
        self.assertEqual(set(rows), {
            (origin, JPE.determinedBy, agency),
            (origin, JPE.determinationMethod, Literal("M")),
            (origin, JPE.estimatedWith, wave),
            (origin, JPE.determinedWith, wave),
        })
        graph.add((origin, JPE.detarminatedBy, Literal("invalid")))
        self.assertFalse(conforms())
