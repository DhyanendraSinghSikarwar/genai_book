# Chapter 15: Cloud GenAI on AWS, Azure, Google Cloud and Databricks

Checked on 26 December 2026. Code: [code/](code/). Project: [project_P15.md](project_P15.md). Voice version: [spoken.md](spoken.md).

**Read this first.** No cloud account was available. **Nothing in this chapter was run against AWS, Azure, Google Cloud or Databricks.** Cloud code was checked offline with the real SDKs (the network is faked), so it proves the request shapes, not model behaviour, permissions or price. PySpark, Delta Lake and MLflow did run locally. Terraform was validated and tested with mocked providers. Model names, regions and prices change often: check the current page before you use them.

## 0. Chapter plan

- **You will be able to:** map a GenAI system onto any of the four platforms, call each one's model API, choose a store and compute, lock down identity and network, say where data is processed in India, estimate cost, and answer cloud interview questions.
- **Order:** problem, theory, steps, services per cloud (AWS, Azure, Google, Databricks), production, code, failures, interview, revision.
- **Time:** about 3 days of reading and running code; 1 to 2 weeks for the project.

## 1. The business problem

In chapter 5 you built a policy assistant: it answers staff questions from company documents, cites them, and never shows a restricted document. It runs on your laptop. The company now says (an example brief):

| Requirement | What it means for you |
|---|---|
| 2,000 users, about 10 questions a day | About 440,000 requests a month (22 working days) |
| Data must stay in India | Choose region and deployment type with care |
| No passwords or API keys in code | Use cloud identities |
| No traffic over the public internet | Private endpoints |
| Monthly budget with alerts | Measure tokens, set alarms |
| HR documents only for HR | Permission filter before retrieval |

Interviews ask the same thing: "Take your RAG demo to production on AWS. What changes?"

## 2. Theory

### 2.1 The layers of a cloud GenAI system

```mermaid
flowchart TD
    U[User] --> ID[Login: company identity]
    ID --> API[API gateway]
    API --> APP[App: function, container or agent runtime]
    APP --> SAFE[Guardrail]
    APP --> RET[Retrieval: search or vector store]
    APP --> LLM[Model API]
    RET --> IDX[(Index)]
    DOCS[(Object storage)] --> PIPE[Data pipeline] --> IDX
    APP --> OBS[Logs, metrics, traces, cost]
```

Every cloud sells these same boxes under different names. Learn the boxes once.

### 2.2 The name map

| Job | AWS | Azure | Google Cloud | Databricks |
|---|---|---|---|---|
| Model API | Amazon Bedrock | Microsoft Foundry (includes Azure OpenAI) | Gemini Enterprise Agent Platform (was Vertex AI), Model Garden | Foundation Model APIs |
| Managed RAG | Bedrock Knowledge Bases | Foundry IQ (Azure AI Search) | RAG Engine, Agent Search | AI Search |
| Vector store | S3 Vectors, OpenSearch, Aurora pgvector | AI Search | Vector Search | AI Search |
| Agents | Bedrock AgentCore | Foundry Agent Service | Agent Runtime, ADK | Agent Bricks |
| Safety filter | Bedrock Guardrails | Foundry Guardrails | Model Armor | Unity Gateway service policies |
| Train and host models | SageMaker AI | Azure Machine Learning | Agent Platform training and endpoints | Model Serving |
| Functions / containers | Lambda, ECS, EKS | Functions, Container Apps, AKS | Cloud Run, GKE | Databricks Apps |
| Object storage | S3 | Blob Storage | Cloud Storage | Unity Catalog volumes |
| Identity | IAM roles | Entra ID, managed identity | IAM service accounts | Unity Catalog |
| Metrics | CloudWatch, CloudTrail | Azure Monitor | Cloud Monitoring | system tables, MLflow |

### 2.3 Names and services that changed (interviewers still use the old ones)

| Old | Now | Source |
|---|---|---|
| Amazon Bedrock Agents | **Bedrock Agents Classic**, closed to new customers from 30 July 2026; use AgentCore | AWS docs |
| Amazon SageMaker | **SageMaker AI** (API names still say `sagemaker`) | AWS docs |
| SageMaker Model Monitor | Closed to new customers; no new features | AWS docs |
| Amazon Kendra, Amazon Q Business | Closed to new customers | AWS docs |
| AWS App Runner | Closed to new customers; AWS suggests ECS Express Mode | AWS docs |
| Azure AI Studio, Azure AI Foundry | **Microsoft Foundry** | Microsoft docs |
| Azure OpenAI Assistants API | Responses API; dated `api-version` replaced by `/openai/v1/` | Microsoft docs |
| Azure AI Search | Now titled Foundry IQ (Azure AI Search) | Microsoft docs |
| Prompt flow | Retires 20 April 2027; move to Microsoft Agent Framework | Microsoft docs |
| Vertex AI | **Gemini Enterprise Agent Platform** (April 2026) | SDK README; rest search only |
| Databricks Vector Search | **Databricks AI Search** | Databricks docs |
| Delta Live Tables | Lakeflow pipelines / Spark Declarative Pipelines | Databricks docs |
| Databricks Asset Bundles | Declarative Automation Bundles | Databricks docs |

### 2.4 Three ways to pay for a model

| Way | You pay | Use when | Risk |
|---|---|---|---|
| On demand (pay per token) | Per input and output token | Default; spiky or small traffic | Throttling (error 429) at your quota |
| Batch | Per token, usually cheaper | Nobody waits: evaluation, backfill | Hours of delay |
| Reserved / provisioned | Per hour or per month for capacity | Steady high traffic, latency promise, some residency needs | You pay when idle |
| Self-host on GPUs | Per GPU hour | Open or fine-tuned model, very high steady volume, strict control | Ops work, idle cost, capacity |

### 2.5 Words you need

| Word | Meaning |
|---|---|
| Region | A group of data centres in one area, for example Mumbai `ap-south-1` |
| IAM | Identity and Access Management: who may do what on which resource |
| Role | An identity with permissions that a program takes on, so it needs no password |
| Managed identity / service account | Azure's and Google's version of a role for programs |
| Endpoint | A network address that serves a model or API |
| Private endpoint | An address for a cloud service inside your own private network |
| VPC / VNet | Your private network in AWS or Google / in Azure |
| Inference profile | A Bedrock ID that routes a request to one of several regions |
| TPM, RPM | Tokens and requests allowed per minute (your quota) |
| PTU | Azure "provisioned throughput unit", a unit of reserved capacity |
| IaC | Infrastructure as code: cloud resources written as files, for example Terraform |

## 3. How it works, step by step

| Step | Do | Common mistake |
|---|---|---|
| 1 | Write the requirements: users, data class, region, latency, budget | Picking services first |
| 2 | Check which models exist in your region and how they are processed | Assuming every model is everywhere |
| 3 | Create identities with least privilege (only what is needed) | Giving admin rights "for now" |
| 4 | Put documents in object storage; build the ingest pipeline | No plan for updates and deletes |
| 5 | Build retrieval with a permission filter | Filtering after retrieval, or trusting a group sent by the user |
| 6 | Call the model with retries, limits and a guardrail | No handling of 429 |
| 7 | Add private networking and turn off public access and keys | Leaving the public endpoint open |
| 8 | Turn on logs, metrics, alarms, budget | Logging prompts with personal data and no expiry |
| 9 | Run the chapter 6 evaluation against the cloud version | Assuming the same quality as on the laptop |
| 10 | Release with shadow or canary traffic and a rollback | Replacing the model in one step |

## 4. Variations: the services, cloud by cloud

### Tools in this chapter

| Tool | Choose it when | Do not choose it when | Practical |
|---|---|---|---|
| Bedrock Converse | One API for many models on AWS | You need AWS-run tools or background jobs (mantle, where the model is offered) | ex01 |
| Knowledge Bases | Standard RAG, little custom logic | You need unusual chunking or ranking | ex02 |
| Guardrails | Central safety and PII rules | As your only defence | ex02 |
| S3 Vectors | Large, rarely queried, low cost | Very high query rate, lowest latency | ex03 |
| OpenSearch Serverless | Hybrid search with filters | A tiny app already on Postgres | ex03 |
| Lambda | Short, spiky requests | Long sessions, GPUs, Python streaming | ex04 |
| SageMaker AI | Host your own model | A hosted model in Bedrock is enough | ex05 |
| IAM, CloudWatch | Always | - | ex06 |
| Azure OpenAI in Foundry | OpenAI models with Azure governance | You need a model Azure does not have | ex07 |
| Azure AI Search | Hybrid, rerank, security filters on Azure | Small static data | ex08 |
| Azure ML | Deploy and maintain your own model | Only calling a hosted model | ex09 |
| google-genai (Google) | Gemini on Google Cloud | - | ex10 |
| PySpark, Delta Lake | Millions of documents, incremental loads | A few thousand files | ex11 (run) |
| MLflow | Versions, tracing, evaluation | Throwaway scripts | ex12 (run) |
| Databricks serving, AI Search | Your data already lives in Databricks | No Databricks in the company | ex13 |
| ECS, EKS | Long-running containers; Kubernetes skills | A single small function | ex14 |
| SQS, Step Functions, DynamoDB, Secrets Manager | Queues, workflows, chat history, secrets (4.15) | A single synchronous call | ex15 |
| Terraform | Any real environment | A one-hour experiment | terraform/ |
| CloudFormation, CDK | AWS-only infrastructure as code (5.8) | Several clouds | iac/: linted and synthesised, NOT DEPLOYED |
| Bicep | Azure-only infrastructure as code (5.8) | Several clouds | iac/main.bicep: compiled, NOT DEPLOYED |
| Snowflake Cortex Search, BigQuery vector search | Data already in the warehouse (4.16) | Tight latency user apps | NOT RUN |
| AgentCore (AWS) | Hosting agents with memory, identity and tools | A single model call | NOT RUN: chapter 8, 4.14 |
| S3, API Gateway | Store documents; a public or private HTTP front door | Answers longer than the gateway timeout on an HTTP API | NOT RUN: 4.6, 4.8; ex04 handles the gateway event |
| Foundry Agent Service | A managed agent host on Azure | Plain RAG with no actions | NOT RUN: 4.12 |
| Functions, Container Apps, AKS | Short jobs, simple containers, Kubernetes | AKS for one small service | NOT RUN: 4.12 |
| API Management, Key Vault | Token limits per consumer; secrets | One internal caller; anything identity can replace | NOT RUN: 4.12 |
| Model Armor, Cloud Run, ADK (Google) | Screen text; run containers; build agents | As your only defence (Model Armor) | NOT RUN: 4.13, terraform/google, chapter 8 4.10 |
| Unity Catalog | One place for permissions and models in Databricks | Outside Databricks | NOT RUN: 4.14 |

### 4.1 Amazon Bedrock: models and APIs

Bedrock is a managed API to 100+ models: Claude, OpenAI, Amazon Nova and Titan, Cohere, Llama and more. It has two endpoints:

| | `bedrock-runtime` | `bedrock-mantle` |
|---|---|---|
| APIs | Converse, InvokeModel, plus OpenAI and Anthropic styles | OpenAI and Anthropic styles only |
| Extras | Guardrails, cross-region profiles, invocation logging | Server-side tools, background requests, projects |
| IAM action | `bedrock:InvokeModel` | `bedrock-mantle:CreateInference` |

AWS recommends `bedrock-runtime`. Not every model is on both (the model card for Claude Sonnet 5.6 lists only `bedrock-runtime`). **Converse** is the important API: the same request shape for every model, with tools, guardrail and streaming (`ConverseStream`).

```python
        reply = client.converse(
            modelId=MODEL_ID,
            system=[{"text": SYSTEM}],
            messages=messages,
            toolConfig={"tools": TOOLS},           # no toolChoice "any" on this model
            inferenceConfig={"maxTokens": 2000},   # no temperature on Claude 5.6
            outputConfig={"effort": "low"},
            guardrailConfig={"guardrailIdentifier": guardrail_id,
                             "guardrailVersion": guardrail_version},
        )
```

Always read `stopReason`: `end_turn`, `tool_use`, `max_tokens`, `guardrail_intervened`, `content_filtered`, `model_context_window_exceeded` and others. When the model asks for a tool, append its whole message (including reasoning blocks) unchanged, then send the tool result.

**Claude on Bedrock (checked on the model cards).** IDs start with `anthropic.`: `claude-opus-5-6`, `claude-sonnet-5-6`, `claude-haiku-5-5`. Sonnet 5.6: 1M token context, 128K maximum output, thinking always on, depth set by `effort`, no in-region option. Leave temperature unset. Structured outputs, guardrails and explicit prompt caching work.

**Where the request runs (inference profile).**

| ID prefix | Processed in | Note |
|---|---|---|
| none (in-region) | Your region only | Not offered for every model |
| `in.` | Mumbai or Hyderabad | India geography |
| `us.`, `eu.`, `apac.` ... | That geography | Depends on model |
| `global.` | Any commercial region | About 10% cheaper than geographic |

**Other Bedrock features**

- **Service tiers:** Standard, Priority (faster, costs more), Flex (cheaper, slower), Reserved (1 or 3 months). Set with `serviceTier`. Not every model has every tier: the cards for Claude Sonnet 5.6 and Haiku 5.5 list **Standard only**.
- **Batch inference:** input and output in S3. Check the model card: Haiku 5.5 lists batch as not supported.
- **Prompt caching:** put `cachePoint` after the stable part (rules, documents). Sonnet 5.6 needs at least 512 tokens per checkpoint; up to 4; lifetime 5 minutes or 1 hour.
- **Provisioned Throughput:** reserved model units billed by the hour (no commitment, 1 or 6 months), for base or customised models. The list of supported base models is mostly older ones (for Claude, only Claude 3 models).
- **Fine-tuned or imported models, Flows, Data Automation (document parsing), evaluations, prompt routing** also live in Bedrock. Know what each is; chapter 10 covers fine-tuning.
- **Data:** Bedrock does not share your content with model providers. But AWS may keep data for abuse detection, set by a **retention mode**. Claude Opus 5.6 needs mode `aws_review` (AWS keeps inputs and outputs up to 30 days and may review flagged ones) unless your account is approved for zero data retention. For bank data, check this before choosing a model.

### 4.2 Bedrock Knowledge Bases (managed RAG)

| Type | You manage | Sources | Choose when |
|---|---|---|---|
| **Managed** (AWS recommends) | Almost nothing: AWS embeds, stores, reranks | S3, SharePoint, Confluence, Google Drive, OneDrive, web, custom | Fast start; document permissions from the source |
| **Customer-managed** | Vector store (OpenSearch Serverless, Aurora, Neptune and others), chunking, parsing | S3 and custom | You need control |

Call `Retrieve` (chunks only, you write the prompt) or `RetrieveAndGenerate` (Bedrock writes the answer). Prefer `Retrieve` when you want your own prompt, checks and evaluation.

Permissions: store metadata next to each file (`file.pdf.metadata.json`) and filter in the query:

```python
def permission_filter(groups):
    """Metadata filter: document is current AND shares a group with the user."""
    clauses = [{"listContains": {"key": "groups", "value": g}} for g in allowed_groups(groups)]
    by_group = clauses[0] if len(clauses) == 1 else {"orAll": clauses}   # orAll needs 2+
    return {"andAll": [{"equals": {"key": "current", "value": True}}, by_group]}
```

`listContains` is documented as best supported with OpenSearch Serverless, and the notes for managed knowledge bases do not name it: test the filter on your own knowledge base. Managed Knowledge Bases also offer ACL-aware retrieval (`userContext` with the user's email). The AWS docs warn that **ACL awareness is not authorization**: your app must still check who the user is.

### 4.3 Bedrock Guardrails

Policies: content filters (hate, insults, sexual, violence, misconduct, **prompt attack**), denied topics, word filters, sensitive information (PII or your own pattern: block or mask), contextual grounding (is the answer supported by the source?), and Automated Reasoning checks (logical rules). You edit a `DRAFT`, then publish numbered versions. Attach it in Converse, or call `ApplyGuardrail` alone, even for a model that is not on Bedrock.

Two tiers, and this matters in India:

- **Classic:** English, French and Spanish only.
- **Standard:** many more languages, including Hindi and Tamil, but it needs cross-region inference. The `apac.guardrail.v1:0` profile can send the check from Mumbai to other Asia-Pacific regions, **outside India**.
- Standard-tier contextual grounding is not offered in Mumbai.

**A trap interviewers like.** In Converse, `guardrailConfig` does **not** check tool results, tool definitions or tool arguments. In a tool-based RAG app the retrieved documents arrive as tool results, so an instruction hidden in a document is not screened. ex01 checks each result itself with `ApplyGuardrail` before the model sees it:

```python
def screen(client, text, guardrail_id, guardrail_version):
    """guardrailConfig does NOT check tool results, so check retrieved text ourselves."""
    reply = client.apply_guardrail(
        guardrailIdentifier=guardrail_id, guardrailVersion=guardrail_version,
        source="INPUT", content=[{"text": {"text": text}}])
    if reply["action"] == "GUARDRAIL_INTERVENED":
        return reply["outputs"][0]["text"]     # the block message, or the masked text
    return text
```

Each check adds a call, time and cost, and it can miss attacks. A guardrail is one layer. Permissions, input limits and output checks are still your job (chapter 13).

### 4.4 Agents on AWS

- **Bedrock Agents Classic:** closed to new customers. If an old job post says "Bedrock Agents", say you know it and would build on AgentCore.
- **AgentCore:** Runtime, Harness, Memory, Gateway, Identity, Policy, Observability, Evaluations, Code Interpreter, Browser. Explained with code in chapter 8, section 4.14. It works with any framework.

### 4.5 Vector stores on AWS

| Store | Strength | Weakness |
|---|---|---|
| **S3 Vectors** | Low cost at large scale (up to 2 billion vectors per index), metadata filters, hybrid search | Made for less frequent queries; sub-second, about 100 ms at best |
| **OpenSearch Serverless** | Fast hybrid search and rich filters; NextGen can scale to zero | More to learn; costs more when busy |
| **Aurora / RDS PostgreSQL with pgvector** | SQL, joins, row-level security (chapter 5) | You size the database |

```python
def s3_query(s3v, bucket, index, vector, groups, k=3):
    # {"groups": "hr"} matches when the stored list contains "hr".
    where = {"$and": [{"current": True},
                      {"$or": [{"groups": g} for g in allowed_groups(groups)]}]}
    return s3v.query_vectors(vectorBucketName=bucket, indexName=index, topK=k,
                             queryVector={"float32": vector}, filter=where,
                             returnMetadata=True, returnDistance=True)["vectors"]
```

In OpenSearch, put the filter **inside** the `knn` clause (see ex03), so it applies during the search. A filter after the search can return too few results.

Two S3 Vectors details: a filtered query needs both `s3vectors:QueryVectors` and `s3vectors:GetVectors` permission, and indexes have a mode. `ENHANCED` (buckets created from 30 September 2026) filters before the search; older `CLASSIC` indexes filter during it and return too few results more often.

### 4.6 Compute: Lambda, ECS, EKS

| | Lambda | ECS on Fargate | EKS |
|---|---|---|---|
| What | Function run per request | Managed containers | Managed Kubernetes |
| Limits to know | 30 min timeout (raised from 15); 128 MB to 10 GB memory; 6 MB sync request | No function time limit | No function time limit |
| GPU | No | Not on Fargate; use EC2 or ECS Managed Instances | Yes |
| Choose when | Spiky, short work; event pipelines | Steady API, streaming, simple ops | Team already runs Kubernetes; self-hosted models |

- API Gateway: LLM answers can be slower than its timeout. **HTTP APIs** (what ex04 assumes) stop at 30 seconds, cannot be raised and cannot stream. **REST APIs** default to 29 seconds; you can use response streaming (up to 15 minutes), or raise the quota for Regional and private APIs.
- Lambda streams natively only in Node.js; Python needs a custom runtime or the Lambda Web Adapter. For a Python streaming chat, ECS is often simpler.
- Inside containers, permissions come from the **task role** (ECS) or **EKS Pod Identity** (ex14). The separate ECS **execution role** is used by ECS itself: pull the image, write logs, and **fetch the secrets** named in the task definition.
- EKS Pod Identity needs its agent add-on (built into Auto Mode) and does not work for pods on Fargate; there use IAM roles for service accounts (IRSA).
- EKS **Auto Mode** also manages the nodes.

The handler must take groups from the verified token, never from the request body:

```python
def groups_from(event):
    """Read groups from the VERIFIED token claims. Never read them from the body."""
    claims = event["requestContext"]["authorizer"]["jwt"]["claims"]
    value = claims.get("groups", "")
    # Authorizers may pass a list claim as text such as "[hr staff]". Check yours.
    return value if isinstance(value, list) else value.strip("[]").replace(",", " ").split()
```

### 4.7 SageMaker AI (your own models)

| Inference option | Good for | Limit |
|---|---|---|
| Real-time endpoint | Interactive traffic | 60 s (8 min if streaming). Payload: the options page says 25 MB, the `InvokeEndpoint` API reference still says 6 MB, so plan for 6 |
| Serverless | Small CPU models with idle periods | **No GPU**, max 6 GB memory, cold starts |
| Asynchronous | Big payloads (up to 1 GB), up to 1 hour | Not interactive |
| Batch transform | Scoring a whole dataset | Offline |

- **Serving containers:** AWS Large Model Inference (LMI) containers for big models, or your own image (vLLM and friends, chapter 11).
- **JumpStart:** ready-made open models. **Python SDK:** `ModelBuilder`.
- **Release:** production variants split traffic by weight; **blue/green** with canary or linear shifting and automatic rollback on CloudWatch alarms (ex05).
- **Autoscaling:** register the variant, add a target-tracking policy. A new GPU instance takes minutes, so keep a spare.
- **Monitoring:** CloudWatch for latency, errors, GPU. Model Monitor is closed to new customers; AWS points to open-source solutions, and offers a separate generative AI monitoring that scores sampled responses.
- SageMaker also trains and fine-tunes, and offers managed MLflow.

Bedrock or SageMaker? **Bedrock** = use a model. **SageMaker** = run a model.

### 4.8 S3, IAM and monitoring

**S3** holds documents, batch files and logs. Keep "block public access" on, encrypt (KMS if you need your own key), turn on versioning, and set lifecycle rules to delete old logs.

**IAM** rules: programs use roles, never long-term keys. A policy has Effect, Action, Resource, Condition. For a geographic profile you must allow the profile **and** the model in every destination region:

```python
def app_policy(guardrail_id):
    return {"Version": "2012-10-17", "Statement": [
        {"Sid": "Profile", "Effect": "Allow", "Action": INVOKE, "Resource": PROFILE},
        {"Sid": "ModelOnlyThroughProfile", "Effect": "Allow", "Action": INVOKE,
         "Resource": [f"arn:aws:bedrock:{r}::foundation-model/{MODEL}" for r in INDIA],
         "Condition": {"StringEquals": {"bedrock:InferenceProfileArn": PROFILE}}},
        {"Sid": "Guardrail", "Effect": "Allow", "Action": "bedrock:ApplyGuardrail",
         "Resource": f"arn:aws:bedrock:ap-south-1:{ACCOUNT}:guardrail/{guardrail_id}"}]}
```

An organisation-level **Service Control Policy** that blocks regions can break a profile. A third-party model also needs AWS Marketplace permission on first use. If the app calls an application inference profile (next paragraph), allow that ARN too.

**CloudWatch** namespace `AWS/Bedrock`: `Invocations`, `InvocationLatency`, `TimeToFirstToken`, `InvocationThrottles`, client and server errors, input, output and cache token counts, `EstimatedTPMQuotaUsage`. **CloudTrail** records API calls. **Model invocation logging** (prompts and answers) is off by default.

**Cost tags:** an *application inference profile* is your own ID for a model, with tags such as team, so the bill splits by team (ex06). Add AWS Budgets alerts.

### 4.9 Azure: Microsoft Foundry and Azure OpenAI

A **Foundry resource** holds **projects**; a model is used through a **deployment** that you name. Code sends the deployment name as `model`.

```python
def make_client(credential, **kwargs):
    # In Azure use DefaultAzureCredential(): no API key to store or leak.
    token = get_bearer_token_provider(credential, "https://ai.azure.com/.default")
    return OpenAI(base_url=BASE_URL, api_key=token, **kwargs)
```

The base URL is `https://<resource>.openai.azure.com/openai/v1/`, so the normal `openai` package works. For project features use `azure-ai-projects`: `AIProjectClient(...).get_openai_client()`. New code uses the **Responses API**.

**Deployment types** (a favourite interview question):

| Type | Processed | Paying |
|---|---|---|
| Global Standard | Anywhere | Per token; gets new models first |
| Data Zone Standard | Inside a zone (US, EU, APAC) | Per token |
| Standard (regional) | Inside the Azure geography | Per token |
| Global / Data Zone / Regional Provisioned | As the name says | Reserved PTUs |
| Global Batch, Data Zone Batch | As the name says | 50% cheaper, target 24 h |
| Developer | Anywhere; evaluating fine-tuned models only, 24-hour life, no SLA | Per token |

Data at rest stays in your chosen geography; "Global" means processing can happen elsewhere.

**Claude on Foundry** has two hostings: "Hosted on Azure" and "Hosted on Anthropic infrastructure" (outside Azure). Sonnet 5.6 and Haiku 5.5 have both; Opus 5.6 only the Anthropic one. Data Zone is offered only for the US.

**Privacy:** Microsoft states prompts are not shared with other customers or OpenAI and not used to train models. Stateful features (Responses with storage, files, batch) keep data in your geography. Abuse monitoring applies; approved customers can change it.

**Guardrails** (formerly content filters) act on user input and output. Checks on tool calls and tool responses are in preview and only for agents. The risks covered are: harm categories, prompt attacks, indirect attacks (instructions hidden in documents), protected material, and in preview groundedness, PII, task adherence. The Azure OpenAI groundedness filter retires on 30 April 2027.

**Prompt caching** is automatic; recent GPT models also allow explicit breakpoints (at least 1,024 tokens) and can charge for cache writes.

### 4.10 Azure AI Search (Foundry IQ)

An **index** has fields; a query can combine keyword (BM25) and vector search (hybrid), then **semantic ranker** reranks. **Agentic retrieval** (knowledge bases and knowledge sources) lets a model split a question into sub-queries and merge results; better for complex questions, slower.

```python
def hybrid_search(client, question, vector, groups, top=5):
    results = client.search(
        search_text=question,                                        # keyword (BM25)
        vector_queries=[VectorizedQuery(vector=vector, k_nearest_neighbors=50,
                                        fields="vector")],           # vector
        filter=security_filter(groups), vector_filter_mode="preFilter",
        query_type="semantic", semantic_configuration_name="sem",    # rerank
        select=["id", "content"], top=top)
    return [(r["id"], r["@search.score"]) for r in results]
```

Permissions have two options: a **security filter** on a `group_ids` field (your app must add it to every query), or native **ACL and RBAC filtering** from sources such as SharePoint and ADLS Gen2 (check the API version). The filter is a text expression, so validate group names to stop injection (ex08).

### 4.11 Azure Machine Learning: deploy and maintain

| Piece | Meaning |
|---|---|
| Online **endpoint** | A stable URL with authentication |
| **Deployment** | A model version + code + environment + VM size behind it |
| Managed online endpoint | Azure runs the machines (recommended) |
| Kubernetes online endpoint | Runs on your AKS or Arc cluster |
| Batch endpoint | Offline scoring jobs |
| `score.py` | `init()` loads once, `run()` answers each request |

Release safely: create `green` beside `blue`, **mirror** (shadow) a copy of traffic to it (at most 50%), then move a small share, then all.

```python
    ep.mirror_traffic = {"green": 10}      # copy 10% of requests; callers never see green
    client.online_endpoints.begin_create_or_update(ep).result()
    # ...compare logs, then:
    ep.mirror_traffic, ep.traffic = {}, {"blue": 90, "green": 10}
    client.online_endpoints.begin_create_or_update(ep).result()
```

Two traps the example guards against. A scoring endpoint does not know the end user, so `score.py` serves only documents that everyone may read. And register the model **file**: a registered folder keeps its folder name under `AZUREML_MODEL_DIR`, so the script would not find the file.

**Maintain:** autoscale with Azure Monitor rules; use at least 3 instances for availability; keep 20% extra VM quota for upgrades on some VM sizes; collect inputs and outputs and run **model monitoring** (data drift, prediction drift, data quality, performance). ex09 turns on payload logging (`request`, `response`); for tables that monitoring can read directly, log with the `Collector` class from `azureml-ai-monitoring`. Also register every model version; keep the deployment in YAML or SDK code in Git. MLflow models deploy without a scoring script. SDK v1 support ended on 30 June 2026: use v2.

### 4.12 Other Azure services you will hear

| Service | Use |
|---|---|
| Foundry Agent Service | Prompt agents (configuration) or hosted agents (your container: Agent Framework, LangGraph and others) |
| Azure Functions, Flex Consumption | Serverless; an HTTP response must start within 230 s |
| Container Apps | Containers without managing Kubernetes; serverless GPUs |
| AKS with the AI toolchain operator (KAITO) | Self-host open models with vLLM |
| API Management "AI gateway" | Token limits per consumer, load balancing across deployments, central logging |
| Key Vault | Secrets you cannot replace with identity |
| Azure Monitor | `AzureOpenAIRequests` (split by status code), time to response, token counts, PTU utilisation (at 100% you get 429) |

An HTTP function in the Python v2 model (`code/ex16_azure_function.py`, handler **run offline**, not deployed). Choose Functions for short, spiky work; Container Apps for long requests or your own container.
```python
@app.route(route="ask", methods=["POST"], auth_level=func.AuthLevel.FUNCTION)
def ask(req: func.HttpRequest) -> func.HttpResponse:
```

**Roles:** Foundry User, Foundry Project Manager, Foundry Owner, Foundry Account Owner (older names started "Azure AI"). For only calling Azure OpenAI, the v1 API page names "Cognitive Services OpenAI User". For Foundry project work use the Foundry roles; the RBAC page says not to assign other "Cognitive Services" roles there.

### 4.13 Google Cloud

Vertex AI is now called **Gemini Enterprise Agent Platform**. Google's documentation site was blocked here, so product names in this section come from search results, SDK READMEs and the Terraform provider docs. Verify them before an interview.

| Need | Google piece |
|---|---|
| Models | Gemini; other vendors (including Claude) and open models through Model Garden |
| SDK | `google-genai` with `enterprise=True` (env `GOOGLE_GENAI_USE_ENTERPRISE`) |
| RAG | RAG Engine, Agent Search (was Vertex AI Search), Vector Search (version 2.0 is now called Agent Retrieval; search only) |
| Agents | Agent Development Kit (ADK), deployed to Agent Runtime, Cloud Run or GKE |
| Safety | Model Armor, model safety filters |
| Custom models | Training, model registry, endpoints |
| Containers | Cloud Run (simplest), GKE (Kubernetes) |
| Data | BigQuery, Cloud Storage |
| Identity | IAM roles given to service accounts |

For least privilege, `terraform/google` gives the app a custom role with only `aiplatform.endpoints.predict` (the broad "Vertex AI User" role can also create and delete resources), plus `roles/modelarmor.user` to use Model Armor templates. Both names were checked by web search only.

```python
def make_client(**kwargs):
    # In Google Cloud, leave out `credentials`: the SDK uses the service account.
    return genai.Client(enterprise=True, project="acme-project", location=LOCATION, **kwargs)
```

The SDK README says the newer Interactions API is now the standard interface and `generate_content` is legacy but supported. ex10 uses `generate_content` because most existing code and interview questions do. Model names come from environment variables, because they change quickly.

### 4.14 Databricks and PySpark for GenAI

A **lakehouse** keeps files in cloud storage with table features (**Delta Lake**: transactions, history, updates). **Unity Catalog** controls who can access tables, files, models and functions, with three-part names `catalog.schema.name`.

**PySpark** is Python for Spark, which splits work across many machines. For GenAI you use it to prepare documents.

```mermaid
flowchart LR
    A[Bronze: raw files] --> B[Silver: clean, dedupe, mask PII]
    B --> C[Gold: chunks + metadata]
    C --> D[Embed only changed chunks]
    D --> E[(Delta table)]
    E --> F[AI Search index, synced]
```

| Spark idea | Why an interviewer asks |
|---|---|
| Lazy evaluation | Transformations build a plan; an *action* (`count`, `write`) runs it |
| Partition | One slice of data, one task |
| Shuffle | Moving data between machines (joins, `groupBy`): the usual slow part |
| `cache` | Keep a result you use twice |
| UDF and pandas UDF | Your Python function; the pandas version works on batches (faster, and good for model calls) |
| Data skew | One key has most rows, so one task runs for ever |
| Broadcast join | Send a small table to every worker to avoid a shuffle |

The heart of ex11: embed only what changed, then `MERGE`.

```python
    old = spark.read.format("delta").load(path).select("chunk_id", "chunk_hash")
    changed = new_chunks.join(old, ["chunk_id", "chunk_hash"], "left_anti")
    changed = changed.withColumn("vector", embed("chunk")).localCheckpoint()
```

The hash covers the text **and the groups**, so a permission change also updates the index. The local run gave: day 1 embedded 8 chunks, a rerun embedded 0, day 2 (one price changed, one document removed) embedded 1. Deletes work here because each load is a **full snapshot**; with change-only feeds you need delete events.

**Pipelines and jobs.** *Lakeflow pipelines* (Spark Declarative Pipelines, formerly Delta Live Tables) let you declare tables and quality rules and Databricks runs them. *Lakeflow Jobs* schedule tasks. Deploy them from Git with **Declarative Automation Bundles** (`databricks.yml`).

**MLflow** records experiments, packages models, keeps a registry, traces calls and evaluates. In Unity Catalog there are no "stages"; you move an **alias** such as `champion`:

```python
        client = MlflowClient()
        client.set_registered_model_alias(NAME, "champion",
                                          info.registered_model_version)
        model = mlflow.pyfunc.load_model(f"models:/{NAME}@champion")
```

The local run scored `cites_expected` 0.67 and `no_salary_leak` 1.00. The failing case is real: staff asked about salary bands, and the agent quoted an unrelated policy because it has no refusal path. Nothing leaked, but it should have said "I don't know". This is what evaluation is for.

**Model Serving** gives REST endpoints on serverless CPU or GPU, with traffic split between versions. Scale to zero saves money, but Databricks does not recommend it for production because of cold starts. **Foundation Model APIs** give hosted models with pay-per-token, provisioned throughput or batch (`ai_query` in SQL). **Unity Gateway** adds rate limits, budgets, fallbacks and safety policies.

**AI Search** builds an index from a Delta table (turn on `delta.enableChangeDataFeed`). A *Delta Sync* index follows the table; a *direct access* index is written by you. It supports hybrid search and reranking. The docs say **row and column permissions are not supported**: filter in your app. Filter syntax depends on the endpoint type: a **standard** endpoint takes a dictionary; a **storage-optimized** endpoint takes an SQL-like string and applies it **after** fetching candidates, so a strict filter can return nothing.

The primary key must be unique. ex13 uses one row per chunk and group (make it by exploding the `groups` column that ex11 writes), then removes duplicates:

```python
    index = search.get_index(endpoint_name="rag-search", index_name=INDEX)
    # Standard endpoint: a filter dictionary, and a list means "any of these".
    reply = index.similarity_search(
        query_text=question, columns=["chunk_id", "chunk"], query_type="hybrid",
        filters={"acl_group": allowed_groups(groups)}, num_results=10, disable_notice=True)
    # A chunk that two of the user's groups may read comes back twice: keep one.
    unique = {row[0]: row for row in reply["result"]["data_array"]}
    return list(unique.values())[:5]
```

**Agents on Databricks** are now under **Agent Bricks**; the `ResponsesAgent` interface in ex12 is how you package your own. For new agents the docs now recommend the Agent Bricks CLI, which deploys to Databricks Apps; serving a registered model (ex12, ex13) is still common in existing work.

**Trap:** ex12 reads `groups` from `custom_inputs`. Anyone allowed to query that endpoint could send `["hr"]`. Let only your backend's service principal query it, or pass the user's own identity through.

### 4.15 Supporting services that come up in design interviews

| Job | AWS | Azure | Google | Choose when |
|---|---|---|---|---|
| Work queue | **SQS** (+ dead-letter queue) | Service Bus | Pub/Sub | Ingest must survive spikes and retries |
| Workflow | **Step Functions** | Durable Functions, Logic Apps | Workflows | Several steps with retries and failure paths |
| Events | EventBridge | Event Grid | Eventarc | "A file changed, so re-index it" |
| Chat history, state | **DynamoDB** (with TTL) | Cosmos DB | Firestore | Fast lookup by user and session |
| Secrets | **Secrets Manager** | Key Vault | Secret Manager | A third-party key that a role cannot replace |
| Container images | ECR | Container Registry | Artifact Registry | Any container deploy |
| Read scans and PDFs | Textract, Bedrock Data Automation | Document Intelligence | Document AI | Text is inside images or tables |
| Batch data jobs | Glue, EMR | Data Factory, Databricks | Dataflow, Dataproc | Large transforms outside the app |
| API front door | API Gateway | API Management | Apigee | Login, rate limits, routing |

The Azure and Google names in this table are general knowledge, not checked for this chapter. The bold AWS services run offline in ex15; the others have no example here.

The two rules interviewers look for in a queue worker: a message can arrive twice, so processing must be safe to repeat; and report only the failed messages, so one bad file does not redo the whole batch.

```python
    failed = []
    for record in event["Records"]:
        try:
            ingest(json.loads(record["body"])["key"])
        except Exception:                      # one bad file must not fail the batch
            log.warning("ingest failed for message %s", record["messageId"])
            failed.append({"itemIdentifier": record["messageId"]})
    return {"batchItemFailures": failed}
```

### 4.16 Search inside a data warehouse: Snowflake and BigQuery
Job posts name both. Choose warehouse search when the documents and their permissions already live there and volume of queries is modest; choose a search service or vector database for a user-facing app with tight latency.

| | Snowflake | BigQuery |
|---|---|---|
| Search | Cortex Search: a managed hybrid search service over a table | `VECTOR_SEARCH` over an embedding column, with an optional vector index |
| Filter | Only on declared `ATTRIBUTES` columns | SQL, plus the warehouse's access controls |

`code/warehouse_search.sql`, **NOT RUN** (no accounts; syntax from search results, check the reference):
```sql
CREATE OR REPLACE CORTEX SEARCH SERVICE policy_search
  ON chunk_text ATTRIBUTES department
  WAREHOUSE = app_wh TARGET_LAG = '1 hour'
  AS SELECT chunk_text, department, source FROM policy_chunks;
```

## 5. Production

### 5.1 Reference architecture (AWS version)

```mermaid
flowchart LR
    U[Staff] --> CF[Company network / VPN]
    CF --> ALB[Internal load balancer] --> ECS[ECS service, task role]
    ECS -->|private endpoint| BR[Bedrock: in. profile + guardrail]
    ECS -->|private| VS[(Vector store)]
    S3[(S3 documents)] --> ING[Ingest job] --> VS
    ECS --> CW[CloudWatch, traces]
```

For Azure swap in Container Apps, Foundry with a private endpoint, and AI Search. For Google: Cloud Run, Gemini, Vector Search.

### 5.2 Scale and quotas

- Quotas are per model, region and account. Ask for increases **before** launch.
- Bedrock reserves input plus `maxTokens` against your quota when a request starts, and Sonnet 5.6 output tokens count **10 times**. A huge `maxTokens` causes throttling you do not expect. Cache reads do not count against the token quota; cache writes do.
- On 429: respect `retry-after`, back off with random delay, queue background work, and have a fallback model or region that your residency rules allow.
- Example load check: 440,000 requests of 6,000 input and 500 output tokens, spread over 22 days of 9 hours, average about 3,700 input and 310 output tokens a second. Peaks will be higher.

### 5.3 Cost

Run `ex06`. **All prices in it are made-up examples** (input $2, cached $0.20, output $10 per million tokens).

| Scenario (440,000 requests) | Example monthly cost |
|---|---|
| 6,000 input, 500 output tokens | $7,480 |
| 60% of input read from cache | $4,629 |
| Half the context sent | $4,840 |
| Two example GPUs always on | $2,190 |

The GPU line looks cheapest, but it is a different (open) model, you must prove two GPUs carry the peak with acceptable quality, and it excludes staff time. Cache-write charges are not included.

Order of cost work: **measure per request → shorten context → cache → use a smaller model for easy questions → batch offline work → only then commit to capacity.** Also count the quiet costs: vector store, always-on endpoints, logs, private endpoints.

### 5.4 Latency

Measure time to first token and total time, p50 and p95. Levers: stream; lower `effort`; shorter context; fewer chunks after reranking; same region for app, index and model; parallel tool calls; priority tier or reserved capacity where the model offers it (4.1); no scale-to-zero on the user path.

### 5.5 Monitoring

| Watch | Why |
|---|---|
| Errors and throttles | Availability |
| Latency p95, time to first token | User experience |
| Tokens and cost per request and per team | Budget |
| Guardrail and permission blocks | Attacks or bad rules |
| Sampled quality scores (chapter 6) | Models and documents change |
| Model retirement dates | A deployment can stop working |

On model retirement: Azure lists dates. For example `gpt-4.1-mini` is deprecated and retires on 14 April 2027. Keep an evaluation set so you can switch models with evidence.

### 5.6 Security and private networking

| Control | AWS | Azure | Google (general knowledge, not checked) |
|---|---|---|---|
| Private path to the model | Interface VPC endpoint (PrivateLink) for `bedrock-runtime` (and `bedrock-agent-runtime` for Knowledge Base `Retrieve`) | Private endpoint + private DNS zones | Private Service Connect |
| Turn off public access | The public endpoint stays; deny calls in IAM or SCP unless `aws:SourceVpce` is your endpoint | `public_network_access` disabled | VPC Service Controls perimeter |
| Turn off keys | Use roles; avoid Bedrock API keys in production | `local_auth` disabled | Service accounts, no key files |
| Own encryption key | KMS | Customer-managed key | CMEK |

Traps: private DNS not set up (the app silently uses the public address or fails); only one of the DNS zones created (Foundry needs `openai`, `cognitiveservices` and `services.ai` names); the endpoint policy left at its default, which allows everything; a `global.` profile used inside a locked-down India design.

### 5.7 Data residency in India

Residency = where data is stored and processed. India's Digital Personal Data Protection Act and sector rules (for example RBI for payment data) may apply. **This is not legal advice**: ask the compliance team which rule applies, then map it.

| Platform | What was found (26 December 2026) |
|---|---|
| Bedrock, Claude Sonnet 5.6 and Haiku 5.5 | `in.` profile keeps processing in Mumbai and Hyderabad. No in-region option in India (Haiku 5.5 has one only in London) |
| Bedrock embeddings | Titan Text Embeddings V2 runs in-region in Mumbai and Hyderabad |
| Bedrock Guardrails | Standard tier can leave India (see 4.3) |
| AgentCore harness | Available in Mumbai |
| Azure OpenAI, `southindia` | Newest GPT models are Global or APAC Data Zone, and both can process outside India. Per-token **regional** chat deployments list only gpt-4o and gpt-4.1-mini, both deprecated (retire 14 April 2027) |
| Azure OpenAI, regional provisioned | Includes gpt-5-mini, gpt-5.1, gpt-5.4-mini; you pay for PTUs (gpt-5-mini minimum 25) |
| Claude on Azure | Global Standard, or a US data zone: no option that keeps processing in India |
| Google Cloud | Regional processing only for listed models and regions (search only) |
| Databricks on Azure | `centralindia` has many features, but pay-per-token models, Knowledge Assistant and many AI functions there need **cross-geo processing** turned on, so data leaves India; `southindia` has very few |

So on Azure, "stay in India" with a new model may be impossible or expensive. Say this early in a design. Also check logs, backups, monitoring tools and support access, not only the model call.

### 5.8 Infrastructure as code (Terraform)

You write resources; `plan` shows changes; `apply` makes them; **state** records what exists. Keep state in a locked, encrypted remote store: it can contain secrets. Use modules and one set of variables per environment. The clouds' own tools are below.

```hcl
resource "azurerm_cognitive_account" "foundry" {
  name                          = "acme-foundry"
  location                      = azurerm_resource_group.rag.location
  resource_group_name           = azurerm_resource_group.rag.name
  kind                          = "AIServices"
  sku_name                      = "S0"
  custom_subdomain_name         = "acme-foundry"
  project_management_enabled    = true
  local_auth_enabled            = false # Entra ID only, no keys
  public_network_access_enabled = false
  identity { type = "SystemAssigned" }
}
```

`terraform/` has one folder per cloud. AWS: endpoint with its own policy, guardrail, call logs, an S3 Vectors index. Azure: Foundry and Search with private endpoints, DNS zones linked to the network, and an app identity with two roles. Google: a service account with narrow roles and a Model Armor template. They are teaching samples, not a full deployment (no app, no login, one subnet).

Each passed `validate` and a `terraform test` with a mocked provider. When the Azure test was tried with keys turned on, it failed with "API keys must be off". So rules like this can run in CI (the automatic checks on every change).

**CloudFormation, AWS CDK and Bicep.** Interviewers expect you to read them and say when you would use each.

| Tool | What it is | Choose it when | State |
|---|---|---|---|
| **CloudFormation** | AWS's own templates in YAML or JSON | AWS only, plain declarative files, a company standard | Kept by AWS as a **stack**; a failed update rolls back by default |
| **AWS CDK** | Python, TypeScript and others that generate CloudFormation | AWS only, developers want loops, functions and tests | Same stacks |
| **Bicep** | Azure's language, compiled to ARM JSON | Azure only | Azure holds it; no state file |
| **Terraform** | One language for many providers | Several clouds or other services | A state file you must protect |

`code/iac/cloudformation.yaml` (excerpt): a private documents bucket that survives stack deletion, and an app role for one model.
```yaml
  Docs:
    Type: AWS::S3::Bucket
    DeletionPolicy: Retain          # deleting the stack keeps the documents
```
The same in CDK (`iac/cdk_app.py`). `grant_read` writes the least-privilege S3 policy for you:
```python
role = iam.Role(self, "AppRole", assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"))
docs.grant_read(role)
```
Bicep (`iac/main.bicep`):
```bicep
  properties: {
    disableLocalAuth: true            // Entra ID only, no keys
    publicNetworkAccess: 'Disabled'
  }
```
**Run offline on 27 December 2026:** `cfn-lint` passed on the template and on the CDK output, `pytest iac/test_iac.py` passed 2 tests, and `bicep build` compiled the file. **NOT DEPLOYED:** none of this proves AWS or Azure will accept it. Commands with an account: `aws cloudformation deploy --template-file cloudformation.yaml --stack-name rag --capabilities CAPABILITY_IAM`; `cdk diff` then `cdk deploy`; `az deployment group what-if -g <group> -f main.bicep`, then `create`. Read the preview first: some changes **replace** a resource.

**Drift** (someone edits a resource by hand) is a common interview question: CloudFormation has drift detection, Terraform shows it in `plan`, Bicep users run `what-if`.

### 5.9 Choosing between clouds

Honest answer: **use the cloud where the company's data, identity and contracts already are.** Then check:

| Question | Why it decides |
|---|---|
| Is the model you need there, in your region, with the processing type you need? | Often the real blocker |
| Where does the data live? | Moving data costs money and approval |
| What does the team already run? | Operations matter more than features |
| Existing discounts or committed spend? | Changes the real price |
| Lock-in you can accept? | Keep your prompts, evaluation set and retrieval code portable |

Multi-cloud doubles identity, network, monitoring and testing work. Do it for a clear reason: a model only one cloud has, a customer contract, or disaster recovery. A gateway with one interface (chapter 12) makes switching easier.

## 6. Code

| File | What | How checked |
|---|---|---|
| `ex01_bedrock_converse.py` | Converse, tools, guardrail, errors, stream | Run offline (Stubber) |
| `ex02_bedrock_kb_guardrails.py` | Retrieve with filter, create and apply guardrail | Run offline (Stubber) |
| `ex03_vector_stores.py` | S3 Vectors, OpenSearch | Run offline |
| `ex04_lambda_handler.py` | Lambda handler | Run offline |
| `ex05_sagemaker.py` | Endpoint, canary, autoscale | Run offline (Stubber) |
| `ex06_iam_cost_monitoring.py` | IAM, cost, alarms, tags, batch | Run offline |
| `ex07_azure_openai.py` | v1 API, identity, retry, filter | Run offline (fake HTTP) |
| `ex08_azure_search.py` | Index, hybrid, security filter | Run offline (fake HTTP) |
| `ex09_azure_ml.py`, `azureml/` | Endpoint YAML, scoring script, release | Built and run locally |
| `ex10_google.py` | google-genai tool loop, embeddings | Run offline (fake HTTP) |
| `ex11_spark_pipeline.py` | PySpark + Delta | **Run locally** |
| `ex12_mlflow.py`, `mlflow_agent.py` | Package, register, serve, evaluate | **Run locally** |
| `ex13_databricks.py`, `databricks.yml` | Serving, AI Search, bundle | Run offline (fake HTTP) |
| `ex14_containers.py`, `k8s.yaml` | ECS, EKS | Run offline |
| `ex15_aws_app_services.py` | SQS, DynamoDB, Secrets Manager, Step Functions | Run offline (Stubber) |
| `terraform/` | AWS, Azure, Google | validate + mocked test |
| `iac/` | CloudFormation, CDK, Bicep | cfn-lint, 2 tests, bicep build |
| `ex16_azure_function.py` | Azure Functions handler | Run offline |
| `warehouse_search.sql` | Snowflake, BigQuery | NOT RUN |

`test_examples.py` runs every example and tests the protection rules: **23 passed** (about 4 minutes, mostly Spark and MLflow). Setup is in `code/README.md`.

An offline check proves that names and types of the request are accepted by the SDK. A fake HTTP reply proves even less: only that your code handles that shape. Real IAM, quotas, model access and behaviour can only be tested in an account.

## 7. Failures and debugging

| Symptom | Likely cause | Fix |
|---|---|---|
| `AccessDeniedException` on Bedrock | Policy misses the profile or a destination region; SCP; Marketplace permission | Add all ARNs; check CloudTrail |
| `ValidationException` "on-demand throughput isn't supported" or model unavailable | Used the base model ID, wrong region, or retention mode | Use an inference profile ID; check the model card |
| `ThrottlingException`, HTTP 429 | TPM/RPM quota; large `maxTokens` | Back off; lower `maxTokens`; request quota |
| 400 about thinking blocks | Edited or dropped a previous reasoning block | Replay turns unchanged |
| Answers cut off | `max_tokens` stop reason | Raise the limit, or ask for shorter output |
| 504 or 503 after about 30 seconds | API Gateway timeout | REST API with streaming, or make the job asynchronous |
| A document's hidden instruction is obeyed | Guardrail did not check the tool result | Call `ApplyGuardrail` on retrieved text; limit what tools can do |
| ECS task never starts, secret error | Execution role cannot read the secret | Grant `secretsmanager:GetSecretValue` to the execution role |
| SQS message processed again and again | Handler fails on one bad item | Partial batch response and a dead-letter queue |
| Azure 404 "deployment not found" | Model name used instead of deployment name; wrong resource | Use the deployment name |
| Azure 401/403 with identity | Missing role, or wrong token scope | Assign the role; wait a few minutes |
| Works on laptop, fails in the VNet/VPC | DNS or security group | Resolve the host name from inside; open 443 |
| Retrieval returns nothing for one user | Group filter or metadata missing | Log the filter (not the content); check ingest |
| Deleted document still answered | Index not synced or deletes not handled | Reconcile; test deletes |
| Spark job stuck at the last task | Data skew | Repartition, split the hot key, broadcast the small side |
| Spark "Python worker" errors | Driver and workers use different Python | Set `PYSPARK_PYTHON` |
| First request very slow | Cold start (scale to zero) | Keep a minimum running |

Debug order: identity → network → quota → request shape → data → model.

## 8. Interview questions with model answers

### Conceptual

**Q1. Bedrock or SageMaker?**
Bedrock is an API to hosted models plus RAG, guardrails and agents; no servers. SageMaker AI is for training, fine-tuning and hosting my own models on instances I choose. I start with Bedrock and move to SageMaker when I need a custom model, a special serving stack, or cost at steady high volume justifies it.

**Q2. What is a cross-region inference profile, and what is the risk?**
An ID that lets Bedrock route a request to one of several regions for more capacity. Geographic profiles stay in one geography; global ones can go anywhere and are a bit cheaper. The risk is residency and permissions: the policy and SCPs must cover every destination, and a global profile breaks an India-only rule.

**Q3. Global, Data Zone and regional deployments on Azure?**
They differ in where processing happens: anywhere, inside a zone such as APAC, or inside the Azure geography. Data at rest stays in the geography in all cases. Global gets new models first and most quota; regional has fewer models.

**Q4. How do you stop one user seeing another's documents?**
Identity from the login token, groups resolved server side, a filter applied inside the search, and leak tests in CI. Never a group sent by the client, never a prompt instruction as the only control. Also check caches and logs, which can leak too.

**Q5. How does a service authenticate without keys?**
It takes a role (AWS), a managed identity (Azure) or a service account (Google). The platform gives short-lived tokens. I grant only the actions and resources needed.

**Q6. What is provisioned throughput and when do you buy it?**
Reserved model capacity billed by time. Buy it when traffic is steady and high, latency must be predictable, or residency needs a regional provisioned type. Size from measured tokens, and compare with on-demand at the real utilisation.

**Q7. What happened to Bedrock Agents?**
It became Bedrock Agents Classic and closed to new customers on 30 July 2026. New work goes to AgentCore: a managed harness, or your own agent code on AgentCore Runtime. Models, Knowledge Bases and Guardrails are unaffected.

**Q8. What does MLflow give you on Databricks?**
Experiment tracking, packaging, a Unity Catalog registry with aliases, tracing and evaluation. I promote by moving an alias, and roll back by moving it back.

### Coding

**Q9. Call a model with a tool and handle the loop.**
Send messages with tool definitions; while the stop reason is `tool_use`, append the model message unchanged, run the tool with server-side permissions, append the result, call again; cap the turns; handle other stop reasons. See `answer()` in ex01.

**Q10. Write retry logic for throttling.**
First use the SDK's retries (`botocore` adaptive mode, `openai` `max_retries`). If writing my own: retry only 429 and 5xx, exponential delay with random jitter, honour `retry-after`, cap attempts and total time, and make tool actions idempotent (safe to repeat).

**Q11. PySpark: embed only new or changed chunks.**
Hash text plus permissions; left anti-join with the existing table on ID and hash; embed the result in a pandas UDF in batches; `MERGE` updates and inserts; delete IDs missing from a full snapshot.

### System design

**Q12. Design a RAG assistant for a bank on AWS, data in India.**
Clarify users, documents, permissions, latency, budget. Ingest: S3, a job that parses and chunks, Titan embeddings in Mumbai, OpenSearch Serverless or Aurora pgvector with group metadata. Serve: internal load balancer, ECS with a task role, filter then retrieve then rerank, Claude through the `in.` profile, guardrail (Classic tier if checks must stay in India, and state the language limit; otherwise add my own checks), with `ApplyGuardrail` on retrieved text if it comes back as a tool result. Private endpoints, invocation logs with expiry and restricted access, CloudWatch alarms, evaluation gate in CI, Terraform. State the open risks: quota, retention mode, Hindi safety coverage.

**Q13. Serve 50 requests a second on Azure with a budget.**
Estimate tokens per second. Compare Standard quota with PTUs at that load. API Management in front for token limits per team and fallback across deployments. Cache stable prefixes, route easy questions to a smaller model, batch offline work. Alarms on 429 and cost per request. Load test before launch.

### Scenario

**Q14. The bill doubled in a week. What do you do?**
Split cost by model, team and token type. Look for more requests, longer context (retrieval returning more), agent loops, retries, a model change, lost cache hits, or a forgotten endpoint. Fix the cause, then add a per-team limit and an alarm.

**Q15. The app gets `AccessDeniedException` only sometimes.**
With a cross-region profile, routing differs per request. A destination region is missing from the IAM policy or blocked by an SCP. Check CloudTrail's inference region and allow every destination.

**Q16. Your model is being retired in 60 days.**
List where it is used; run the evaluation set on candidates; compare quality, latency, cost, region; adjust prompts; shadow then canary; keep rollback until the old date.

**Q17. The customer says nothing may leave India, and wants the newest GPT model.**
Check the region table. On 26 December 2026 the newest GPT models in `southindia` were Global or APAC Data Zone, and both can process outside India, so I cannot promise both. Options: an older regional model, regional provisioned capacity, a model with an India profile on another cloud, or an open model self-hosted in India. The customer's compliance team decides.

**Q18. You attached a guardrail in Converse. Is your RAG app safe from instructions hidden in documents?**
No. The guardrail does not check tool results. I screen retrieved text with `ApplyGuardrail`, keep tools read-only or behind approval, enforce permissions in code, and test with poisoned documents. None of this is complete protection.

**Q19. ECS task role or execution role: which one needs the database secret?**
If the task definition injects it, the execution role, because ECS fetches it before the app starts. If the code calls Secrets Manager itself, the task role.

## 9. Exercises and revision sheet

### Exercises

1. Add a "no answer" path to `mlflow_agent.py` so `cites_expected` handles the salary question. Change one thing and report both scores.
2. In ex11, change only a document's groups. How many chunks are embedded again? Is that right? How could you avoid the embedding cost?
3. Extend `app_policy` for an embedding model that runs in-region. Test there is no `*`.
4. Add a Terraform test that fails if the endpoint security group allows traffic from outside the VPC. Break the rule once to see the test fail.
5. Draw the Azure and Google versions of the architecture in 5.1.
6. Price your own project with today's official price page, using measured tokens.

### One-page revision

- **AWS:** Bedrock (Converse, profiles, Knowledge Bases, Guardrails, AgentCore), SageMaker AI (your models), Lambda (30 min), ECS/EKS, S3, S3 Vectors/OpenSearch, SQS, Step Functions, DynamoDB, Secrets Manager, IAM roles, CloudWatch/CloudTrail.
- **Guardrail gap:** Converse does not check tool results.
- **Azure:** Foundry, Azure OpenAI v1 API, deployment types, Foundry IQ (AI Search) with security filters, Azure ML blue/green and mirror, Entra ID, API Management, Monitor.
- **Google:** Agent Platform (ex Vertex AI), `google-genai`, RAG Engine, Vector Search, ADK, Cloud Run, Model Armor.
- **Databricks:** Delta + Unity Catalog, PySpark, Lakeflow, MLflow aliases, Model Serving, AI Search, Unity Gateway.
- **Always:** identity not keys; filter before retrieval; private endpoints; know where data is processed; quotas and 429; measure tokens; canary with rollback; IaC.

## 10. Sources (accessed 26 December 2026)

| Source | How checked |
|---|---|
| docs.aws.amazon.com: Bedrock user guide (endpoints, model cards, Converse, guardrails with Converse, inference profiles, tiers, Provisioned Throughput, quotas, data retention, abuse detection, Knowledge Bases, Guardrails, Agents Classic, metrics, invocation logging, VPC endpoints) | Opened |
| docs.aws.amazon.com: SageMaker AI, Lambda limits and streaming, API Gateway (REST and HTTP quotas), ECS and its execution role, EKS Pod Identity, OpenSearch Serverless, S3 Vectors, Kendra, Q Business, App Runner | Opened |
| learn.microsoft.com/azure: Foundry (deployments, regions, retirements, v1 API, guardrails, RBAC, private link, Agent Service), AI Search, Azure ML, Functions, API Management, AKS | Opened |
| learn.microsoft.com/azure/databricks: Agent Bricks, AI Search, Model Serving, Unity Gateway, MLflow registry, pipelines, bundles, region support | Opened |
| github.com/googleapis/python-genai and GoogleCloudPlatform READMEs, ADK docs, Terraform google provider docs | Opened |
| Google Cloud product renames, data residency, IAM permission and Model Armor role (docs.cloud.google.com) | Search only (site blocked) |
| Azure and Google names in table 4.15; Google column in 5.6 | General knowledge, not checked |
| docs.databricks.com, registry.terraform.io, developer.hashicorp.com | Not opened (blocked) |
| Installed SDKs (boto3 1.45.8, openai 3.76.1, google-genai 3.12.0 and others in `requirements.txt`) | Request shapes checked by running the code |
| India's DPDP Act and RBI rules | Not opened; named only, confirm with compliance |
