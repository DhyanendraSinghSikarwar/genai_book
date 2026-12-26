"""The same API as a container: Amazon ECS on Fargate, or Kubernetes on Amazon EKS.

NOT DEPLOYED. ECS and EKS calls are checked with botocore Stubber; k8s.yaml is parsed.
"""
from pathlib import Path

import boto3
import yaml
from botocore.stub import Stubber

ACCOUNT, REGION = "111122223333", "ap-south-1"
IMAGE = f"{ACCOUNT}.dkr.ecr.{REGION}.amazonaws.com/policy-api:1.0"
APP_ROLE = f"arn:aws:iam::{ACCOUNT}:role/policy-api"          # what the code may call
RUN_ROLE = f"arn:aws:iam::{ACCOUNT}:role/ecs-execution"  # pull image, write logs, read secrets

TASK = dict(
    family="policy-api", requiresCompatibilities=["FARGATE"], networkMode="awsvpc",
    cpu="512", memory="1024", taskRoleArn=APP_ROLE, executionRoleArn=RUN_ROLE,
    containerDefinitions=[{
        "name": "api", "image": IMAGE, "essential": True,
        "portMappings": [{"containerPort": 8000}],
        "environment": [{"name": "GUARDRAIL_ID", "value": "gr123"}],
        "secrets": [{"name": "DB_PASSWORD", "valueFrom":            # never a plain value
                     f"arn:aws:secretsmanager:{REGION}:{ACCOUNT}:secret:db-AbC123"}],
        "logConfiguration": {"logDriver": "awslogs", "options": {
            "awslogs-group": "/ecs/policy-api", "awslogs-region": REGION,
            "awslogs-stream-prefix": "api"}}}])


def deploy_ecs(ecs):
    arn = ecs.register_task_definition(**TASK)["taskDefinition"]["taskDefinitionArn"]
    ecs.create_service(
        cluster="apps", serviceName="policy-api", taskDefinition=arn, desiredCount=2,
        launchType="FARGATE",
        networkConfiguration={"awsvpcConfiguration": {
            "subnets": ["subnet-1", "subnet-2"], "securityGroups": ["sg-api"],
            "assignPublicIp": "DISABLED"}},
        deploymentConfiguration={"deploymentCircuitBreaker": {"enable": True,
                                                              "rollback": True}})


def link_eks_identity(eks):
    eks.create_pod_identity_association(clusterName="apps", namespace="default",
                                        serviceAccount="policy-api", roleArn=APP_ROLE)


def demo():
    fake = dict(region_name=REGION, aws_access_key_id="x", aws_secret_access_key="x")
    ecs = boto3.client("ecs", **fake)
    with Stubber(ecs) as stub:
        stub.add_response("register_task_definition", {"taskDefinition": {
            "taskDefinitionArn": f"arn:aws:ecs:{REGION}:{ACCOUNT}:task-definition/p:1"}})
        stub.add_response("create_service", {})
        deploy_ecs(ecs)
        stub.assert_no_pending_responses()
    print("ECS task definition and service validated")
    eks = boto3.client("eks", **fake)
    with Stubber(eks) as stub:
        stub.add_response("create_pod_identity_association", {})
        link_eks_identity(eks)
    print("EKS pod identity call validated")
    docs = list(yaml.safe_load_all(Path(__file__).with_name("k8s.yaml").read_text()))
    spec = docs[1]["spec"]["template"]["spec"]
    print("k8s:", [d["kind"] for d in docs], "uses account", spec["serviceAccountName"])


if __name__ == "__main__":
    demo()
