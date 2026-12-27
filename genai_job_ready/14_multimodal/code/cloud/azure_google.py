"""Azure and Google document services. NOT RUN: no accounts.

`python -B cloud/azure_google.py` only checks that the libraries import.
"""
from azure.ai.documentintelligence import DocumentIntelligenceClient
from azure.core.credentials import AzureKeyCredential
from google.cloud import documentai


def azure_layout_to_markdown(endpoint, key, path):
    """Azure Document Intelligence, layout model, Markdown output (good for RAG chunking)."""
    client = DocumentIntelligenceClient(endpoint, AzureKeyCredential(key))
    with open(path, "rb") as f:
        poller = client.begin_analyze_document("prebuilt-layout", f, output_content_format="markdown")
    return poller.result().content


def google_document_ai(project, location, processor_id, path):
    """Google Document AI. The processor type (OCR, layout, form, custom) is chosen when you create it."""
    client = documentai.DocumentProcessorServiceClient(
        client_options={"api_endpoint": f"{location}-documentai.googleapis.com"})
    with open(path, "rb") as f:
        raw = documentai.RawDocument(content=f.read(), mime_type="application/pdf")
    name = client.processor_path(project, location, processor_id)
    return client.process_document(request=documentai.ProcessRequest(name=name, raw_document=raw)).document.text


if __name__ == "__main__":
    print("imports ok; no cloud call made")
