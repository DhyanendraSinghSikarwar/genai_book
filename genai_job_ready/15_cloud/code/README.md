# Chapter 15 code

**Nothing here was run against a cloud account.** No credentials are needed and none should be added.

## Setup
Python 3.13 and Java 17 or 21 (for Spark). Tested on Linux, 26 December 2026.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
pytest -q -p no:cacheprovider test_examples.py     # 23 passed, about 4 minutes
```

Run one example with `python ex01_bedrock_converse.py`. `ex11_spark_pipeline.py` downloads the Delta Lake jars from Maven on first use (set `IVY_DIR` to choose the folder). Spark is pinned to 4.2.1 because the Delta 4.5.0 jar for Spark 4.3 could not be fetched here.

## Terraform
Terraform 1.17.3. In `terraform/aws`, `terraform/azure` and `terraform/google`:

```bash
terraform init
terraform validate
terraform test          # mocked provider: nothing is created
```

`terraform plan` and `apply` were **not** run: they need an account, and `apply` costs money. Names such as `acme-rag-vectors` must be unique; change them.

## What each check means

| Check | Proves | Does not prove |
|---|---|---|
| botocore Stubber (AWS) | Parameter names and types match the service model | IAM, quotas, model access, behaviour |
| Fake HTTP transport (Azure, Google, Databricks) | Your code builds requests and handles that reply shape | That the service replies like that |
| Local Spark, Delta, MLflow | The pipeline and agent work on one machine | Performance on a cluster; Unity Catalog |
| `terraform test` with mocks | Your rules hold in the configuration | That the provider will accept it at apply time |

Account IDs, ARNs, hosts and image names are placeholders. Prices in `ex06` are made-up examples.

## Added 2026-12-27
In a separate environment with `requirements-iac.txt` (CDK also needs Node):
`cfn-lint iac/cloudformation.yaml`, `pytest iac/test_iac.py` (2 passed), `bicep build iac/main.bicep`, `python ex16_azure_function.py`.
Nothing was deployed. `warehouse_search.sql` was **not run**.
