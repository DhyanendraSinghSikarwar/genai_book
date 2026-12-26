"""SageMaker AI real-time endpoint: model, variants, canary release, autoscaling, invoke.

NOT RUN against AWS. botocore Stubber validates the request shapes. Image, bucket and role
names are placeholders.
"""
import io
import json

import boto3
from botocore.response import StreamingBody
from botocore.stub import Stubber

ROLE = "arn:aws:iam::111122223333:role/sagemaker-exec"
IMAGE = "111122223333.dkr.ecr.ap-south-1.amazonaws.com/llm-serving:1.0"   # placeholder
EP = "policy-llm"
ARN = f"arn:aws:sagemaker:ap-south-1:111122223333:endpoint/{EP}"


def variant(name, model, weight):
    return {"VariantName": name, "ModelName": model, "InstanceType": "ml.g5.xlarge",
            "InitialInstanceCount": 1, "InitialVariantWeight": weight}


def deploy(sm, model, data_url, config):
    sm.create_model(ModelName=model, ExecutionRoleArn=ROLE,
                    PrimaryContainer={"Image": IMAGE, "ModelDataUrl": data_url},
                    EnableNetworkIsolation=True)   # the container cannot call out
    sm.create_endpoint_config(
        EndpointConfigName=config, ProductionVariants=[variant("main", model, 1.0)],
        DataCaptureConfig={"EnableCapture": True, "InitialSamplingPercentage": 20,
                           "DestinationS3Uri": "s3://acme-capture/",
                           "CaptureOptions": [{"CaptureMode": "Input"},
                                              {"CaptureMode": "Output"}]})
    sm.create_endpoint(EndpointName=EP, EndpointConfigName=config)


def canary_update(sm, new_config):
    """Blue/green: send 10% to the new fleet, wait, then the rest. Alarm = roll back.

    The CloudWatch alarm named below must already exist; it is not created here.
    """
    sm.update_endpoint(EndpointName=EP, EndpointConfigName=new_config, DeploymentConfig={
        "BlueGreenUpdatePolicy": {"TrafficRoutingConfiguration": {
            "Type": "CANARY", "CanarySize": {"Type": "CAPACITY_PERCENT", "Value": 10},
            "WaitIntervalInSeconds": 600}},
        "AutoRollbackConfiguration": {"Alarms": [{"AlarmName": "policy-llm-5xx"}]}})


def autoscale(aas, low=1, high=4):
    target = dict(ServiceNamespace="sagemaker", ResourceId=f"endpoint/{EP}/variant/main",
                  ScalableDimension="sagemaker:variant:DesiredInstanceCount")
    aas.register_scalable_target(MinCapacity=low, MaxCapacity=high, **target)
    aas.put_scaling_policy(PolicyName="per-instance-load", PolicyType="TargetTrackingScaling",
                           TargetTrackingScalingPolicyConfiguration={
                               "TargetValue": 50.0,   # find this with a load test
                               "PredefinedMetricSpecification": {"PredefinedMetricType":
                                   "SageMakerVariantInvocationsPerInstance"},
                               "ScaleInCooldown": 600, "ScaleOutCooldown": 60}, **target)


def invoke(runtime, prompt):
    reply = runtime.invoke_endpoint(EndpointName=EP, ContentType="application/json",
                                    Body=json.dumps({"inputs": prompt}))
    return json.loads(reply["Body"].read())


def demo():
    fake = dict(region_name="ap-south-1", aws_access_key_id="x", aws_secret_access_key="x")
    sm = boto3.client("sagemaker", **fake)
    with Stubber(sm) as stub:
        stub.add_response("create_model", {"ModelArn": ARN.replace("endpoint/", "model/")})
        stub.add_response("create_endpoint_config",
                          {"EndpointConfigArn": ARN.replace("endpoint/", "endpoint-config/")})
        stub.add_response("create_endpoint", {"EndpointArn": ARN})
        stub.add_response("update_endpoint", {"EndpointArn": ARN})
        deploy(sm, "llm-v1", "s3://acme-models/v1/model.tar.gz", "cfg-v1")
        canary_update(sm, "cfg-v2")
        stub.assert_no_pending_responses()
    print("endpoint calls validated")

    aas = boto3.client("application-autoscaling", **fake)
    with Stubber(aas) as stub:
        stub.add_response("register_scalable_target", {})
        stub.add_response("put_scaling_policy", {"PolicyARN": "arn:aws:autoscaling:p",
                                                 "Alarms": []})
        autoscale(aas)
    print("autoscaling calls validated")

    runtime = boto3.client("sagemaker-runtime", **fake)
    data = json.dumps([{"generated_text": "24 days"}]).encode()
    with Stubber(runtime) as stub:
        stub.add_response("invoke_endpoint", {"ContentType": "application/json",
                          "Body": StreamingBody(io.BytesIO(data), len(data))})
        print("invoke:", invoke(runtime, "Leave days?"))


if __name__ == "__main__":
    demo()
