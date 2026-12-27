"""AWS calls for documents, images and speech.

NOT RUN against AWS: there is no account here. `python -B cloud/aws_media.py`
checks every request against the service model inside botocore, using fake
responses (Stubber). That catches wrong parameter names, not wrong behaviour,
permissions, regions or model access.
"""
import json

import boto3
from botocore.stub import Stubber

REGION = "us-east-1"
# This model has no in-Region ID on bedrock-runtime: call it through an inference profile
# ("us.", "in." or "global."), and check where the profile may send your data.
TEXT_MODEL = "us.anthropic.claude-sonnet-5-6"
BDA_PROFILE = "arn:aws:bedrock:us-east-1:123456789012:data-automation-profile/us.data-automation-v1"


def textract_tables_and_queries(client, image_bytes):
    """Synchronous call for one page. For PDFs with many pages use start_document_analysis."""
    return client.analyze_document(
        Document={"Bytes": image_bytes},
        FeatureTypes=["TABLES", "QUERIES"],
        QueriesConfig={"Queries": [{"Text": "What is the invoice total?", "Alias": "total"}]})


def textract_expense(client, bucket, key):
    """Ready-made model for invoices and receipts."""
    return client.analyze_expense(Document={"S3Object": {"Bucket": bucket, "Name": key}})


def data_automation(client, input_uri, output_uri, project_arn):
    """Bedrock Data Automation: documents, images, audio or video, asynchronous."""
    return client.invoke_data_automation_async(
        inputConfiguration={"s3Uri": input_uri},
        outputConfiguration={"s3Uri": output_uri},
        dataAutomationConfiguration={"dataAutomationProjectArn": project_arn},
        dataAutomationProfileArn=BDA_PROFILE)


def ask_about_image(client, image_bytes, question):
    """Converse API: the same message shape works for several model providers."""
    response = client.converse(
        modelId=TEXT_MODEL,
        messages=[{"role": "user", "content": [
            {"image": {"format": "png", "source": {"bytes": image_bytes}}},
            {"text": question}]}],
        inferenceConfig={"maxTokens": 2000})
    return "".join(b.get("text", "") for b in response["output"]["message"]["content"])


def transcribe_call(client, job, media_uri):
    """Batch speech to text with speaker labels and personal-data redaction."""
    return client.start_transcription_job(
        TranscriptionJobName=job,
        Media={"MediaFileUri": media_uri},
        LanguageCode="en-US",
        Settings={"ShowSpeakerLabels": True, "MaxSpeakerLabels": 2},
        ContentRedaction={"RedactionType": "PII", "RedactionOutput": "redacted"})


def speak(client, text):
    """Polly with SSML, so that the account number is read digit by digit."""
    ssml = f'<speak>Your account ends in <say-as interpret-as="digits">{text}</say-as>.</speak>'
    return client.synthesize_speech(Engine="neural", VoiceId="Joanna", OutputFormat="pcm",
                                    SampleRate="16000", TextType="ssml", Text=ssml)


def check():
    fake = dict(region_name=REGION, aws_access_key_id="x", aws_secret_access_key="x")
    cases = [
        ("textract", "analyze_document", {"Blocks": []}, lambda c: textract_tables_and_queries(c, b"png")),
        ("textract", "analyze_expense", {"ExpenseDocuments": []}, lambda c: textract_expense(c, "my-bucket", "invoice.png")),
        ("bedrock-data-automation-runtime", "invoke_data_automation_async", {"invocationArn": "arn:aws:bedrock:x"},
         lambda c: data_automation(c, "s3://my-bucket/a.pdf", "s3://my-bucket/out/", "arn:aws:bedrock:us-east-1:123456789012:data-automation-project/p")),
        ("bedrock-runtime", "converse",
         {"output": {"message": {"role": "assistant", "content": [{"text": "6982.50"}]}}, "stopReason": "end_turn",
          "usage": {"inputTokens": 1, "outputTokens": 1, "totalTokens": 2}, "metrics": {"latencyMs": 1}},
         lambda c: ask_about_image(c, b"png", "What is the total?")),
        ("transcribe", "start_transcription_job", {}, lambda c: transcribe_call(c, "job-1", "s3://my-bucket/call.wav")),
        ("polly", "synthesize_speech", {}, lambda c: speak(c, "4729")),
    ]
    for service, operation, response, call in cases:
        client = boto3.client(service, **fake)
        with Stubber(client) as stub:
            stub.add_response(operation, response)
            call(client)
        print(f"request accepted by the service model: {service}.{operation}")
    print(json.dumps({"checked": len(cases), "sent to AWS": 0}))


if __name__ == "__main__":
    check()
