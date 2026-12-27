"""Hosted fine-tuning on AWS, Azure and Google: build the real requests and check them OFFLINE.

Nothing is sent. No account or key is used. This proves the request matches what the SDK accepts.
It does NOT prove the service will accept the model, region, role or data.
"""
import json

import boto3
import httpx
from botocore.stub import Stubber
from google import genai
from google.genai import types
from openai import OpenAI

import common as c

example = (c.splits()["train"][0])
text, label = example

# ---------- 1. Data: one record, four formats ----------
openai_line = {"messages": [{"role": "system", "content": c.SYSTEM}, {"role": "user", "content": text},
                            {"role": "assistant", "content": label}]}  # OpenAI and Azure
nova_line = {"schemaVersion": "bedrock-conversation-2024", "system": [{"text": c.SYSTEM}],
             "messages": [{"role": "user", "content": [{"text": text}]},
                          {"role": "assistant", "content": [{"text": label}]}]}  # Bedrock, Amazon Nova
rft_line = {"messages": openai_line["messages"][:2], "reference_answer": label}  # reinforcement
dpo_line = {"input": {"messages": openai_line["messages"][:2]},
            "preferred_output": [{"role": "assistant", "content": label}],
            "non_preferred_output": [{"role": "assistant", "content": "It is about " + label}]}  # Azure DPO
for name, line in [("Azure SFT", openai_line), ("Nova SFT", nova_line), ("RFT", rft_line), ("Azure DPO", dpo_line)]:
    print(f"{name:10} keys: {list(json.loads(json.dumps(line)))}")

# ---------- 2. AWS Bedrock ----------
creds = dict(region_name="us-east-1", aws_access_key_id="x", aws_secret_access_key="x")
bedrock = boto3.client("bedrock", **creds)
role = "arn:aws:iam::123456789012:role/BedrockCustomisation"
job_arn = "arn:aws:bedrock:us-east-1:123456789012:model-customization-job/amazon.nova-micro-v1:0:128k/abc123def456"
common = dict(roleArn=role, outputDataConfig={"s3Uri": "s3://my-bucket/out/"},
              trainingDataConfig={"s3Uri": "s3://my-bucket/train.jsonl"})
jobs = {
    "supervised": dict(common, jobName="intent-sft", customModelName="intent-sft", customizationType="FINE_TUNING",
                       baseModelIdentifier="amazon.nova-micro-v1:0:128k",
                       hyperParameters={"epochCount": "2"}),  # names differ per model family
    "reinforcement": dict(common, jobName="intent-rft", customModelName="intent-rft",
                          customizationType="REINFORCEMENT_FINE_TUNING",
                          baseModelIdentifier="amazon.nova-2-lite-v1:0:256k",
                          customizationConfig={"rftConfig": {
                              "graderConfig": {"lambdaGrader": {
                                  "lambdaArn": "arn:aws:lambda:us-east-1:123456789012:function:grade-intent"}},
                              "hyperParameters": {"epochCount": 1}}}),
    "distillation": dict(common, jobName="intent-distil", customModelName="intent-distil",
                         customizationType="DISTILLATION", baseModelIdentifier="amazon.nova-micro-v1:0:128k",
                         customizationConfig={"distillationConfig": {"teacherModelConfig": {
                             "teacherModelIdentifier": "amazon.nova-pro-v1:0", "maxResponseLengthForInference": 100}}}),
}
with Stubber(bedrock) as stub:
    for name, params in jobs.items():
        stub.add_response("create_model_customization_job", {"jobArn": job_arn}, params)
        bedrock.create_model_customization_job(**params)
        print(f"Bedrock {name} job request: valid")
    deploy = {"modelDeploymentName": "intent-v1",
              "modelArn": "arn:aws:bedrock:us-east-1:123456789012:custom-model/amazon.nova-micro-v1:0:128k/abc123def456"}
    stub.add_response("create_custom_model_deployment", {"customModelDeploymentArn":
        "arn:aws:bedrock:us-east-1:123456789012:custom-model-deployment/abc123def456"}, deploy)
    bedrock.create_custom_model_deployment(**deploy)
    print("Bedrock on-demand deployment request: valid")
    imported = {"jobName": "import-my-lora", "importedModelName": "intent-merged", "roleArn": role,
                "modelDataSource": {"s3DataSource": {"s3Uri": "s3://my-bucket/merged-model/"}}}
    stub.add_response("create_model_import_job", {"jobArn":
        "arn:aws:bedrock:us-east-1:123456789012:model-import-job/abc123def456"}, imported)
    bedrock.create_model_import_job(**imported)
    print("Bedrock custom model import request (your merged model): valid")

# ---------- 3. AWS SageMaker AI: serverless customisation ----------
sm = boto3.client("sagemaker", **creds)
dpo_job = {
    "TrainingJobName": "intent-dpo", "RoleArn": role,
    "ServerlessJobConfig": {"BaseModelArn": "arn:aws:sagemaker:us-east-1:aws:hub-content/SageMakerPublicHub/Model/x/1.0.0",
                            "JobType": "FineTuning", "CustomizationTechnique": "DPO", "Peft": "LORA"},
    "InputDataConfig": [{"ChannelName": "train", "DataSource": {"S3DataSource": {
        "S3DataType": "S3Prefix", "S3Uri": "s3://my-bucket/dpo/"}}}],
    "OutputDataConfig": {"S3OutputPath": "s3://my-bucket/out/"},
    "ModelPackageConfig": {"ModelPackageGroupArn": "arn:aws:sagemaker:us-east-1:123456789012:model-package-group/intent"},
}
with Stubber(sm) as stub:
    stub.add_response("create_training_job", {"TrainingJobArn":
        "arn:aws:sagemaker:us-east-1:123456789012:training-job/intent-dpo"}, dpo_job)
    sm.create_training_job(**dpo_job)
    print("SageMaker serverless DPO job request: valid")

# ---------- 4. Azure (Microsoft Foundry) with the OpenAI SDK ----------
sent = []


def fake_azure(request):
    sent.append(json.loads(request.content))
    return httpx.Response(200, json={"id": "ftjob-1", "object": "fine_tuning.job", "status": "queued",
                                     "model": "m", "created_at": 0, "training_file": "f", "organization_id": "o",
                                     "result_files": [], "seed": 0, "hyperparameters": {}})


azure = OpenAI(api_key="x", base_url="https://example.openai.azure.com/openai/v1/",
               http_client=httpx.Client(transport=httpx.MockTransport(fake_azure)))
azure.fine_tuning.jobs.create(
    model="gpt-4.1-mini-2025-04-14", training_file="file-abc", suffix="intent",
    method={"type": "supervised", "supervised": {"hyperparameters": {"n_epochs": "auto"}}},
    extra_body={"trainingType": "GlobalStandard"})
azure.fine_tuning.jobs.create(
    model="o4-mini-2025-04-16", training_file="file-abc",
    method={"type": "reinforcement", "reinforcement": {"grader": {
        "type": "string_check", "name": "exact", "input": "{{item.reference_answer}}",
        "reference": "{{sample.output_text}}", "operation": "eq"}}})
for body in sent:
    print("Azure request:", json.dumps(body, sort_keys=True)[:120], "...")

# ---------- 5. Google Cloud tuning with the Gen AI SDK ----------
client = genai.Client(vertexai=True, project="my-project", location="us-central1",
                      credentials=__import__("google.auth.credentials").auth.credentials.AnonymousCredentials())
captured = []


def fake_request(method, path, body, *args, **kwargs):
    captured.append((method, path, body))
    return types.HttpResponse(headers={}, body=json.dumps(
        {"name": "projects/1/locations/us-central1/tuningJobs/1", "state": "JOB_STATE_PENDING"}))


client._api_client.request = fake_request  # private hook, used only to stop the network call
client.tunings.tune(
    base_model="gemini-2.5-flash",
    training_dataset=types.TuningDataset(gcs_uri="gs://my-bucket/train.jsonl"),
    config=types.CreateTuningJobConfig(tuned_model_display_name="intent", epoch_count=2))
method, path, body = captured[-1]
print("Google request:", method, path, sorted(body))
print("Google tuning methods in this SDK:", [m.value for m in types.TuningMethod])
