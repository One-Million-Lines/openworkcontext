from owce.enrichment.embedder import HashingEmbedder, VectorIndexWriter
from owce.enrichment.entity_extractor import KeywordEntityExtractor
from owce.enrichment.pipeline import EnrichmentPipeline
from owce.enrichment.summarizer import FirstSentenceSummarizer
from owce.models import WorkObject
from owce.storage.vector import InMemoryVectorIndex


def test_summarizer_uses_first_sentence():
    s = FirstSentenceSummarizer()
    obj = WorkObject(content="First sentence. Second one.")
    assert s.applies_to(obj)
    s.enrich(obj)
    assert obj.summary == "First sentence."


def test_summarizer_skips_when_summary_present():
    s = FirstSentenceSummarizer()
    obj = WorkObject(content="abc", summary="kept")
    assert not s.applies_to(obj)


def test_keyword_extractor_links_entities():
    ext = KeywordEntityExtractor({"odoo": "entity_1"})
    obj = WorkObject(content="The Odoo rollout is going well.")
    ext.enrich(obj)
    assert "entity_1" in obj.entities


def test_keyword_extractor_dedups():
    ext = KeywordEntityExtractor({"odoo": "e", "rollout": "e"})
    obj = WorkObject(content="Odoo rollout odoo")
    ext.enrich(obj)
    assert obj.entities.count("e") == 1


def test_pipeline_swallows_enricher_errors():
    class Boom:
        def applies_to(self, r): return True
        def enrich(self, r): raise RuntimeError("nope")
    p = EnrichmentPipeline([Boom()])
    p.enrich(WorkObject())  # must not raise


def test_embedder_is_deterministic_and_normalised():
    em = HashingEmbedder(dim=32)
    v1 = em.embed("hello world")
    v2 = em.embed("hello world")
    assert v1 == v2
    norm = sum(x * x for x in v1) ** 0.5
    assert abs(norm - 1.0) < 1e-6


def test_vector_writer_pushes_to_index():
    idx = InMemoryVectorIndex()
    w = VectorIndexWriter(HashingEmbedder(32), idx)
    obj = WorkObject(tenant_id="t", title="hello", content="world")
    w.enrich(obj)
    res = idx.search(HashingEmbedder(32).embed("hello world"), top_k=1, filters={"tenant_id": "t"})
    assert res and res[0][0] == obj.id


def test_keyword_extractor_no_keywords_noop():
    ext = KeywordEntityExtractor({})
    obj = WorkObject(content="anything")
    assert not ext.applies_to(obj)
