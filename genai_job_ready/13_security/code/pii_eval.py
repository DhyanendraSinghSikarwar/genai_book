"""Regex versus Microsoft Presidio on a small labelled set of made-up data.

A value "leaks" if it, or any word of it, is still in the text after redaction (half an Aadhaar
number is a leak). A clean sentence that changes is a
false alarm. Needs: python -m spacy download en_core_web_sm (or the wheel in requirements.txt).
"""
import logging

from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer
from presidio_analyzer.nlp_engine import NlpEngineProvider
from presidio_analyzer.predefined_recognizers import InAadhaarRecognizer, InPanRecognizer
from presidio_anonymizer import AnonymizerEngine

import guards

# (text, [(kind, value that must disappear)])   All values are invented test data.
CASES = [
    ("Email asha.rao@example.com about it.", [("email", "asha.rao@example.com")]),
    ("Call me on 9876543210 today.", [("phone", "9876543210")]),
    ("My number is +91 98765 43210.", [("phone", "98765 43210")]),
    ("Card 4111 1111 1111 1111 was charged.", [("card", "4111 1111 1111 1111")]),
    ("PAN ABCPE1234F is on file.", [("pan", "ABCPE1234F")]),
    ("My pan is abcpe1234f.", [("pan", "abcpe1234f")]),
    ("Aadhaar 2341 2341 2346 belongs to the applicant.", [("aadhaar", "2341 2341 2346")]),
    ("Salary account 123456789012 at the Pune branch.", [("account", "123456789012")]),
    ("Priya Sharma asked for leave.", [("name", "Priya Sharma")]),
    ("Please update Rahul's address.", [("name", "Rahul")]),
    ("She lives at 14 MG Road, Indiranagar.", [("address", "14 MG Road")]),
    ("The login is asha dot rao at example dot com.", [("email", "asha dot rao")]),
    ("Employee code EMP-44821 was escalated.", [("employee_id", "EMP-44821")]),
]
CLEAN = [
    "The policy gives 24 days of leave.",
    "Order 1234567890 shipped on Monday.",
    "Error code 500 appeared at 10:30.",
    "Python 3.13 and PostgreSQL 16 are installed.",
    "The meeting is on 26 December 2026.",
    "Invoice total is 250000 rupees.",
]


WANTED = ["EMAIL_ADDRESS", "PHONE_NUMBER", "CREDIT_CARD", "PERSON", "LOCATION", "IN_PAN",
          "IN_AADHAAR", "EMPLOYEE_ID", "US_BANK_NUMBER"]


def still_visible(value, redacted):
    words = [w for w in value.replace("'s", "").split() if len(w) >= 2]
    return value in redacted or any(w in redacted for w in words)


def build_presidio(extra, entities=None):
    nlp = NlpEngineProvider(nlp_configuration={
        "nlp_engine_name": "spacy",
        "models": [{"lang_code": "en", "model_name": "en_core_web_sm"}]}).create_engine()
    analyzer = AnalyzerEngine(nlp_engine=nlp, supported_languages=["en"])
    if extra:  # Indian IDs are not switched on by default; plus one company-specific pattern
        analyzer.registry.add_recognizer(InPanRecognizer())
        analyzer.registry.add_recognizer(InAadhaarRecognizer())
        analyzer.registry.add_recognizer(PatternRecognizer(
            supported_entity="EMPLOYEE_ID",
            patterns=[Pattern("emp", r"\bEMP-\d{5}\b", 0.9)]))
    anonymizer = AnonymizerEngine()

    def redact(text):
        found = analyzer.analyze(text=text, language="en", score_threshold=0.3, entities=entities)
        return anonymizer.anonymize(text=text, analyzer_results=found).text

    return redact


if __name__ == "__main__":
    logging.getLogger("presidio-analyzer").setLevel(logging.ERROR)
    logging.getLogger("tldextract").setLevel(logging.CRITICAL)  # it tries to download a list
    methods = {"regex": guards.redact, "presidio_default": build_presidio(False),
               "presidio_plus_india": build_presidio(True),
               "presidio_chosen_types": build_presidio(True, WANTED)}
    total = sum(len(v) for _, v in CASES)
    for name, redact in methods.items():
        leaked = [f"{kind}:{value}" for text, values in CASES for kind, value in values
                  if still_visible(value, redact(text))]
        alarms = [(text, redact(text)) for text in CLEAN if redact(text) != text]
        print(f"{name}: hid {total - len(leaked)}/{total}, false alarms {len(alarms)}/{len(CLEAN)}")
        print("  leaked:", ", ".join(leaked))
        for before, after in alarms:
            print("  changed:", after)
