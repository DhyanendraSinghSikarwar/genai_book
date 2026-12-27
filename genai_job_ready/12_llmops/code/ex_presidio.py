"""Microsoft Presidio: named-entity detection on top of patterns (separate environment).

Needs the spaCy model en_core_web_sm.
"""
from presidio_analyzer import AnalyzerEngine
from presidio_analyzer.nlp_engine import NlpEngineProvider
from presidio_anonymizer import AnonymizerEngine

from app.pii import redact

nlp = NlpEngineProvider(nlp_configuration={
    "nlp_engine_name": "spacy", "models": [{"lang_code": "en", "model_name": "en_core_web_sm"}]}).create_engine()
analyzer, anonymizer = AnalyzerEngine(nlp_engine=nlp, supported_languages=["en"]), AnonymizerEngine()

for text in ("My name is Ravi Kumar, mail ravi.k@example.com, phone 98765 43210",
             "Priya from Pune asked about PAN ABCDE1234F", "Gaurav ko leave chahiye, Sunita approve karegi"):
    found = analyzer.analyze(text=text, language="en")
    print("input    :", text)
    print("presidio :", anonymizer.anonymize(text=text, analyzer_results=found).text)
    print("patterns :", redact(text), "\n")
