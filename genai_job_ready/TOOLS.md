# Tools, technologies and techniques

Every entry was checked against the files on 27 December 2026: the name occurs in the chapter shown, and the example file exists. The status was assigned by reading each chapter and its code notes; it is not a new run of every example.

| Status | Meaning |
|---|---|
| run | The tool itself ran here (local, CPU, or an offline compiler or linter for templates). Some ran only in part: read the chapter |
| run offline | Our code ran against a fake or stubbed service. It shows the request shape, not real behaviour |
| NOT RUN | There is code or a command, but it did not run (account, key, GPU, gated model or server needed) |
| no example | Explained or named only |

Count: 271 entries; run 165, run offline 36, NOT RUN 61, no example 9.

| Tool | What it is | Chapter and section | Status | Example |
|---|---|---|---|---|
| A2A (Agent2Agent) | Protocol for one agent to call another | [9](09_mcp_protocols/chapter.md): 4.5 Other agent protocols | run | [`ex08_a2a.py`](09_mcp_protocols/code/ex08_a2a.py) |
| a2a-sdk | A2A server and client library | [9](09_mcp_protocols/chapter.md): Tools in this chapter | run | [`ex08_a2a.py`](09_mcp_protocols/code/ex08_a2a.py) |
| Accelerate | Launches training on one or many devices | [10](10_fine_tuning/chapter.md): Tools in this chapter | run | [`ex17_distributed.py`](10_fine_tuning/code/ex17_distributed.py) |
| Adaptive RAG | Router picks the retrieval path per question | [5](05_rag/chapter.md): 4.14 Adaptive RAG | run | [`ex05_loops.py`](05_rag/code/ex05_loops.py) |
| AG-UI, Agent Client Protocol, AP2 | Protocols for UI, editor and payments edges | [9](09_mcp_protocols/chapter.md): 4.5 Other agent protocols | NOT RUN |  |
| Agent evaluation (trajectory, pass@k) | Score steps and final state over repeated runs | [6](06_evaluation/chapter.md): 4.7 Agent evaluation | run | [`ex06_agent_eval.py`](06_evaluation/code/ex06_agent_eval.py) |
| Agent loop, ReAct, plan-and-execute, reflection | Patterns for tool-using agents | [7](07_agents/chapter.md): 2.2 The loop | run | [`patterns.py`](07_agents/code/patterns.py) |
| Agent Skills | Folder of instructions an agent loads when needed | [9](09_mcp_protocols/chapter.md): 4.6 Agent Skills | run | [`ex09_skills.py`](09_mcp_protocols/code/ex09_skills.py) |
| Agentic RAG | An agent decides what to search and when | [5](05_rag/chapter.md): 4.15 Agentic RAG | run | [`ex05_loops.py`](05_rag/code/ex05_loops.py) |
| AI coding tools (Claude Code, Cursor, Copilot, Codex) | Agents that edit and run code in your repository | [7](07_agents/chapter.md): 4.14 AI coding tools (Claude Code, Cursor, GitHub Copilot, Codex) | NOT RUN | snippet in chapter |
| Airflow | Scheduled data pipelines | [4](04_embeddings_search/chapter.md): 4.4 Tools in this chapter | NOT RUN | [`ex13_more_tools_not_run.py`](04_embeddings_search/code/ex13_more_tools_not_run.py) |
| Alertmanager | Routes Prometheus alerts | [12](12_llmops/chapter.md): 4.6 Metrics and alerting (Prometheus, Alertmanager, Grafana) | run | [`stack/alertmanager.yml`](12_llmops/code/stack/alertmanager.yml) |
| Amazon Bedrock | AWS managed API to many models | [15](15_cloud/chapter.md): 4.1 Amazon Bedrock: models and APIs | run offline | [`ex01_bedrock_converse.py`](15_cloud/code/ex01_bedrock_converse.py) |
| Amazon Bedrock AgentCore | AWS hosting for agents, with memory and identity | [8](08_frameworks/chapter.md): 4.14 AWS: Strands Agents and Amazon Bedrock AgentCore | run offline | [`ex19_agentcore.py`](08_frameworks/code/ex19_agentcore.py) |
| Amazon Bedrock Agents Classic | Older managed agents, closed to new customers | [8](08_frameworks/chapter.md): 4.14 AWS: Strands Agents and Amazon Bedrock AgentCore | NOT RUN |  |
| Amazon Bedrock Guardrails | Managed content, PII and attack filters | [15](15_cloud/chapter.md): 4.3 Bedrock Guardrails | run offline | [`ex02_bedrock_kb_guardrails.py`](15_cloud/code/ex02_bedrock_kb_guardrails.py) |
| Amazon Bedrock Knowledge Bases | Managed RAG on AWS | [15](15_cloud/chapter.md): 4.2 Bedrock Knowledge Bases (managed RAG) | run offline | [`ex02_bedrock_kb_guardrails.py`](15_cloud/code/ex02_bedrock_kb_guardrails.py) |
| Amazon CloudWatch and CloudTrail | Metrics, alarms and API audit log | [15](15_cloud/chapter.md): 4.8 S3, IAM and monitoring | run offline | [`ex06_iam_cost_monitoring.py`](15_cloud/code/ex06_iam_cost_monitoring.py) |
| Amazon DynamoDB | Key-value store for chat history and state | [15](15_cloud/chapter.md): 4.15 Supporting services that come up in design interviews | run offline | [`ex15_aws_app_services.py`](15_cloud/code/ex15_aws_app_services.py) |
| Amazon ECS and EKS | Container and Kubernetes hosting on AWS | [15](15_cloud/chapter.md): 4.6 Compute: Lambda, ECS, EKS | run offline | [`ex14_containers.py`](15_cloud/code/ex14_containers.py) |
| Amazon S3 and S3 Vectors | Object storage and low-cost vector index | [15](15_cloud/chapter.md): 4.8 S3, IAM and monitoring | run offline | [`ex03_vector_stores.py`](15_cloud/code/ex03_vector_stores.py) |
| Amazon SageMaker AI | Host and train your own models on AWS | [15](15_cloud/chapter.md): 4.7 SageMaker AI (your own models) | run offline | [`ex05_sagemaker.py`](15_cloud/code/ex05_sagemaker.py) |
| Amazon SQS and Step Functions | Queue and workflow services | [15](15_cloud/chapter.md): 4.15 Supporting services that come up in design interviews | run offline | [`ex15_aws_app_services.py`](15_cloud/code/ex15_aws_app_services.py) |
| Amazon Textract | OCR and form extraction on AWS | [14](14_multimodal/chapter.md): 4.4 The cloud services side by side | NOT RUN | [`cloud/aws_media.py`](14_multimodal/code/cloud/aws_media.py) |
| Anthropic Claude API and SDK | Hosted Claude models | [2](02_apis_backend/chapter.md): 2.3 What a model API looks like | run offline | [`providers.py`](02_apis_backend/code/providers.py) |
| API Gateway (AWS) | Managed HTTP front door | [15](15_cloud/chapter.md): 4.6 Compute: Lambda, ECS, EKS | run offline | [`ex04_lambda_handler.py`](15_cloud/code/ex04_lambda_handler.py) |
| Argo CD | GitOps deployer for Kubernetes | [12](12_llmops/chapter.md): 4.16 Other tools job posts and interviews name | NOT RUN | [`tools/argocd-app.yaml`](12_llmops/code/tools/argocd-app.yaml) |
| Argo Rollouts | Canary and blue-green releases on Kubernetes | [12](12_llmops/chapter.md): 4.14 Kubernetes basics | NOT RUN | [`k8s/argo-rollout.yaml`](12_llmops/code/k8s/argo-rollout.yaml) |
| asyncio | Python's async runtime | [2](02_apis_backend/chapter.md): 2.4 Async, and the one mistake | run | [`ex01_async.py`](02_apis_backend/code/ex01_async.py) |
| AutoGen | Group-chat agents, archived | [8](08_frameworks/chapter.md): 4.13 AutoGen, Microsoft Agent Framework, Semantic Kernel | run | [`ex13_autogen.py`](08_frameworks/code/ex13_autogen.py) |
| AWS CDK | Python or TypeScript that generates CloudFormation | [15](15_cloud/chapter.md): 5.8 Infrastructure as code (Terraform) | run | [`iac/cdk_app.py`](15_cloud/code/iac/cdk_app.py) |
| AWS CloudFormation | AWS infrastructure templates | [15](15_cloud/chapter.md): 5.8 Infrastructure as code (Terraform) | run | [`iac/cloudformation.yaml`](15_cloud/code/iac/cloudformation.yaml) |
| AWS IAM | Who may do what on which resource | [15](15_cloud/chapter.md): 4.8 S3, IAM and monitoring | run offline | [`ex06_iam_cost_monitoring.py`](15_cloud/code/ex06_iam_cost_monitoring.py) |
| AWS Lambda | Serverless functions | [15](15_cloud/chapter.md): 4.6 Compute: Lambda, ECS, EKS | run offline | [`ex04_lambda_handler.py`](15_cloud/code/ex04_lambda_handler.py) |
| AWS Secrets Manager | Stored secrets with rotation | [15](15_cloud/chapter.md): 4.15 Supporting services that come up in design interviews | run offline | [`ex15_aws_app_services.py`](15_cloud/code/ex15_aws_app_services.py) |
| Axolotl | Training described in one YAML file | [10](10_fine_tuning/chapter.md): Tools in this chapter | NOT RUN | [`not_run/axolotl_qlora.yaml`](10_fine_tuning/code/not_run/axolotl_qlora.yaml) |
| Azure AI Content Safety | Azure harm and prompt-attack filters | [13](13_security/chapter.md): Tools in this chapter | NOT RUN | [`cloud_guardrails.py`](13_security/code/cloud_guardrails.py) |
| Azure AI Document Intelligence | Managed document extraction | [14](14_multimodal/chapter.md): 4.4 The cloud services side by side | NOT RUN | [`cloud/azure_google.py`](14_multimodal/code/cloud/azure_google.py) |
| Azure AI Search | Hybrid search with rerank and filters | [15](15_cloud/chapter.md): 4.10 Azure AI Search (Foundry IQ) | run offline | [`ex08_azure_search.py`](15_cloud/code/ex08_azure_search.py) |
| Azure API Management | Gateway with token limits | [15](15_cloud/chapter.md): 4.12 Other Azure services you will hear | NOT RUN |  |
| Azure Container Apps and AKS | Containers and Kubernetes on Azure | [15](15_cloud/chapter.md): 4.12 Other Azure services you will hear | NOT RUN |  |
| Azure Functions | Serverless functions on Azure | [15](15_cloud/chapter.md): 4.12 Other Azure services you will hear | run offline | [`ex16_azure_function.py`](15_cloud/code/ex16_azure_function.py) |
| Azure Key Vault | Azure secret store | [15](15_cloud/chapter.md): 4.12 Other Azure services you will hear | NOT RUN |  |
| Azure Machine Learning | Deploy and maintain your own model | [15](15_cloud/chapter.md): 4.11 Azure Machine Learning: deploy and maintain | run offline | [`ex09_azure_ml.py`](15_cloud/code/ex09_azure_ml.py) |
| Azure OpenAI and Microsoft Foundry | Hosted models in Azure | [15](15_cloud/chapter.md): 4.9 Azure: Microsoft Foundry and Azure OpenAI | run offline | [`ex07_azure_openai.py`](15_cloud/code/ex07_azure_openai.py) |
| Bicep | Azure infrastructure language | [15](15_cloud/chapter.md): 5.8 Infrastructure as code (Terraform) | run | [`iac/main.bicep`](15_cloud/code/iac/main.bicep) |
| BigQuery vector search | Nearest-neighbour search inside the warehouse | [15](15_cloud/chapter.md): 4.16 Search inside a data warehouse: Snowflake and BigQuery | NOT RUN | [`warehouse_search.sql`](15_cloud/code/warehouse_search.sql) |
| bitsandbytes | 4 and 8-bit layers for QLoRA | [10](10_fine_tuning/chapter.md): Tools in this chapter | run | [`ex04_lora_sft.py`](10_fine_tuning/code/ex04_lora_sft.py) |
| BM25 (rank-bm25, bm25s) | Keyword ranking | [4](04_embeddings_search/chapter.md): 2.8 BM25: keyword ranking from first principles | run | [`ex09_vector_dbs.py`](04_embeddings_search/code/ex09_vector_dbs.py) |
| Braintrust | Hosted evaluation experiments | [6](06_evaluation/chapter.md): 4.11 Evaluation libraries | run | [`tool_eval_libs.py`](06_evaluation/code/tool_eval_libs.py) |
| Cedar | Authorization policy language | [13](13_security/chapter.md): 4.3 Permissions and multi-tenancy | run | [`authz_cedar.py`](13_security/code/authz_cedar.py) |
| Celery | Background job queue | [2](02_apis_backend/chapter.md): 4.10 Queues and durable jobs | run | [`tool_celery.py`](02_apis_backend/code/tool_celery.py) |
| Chroma | Embedded vector database | [4](04_embeddings_search/chapter.md): 4.3 Vector stores compared | run | [`ex09_vector_dbs.py`](04_embeddings_search/code/ex09_vector_dbs.py) |
| Chunking | Split documents for retrieval | [5](05_rag/chapter.md): 3 How it works, step by step | run | [`ex01_chunking.py`](05_rag/code/ex01_chunking.py) |
| Claude Agent SDK | Claude Code's agent loop as a library | [8](08_frameworks/chapter.md): 4.8 Claude: tool runner, Agent SDK, Managed Agents | run offline | [`ex09_claude_agent_sdk.py`](08_frameworks/code/ex09_claude_agent_sdk.py) |
| Claude Managed Agents | Anthropic-hosted agent loop and sandbox | [7](07_agents/chapter.md): Short examples for tools without a file in `code/` | NOT RUN | snippet in chapter |
| Claude tool runner | SDK helper that runs your tools | [8](08_frameworks/chapter.md): 4.8 Claude: tool runner, Agent SDK, Managed Agents | run offline | [`ex08_claude_tool_runner.py`](08_frameworks/code/ex08_claude_tool_runner.py) |
| CLIP (and SigLIP) | Image-text embeddings | [14](14_multimodal/chapter.md): 6.3 CLIP (`ex03`) | run | [`ex03_clip.py`](14_multimodal/code/ex03_clip.py) |
| Cohere Rerank and Embed | Hosted reranker and embeddings | [5](05_rag/chapter.md): 4.3 Reranking | run offline | [`tool_cohere_neo4j.py`](05_rag/code/tool_cohere_neo4j.py) |
| ColBERT, PyLate, RAGatouille | Late-interaction retrieval | [4](04_embeddings_search/chapter.md): 6.6 Learned sparse and ColBERT | run | [`ex05_sparse_late.py`](04_embeddings_search/code/ex05_sparse_late.py) |
| ColPali, ColQwen, ColSmol | Late-interaction search over page images | [14](14_multimodal/chapter.md): 4.5 Image and page embeddings | run | [`ex04_multimodal_rag.py`](14_multimodal/code/ex04_multimodal_rag.py) |
| ComfyUI and ControlNet | Image workflow tool and control add-ons | [14](14_multimodal/chapter.md): 4.10 Controlling image generation | no example |  |
| Computer use and Playwright MCP | Model drives a browser or desktop | [9](09_mcp_protocols/chapter.md): 4.7 Sandboxing, computer use, agent identity | run | [`ex17_browser.py`](09_mcp_protocols/code/ex17_browser.py) |
| Contextual retrieval | Adds context to each chunk before indexing | [5](05_rag/chapter.md): 4.8 Contextual retrieval | run | [`ex04_context_patterns.py`](05_rag/code/ex04_context_patterns.py) |
| Corrective RAG and self-RAG | Grade retrieval or answers and retry | [5](05_rag/chapter.md): 4.12 Corrective RAG (CRAG) | run | [`ex05_loops.py`](05_rag/code/ex05_loops.py) |
| CrewAI | Role-based agent crews | [8](08_frameworks/chapter.md): 4.12 CrewAI | run | [`ex15_crewai.py`](08_frameworks/code/ex15_crewai.py) |
| Databricks | Lakehouse platform with GenAI services | [15](15_cloud/chapter.md): 4.14 Databricks and PySpark for GenAI | run offline | [`ex13_databricks.py`](15_cloud/code/ex13_databricks.py) |
| Databricks AI Search | Managed vector search in Databricks | [15](15_cloud/chapter.md): 4.14 Databricks and PySpark for GenAI | run offline | [`ex13_databricks.py`](15_cloud/code/ex13_databricks.py) |
| Databricks Model Serving | Serves models and agents as endpoints | [15](15_cloud/chapter.md): 4.14 Databricks and PySpark for GenAI | run offline | [`ex13_databricks.py`](15_cloud/code/ex13_databricks.py) |
| Deep Agents | Long-task harness on LangGraph | [8](08_frameworks/chapter.md): 4.4 Deep Agents | run | [`ex18_deep_agents.py`](08_frameworks/code/ex18_deep_agents.py) |
| DeepEval | Test-style LLM evaluation | [6](06_evaluation/chapter.md): 4.11 Evaluation libraries | run | [`tool_eval_libs.py`](06_evaluation/code/tool_eval_libs.py) |
| DeepSpeed | Sharded and offloaded training | [10](10_fine_tuning/chapter.md): 5.2 Distributed training, in brief | NOT RUN | [`not_run/deepspeed_zero3.json`](10_fine_tuning/code/not_run/deepspeed_zero3.json) |
| Delta Lake | Table format with transactions | [15](15_cloud/chapter.md): 4.14 Databricks and PySpark for GenAI | run | [`ex11_spark_pipeline.py`](15_cloud/code/ex11_spark_pipeline.py) |
| Diffusers | Image generation library | [14](14_multimodal/chapter.md): 4.0 Tools in this chapter | run | [`ex11_text_to_image.py`](14_multimodal/code/ex11_text_to_image.py) |
| DiskANN | Graph index on SSD | [4](04_embeddings_search/chapter.md): 2.10 ANN indexes | NOT RUN | [`ex13_more_tools_not_run.py`](04_embeddings_search/code/ex13_more_tools_not_run.py) |
| Distillation | A small model learns from a large one | [10](10_fine_tuning/chapter.md): 2.8 Distillation | run | [`ex13_distill.py`](10_fine_tuning/code/ex13_distill.py) |
| Django | Full-stack Python web framework | [2](02_apis_backend/chapter.md): 4.5 Backend frameworks | run | [`tool_django.py`](02_apis_backend/code/tool_django.py) |
| Docker | Containers | [12](12_llmops/chapter.md): 4.13 Docker | run | [`Dockerfile`](12_llmops/code/Dockerfile) |
| Docker Compose | Run several containers together | [12](12_llmops/chapter.md): 4.13 Docker | run | [`stack/docker-compose.yml`](12_llmops/code/stack/docker-compose.yml) |
| Docling | Converts files with layout and tables | [14](14_multimodal/chapter.md): 6.2 Tables (`ex02`) | run | [`ex02_layout_tables.py`](14_multimodal/code/ex02_layout_tables.py) |
| DoRA and other PEFT methods | Variants of LoRA | [10](10_fine_tuning/chapter.md): 4.4 Other PEFT methods | run | [`ex07_peft_variants.py`](10_fine_tuning/code/ex07_peft_variants.py) |
| DPO | Preference tuning from chosen and rejected answers | [10](10_fine_tuning/chapter.md): 4.8 DPO and its relatives | run | [`ex11_dpo.py`](10_fine_tuning/code/ex11_dpo.py) |
| Drift detection and monitoring | Notice when inputs or quality change | [12](12_llmops/chapter.md): 2.6 Drift | run | [`ops/drift.py`](12_llmops/code/ops/drift.py) |
| DSPy | Prompt programs and optimisers | [3](03_prompt_context/chapter.md): 4.15 Automatic prompt optimisation | run | [`ex08_dspy.py`](03_prompt_context/code/ex08_dspy.py) |
| DVC | Data versioning | [12](12_llmops/chapter.md): 2.5 What to version | run | [`ex_dvc.sh`](12_llmops/code/ex_dvc.sh) |
| Elasticsearch | Search server with vectors | [4](04_embeddings_search/chapter.md): 4.3 Vector stores compared | NOT RUN | [`ex11_hosted_not_run.py`](04_embeddings_search/code/ex11_hosted_not_run.py) |
| Embeddings and semantic search | Text as vectors, searched by meaning | [4](04_embeddings_search/chapter.md): 2.3 Embeddings | run | [`ex02_dense_hybrid.py`](04_embeddings_search/code/ex02_dense_hybrid.py) |
| Entra ID, Okta, Auth0, Keycloak, Cognito | Identity providers that issue tokens | [9](09_mcp_protocols/chapter.md): 4.7 Sandboxing, computer use, agent identity | NOT RUN |  |
| Evidently | Drift and evaluation reports | [12](12_llmops/chapter.md): 4.7 Drift detection methods | run | [`ex_evidently.py`](12_llmops/code/ex_evidently.py) |
| FAISS | Nearest-neighbour library | [4](04_embeddings_search/chapter.md): 4.3 Vector stores compared | run | [`ex04_ann.py`](04_embeddings_search/code/ex04_ann.py) |
| FastAPI | Async Python web framework | [2](02_apis_backend/chapter.md): 4.5 Backend frameworks | run | [`app.py`](02_apis_backend/code/app.py) |
| faster-whisper (Whisper) | Open speech recognition | [14](14_multimodal/chapter.md): 2.6 Speech to text | run | [`ex05_speech_to_text.py`](14_multimodal/code/ex05_speech_to_text.py) |
| FastMCP | MCP server framework | [9](09_mcp_protocols/chapter.md): 4.2 Choosing how to build a server | run | [`ex12_fastmcp.py`](09_mcp_protocols/code/ex12_fastmcp.py) |
| Feature store (point-in-time join, Feast) | Same features for training and serving | [17](17_career/chapter.md): 4.6 Leakage | run | [`feature_point_in_time.py`](17_career/code/feature_point_in_time.py) |
| Flask | Small Python web framework | [2](02_apis_backend/chapter.md): 4.5 Backend frameworks | run | [`tool_web.py`](02_apis_backend/code/tool_web.py) |
| Flowise | Visual LLM builder, archived | [8](08_frameworks/chapter.md): 4.15 No-code and low-code: n8n and Flowise | NOT RUN |  |
| garak | LLM vulnerability scanner | [13](13_security/chapter.md): 4.10 Red teaming your own system | run | [`garak_target.py`](13_security/code/garak_target.py) |
| Gemini API and Google Gen AI SDK | Google's hosted models | [2](02_apis_backend/chapter.md): 2.3 What a model API looks like | run offline | [`providers.py`](02_apis_backend/code/providers.py) |
| GitHub Actions | CI/CD workflows | [12](12_llmops/chapter.md): 4.9 CI/CD with GitHub Actions | run | [`ci/llmops.yml`](12_llmops/code/ci/llmops.yml) |
| GitLab CI | CI/CD in GitLab | [12](12_llmops/chapter.md): 4.9 CI/CD with GitHub Actions | NOT RUN | [`ci/gitlab-ci.yml`](12_llmops/code/ci/gitlab-ci.yml) |
| Go | Language used for gateways and platform services | [2](02_apis_backend/chapter.md): 4.5 Backend frameworks | run | [`client.go`](02_apis_backend/code/client.go) |
| Google ADK | Google's agent kit | [8](08_frameworks/chapter.md): 4.10 Google ADK | run | [`ex10_google_adk.py`](08_frameworks/code/ex10_google_adk.py) |
| Google Cloud platform for GenAI (Agent Platform, was Vertex AI) | Gemini, RAG and agent services | [15](15_cloud/chapter.md): 4.13 Google Cloud | run offline | [`ex10_google.py`](15_cloud/code/ex10_google.py) |
| Google Document AI | Managed document processors | [14](14_multimodal/chapter.md): 4.0 Tools in this chapter | NOT RUN | [`cloud/azure_google.py`](14_multimodal/code/cloud/azure_google.py) |
| Google Model Armor | Screens prompts and responses | [13](13_security/chapter.md): Tools in this chapter | NOT RUN | [`cloud_guardrails.py`](13_security/code/cloud_guardrails.py) |
| GPTQModel | Makes GPTQ checkpoints | [11](11_serving_cost/chapter.md): Tools in this chapter | no example |  |
| Gradio | Python web UI for a model demo | [2](02_apis_backend/chapter.md): 4.5 Backend frameworks | run | [`ui_gradio.py`](02_apis_backend/code/ui_gradio.py) |
| Grafana | Dashboards | [12](12_llmops/chapter.md): 4.6 Metrics and alerting (Prometheus, Alertmanager, Grafana) | run | [`stack/grafana/dashboards/llmops.json`](12_llmops/code/stack/grafana/dashboards/llmops.json) |
| Granite Guardian | IBM's open safety classifier | [13](13_security/chapter.md): Tools in this chapter | run | [`granite_guardian.py`](13_security/code/granite_guardian.py) |
| GraphRAG | Retrieval over an entity graph | [5](05_rag/chapter.md): 4.11 GraphRAG | run | [`ex06_graph_sql.py`](05_rag/code/ex06_graph_sql.py) |
| gRPC and Protocol Buffers | Typed internal APIs | [2](02_apis_backend/chapter.md): 4.6 API styles between services | run | [`tool_grpc.py`](02_apis_backend/code/tool_grpc.py) |
| Guardrails AI | Output validators | [13](13_security/chapter.md): Tools in this chapter | run | [`rails_guardrails_ai.py`](13_security/code/rails_guardrails_ai.py) |
| gVisor, Firecracker, hosted sandboxes | Strong isolation for generated code | [9](09_mcp_protocols/chapter.md): 4.7 Sandboxing, computer use, agent identity | NOT RUN |  |
| Haystack | Pipelines and agents framework | [8](08_frameworks/chapter.md): 4.6 Haystack | run | [`ex06_haystack.py`](08_frameworks/code/ex06_haystack.py) |
| Helm | Kubernetes package manager | [12](12_llmops/chapter.md): 4.14 Kubernetes basics | run | [`helm/policy-assistant/Chart.yaml`](12_llmops/code/helm/policy-assistant/Chart.yaml) |
| HNSW, IVF, product quantization | Approximate nearest-neighbour indexes | [4](04_embeddings_search/chapter.md): 2.10 ANN indexes | run | [`ex04_ann.py`](04_embeddings_search/code/ex04_ann.py) |
| hnswlib | Small HNSW library | [4](04_embeddings_search/chapter.md): 4.3 Vector stores compared | run | [`ex09_vector_dbs.py`](04_embeddings_search/code/ex09_vector_dbs.py) |
| HTTP client httpx | Async HTTP client | [2](02_apis_backend/chapter.md): 4.5 Backend frameworks | run | [`app.py`](02_apis_backend/code/app.py) |
| Hugging Face Transformers and Hub | Load and run open models | [1](01_llm_foundations/chapter.md): Tools in this chapter | run | [`ex03_embeddings.py`](01_llm_foundations/code/ex03_embeddings.py) |
| Human approval and checkpoints | Pause before risky actions and resume | [7](07_agents/chapter.md): 4.7 Human approval | run | [`agent.py`](07_agents/code/agent.py) |
| HyDE, multi-query, query rewriting | Rewrite the question before searching | [5](05_rag/chapter.md): 4.4 Query rewriting | run | [`ex03_generate_query.py`](05_rag/code/ex03_generate_query.py) |
| Instructor | Structured output with retries | [2](02_apis_backend/chapter.md): 4.7 Gateways and unified libraries | run offline | [`tool_libraries.py`](02_apis_backend/code/tool_libraries.py) |
| JAX | Gradients and compilation for NumPy-style code | [17](17_career/chapter.md): TensorFlow, Keras, JAX | run | [`frameworks_compare.py`](17_career/code/frameworks_compare.py) |
| Jenkins | Self-hosted CI server | [12](12_llmops/chapter.md): 4.16 Other tools job posts and interviews name | NOT RUN | [`tools/Jenkinsfile`](12_llmops/code/tools/Jenkinsfile) |
| Jinja2 | Prompt templates | [3](03_prompt_context/chapter.md): 4.13 Templates and versioning | run | [`ex01_prompt_parts.py`](03_prompt_context/code/ex01_prompt_parts.py) |
| JWT and OAuth (PyJWT) | Verify callers | [2](02_apis_backend/chapter.md): 2.19 Authentication: who is calling | run | [`tool_auth.py`](02_apis_backend/code/tool_auth.py) |
| k6 | JavaScript load testing | [2](02_apis_backend/chapter.md): 4.5 Backend frameworks | run | [`loadtest_k6.js`](02_apis_backend/code/loadtest_k6.js) |
| Kafka | Event log | [2](02_apis_backend/chapter.md): 4.10 Queues and durable jobs | NOT RUN | [`tool_kafka.py`](02_apis_backend/code/tool_kafka.py) |
| KEDA | Autoscaling on events | [12](12_llmops/chapter.md): 4.16 Other tools job posts and interviews name | NOT RUN | [`tools/keda.yaml`](12_llmops/code/tools/keda.yaml) |
| Keras and TensorFlow | Google's deep learning framework | [17](17_career/chapter.md): TensorFlow, Keras, JAX | run | [`frameworks_compare.py`](17_career/code/frameworks_compare.py) |
| KServe | Model serving on Kubernetes | [11](11_serving_cost/chapter.md): Tools in this chapter | NOT RUN | [`gpu/kserve.yaml`](11_serving_cost/code/gpu/kserve.yaml) |
| Kubernetes (k3s) | Container orchestration | [12](12_llmops/chapter.md): 4.14 Kubernetes basics | run | [`k8s/app.yaml`](12_llmops/code/k8s/app.yaml) |
| KV cache, continuous batching, speculative decoding | Why serving is fast or slow | [11](11_serving_cost/chapter.md): 2.6 Static against continuous batching | run | [`speculative.py`](11_serving_cost/code/speculative.py) |
| Lakera Guard | Commercial injection and safety API | [13](13_security/chapter.md): Tools in this chapter | NOT RUN | [`gated_guards.py`](13_security/code/gated_guards.py) |
| LanceDB | Embedded vector database | [4](04_embeddings_search/chapter.md): 4.3 Vector stores compared | run | [`ex09_vector_dbs.py`](04_embeddings_search/code/ex09_vector_dbs.py) |
| LangChain | LLM application framework | [8](08_frameworks/chapter.md): 4.3 LangChain | run | [`ex04_langchain.py`](08_frameworks/code/ex04_langchain.py) |
| langchain-mcp-adapters | MCP tools inside LangChain | [9](09_mcp_protocols/chapter.md): 4.3 Choosing a client or host | run | [`ex11_langchain.py`](09_mcp_protocols/code/ex11_langchain.py) |
| Langflow, Dify, Copilot Studio | Visual and low-code builders | [8](08_frameworks/chapter.md): 4.16 Others you may see in job posts | NOT RUN |  |
| Langfuse | Open tracing, prompts and evals | [12](12_llmops/chapter.md): 4.2 Trace backends | run | [`ex_langfuse.py`](12_llmops/code/ex_langfuse.py) |
| LangGraph | Stateful agent graphs | [8](08_frameworks/chapter.md): 4.2 LangGraph | run | [`ex02_langgraph_agent.py`](08_frameworks/code/ex02_langgraph_agent.py) |
| LangMem | Memory tools for LangGraph | [7](07_agents/chapter.md): Short examples for tools without a file in `code/` | run | snippet in chapter |
| LangSmith | Hosted tracing and evals | [12](12_llmops/chapter.md): 4.2 Trace backends | NOT RUN | [`ex_langsmith.py`](12_llmops/code/ex_langsmith.py) |
| Late chunking | Embed the long text, then cut | [5](05_rag/chapter.md): 4.9 Late chunking | run | [`ex04_context_patterns.py`](05_rag/code/ex04_context_patterns.py) |
| Letta | Stateful agent server and client | [7](07_agents/chapter.md): Short examples for tools without a file in `code/` | run offline | [`tool_hosted_memory.py`](07_agents/code/tool_hosted_memory.py) |
| LiteLLM | One interface to many model providers | [2](02_apis_backend/chapter.md): 4.7 Gateways and unified libraries | run offline | [`tool_libraries.py`](02_apis_backend/code/tool_libraries.py) |
| LiveKit Agents and Pipecat | Voice agent frameworks | [14](14_multimodal/chapter.md): 2.8 Voice agents | NOT RUN | [`cloud/voice_frameworks.py`](14_multimodal/code/cloud/voice_frameworks.py) |
| Llama Guard | Meta's safety classifier | [13](13_security/chapter.md): Tools in this chapter | NOT RUN | [`llama_guard.py`](13_security/code/llama_guard.py) |
| LLaMA-Factory | Low-code fine-tuning | [10](10_fine_tuning/chapter.md): Tools in this chapter | no example |  |
| llama.cpp | C++ engine for GGUF models | [11](11_serving_cost/chapter.md): 6.3 llama.cpp: quantization, server, load test | run | [`build_llamacpp.sh`](11_serving_cost/code/build_llamacpp.sh) |
| LlamaIndex | Data and agent framework | [8](08_frameworks/chapter.md): 4.5 LlamaIndex | run | [`ex05_llamaindex.py`](08_frameworks/code/ex05_llamaindex.py) |
| LlamaParse | Hosted document parser | [4](04_embeddings_search/chapter.md): 4.6 Ingestion | NOT RUN | [`ex13_more_tools_not_run.py`](04_embeddings_search/code/ex13_more_tools_not_run.py) |
| LLM Compressor | Makes quantized checkpoints | [11](11_serving_cost/chapter.md): Tools in this chapter | NOT RUN | [`gpu/quantize_llmcompressor.py`](11_serving_cost/code/gpu/quantize_llmcompressor.py) |
| LLM Guard | Scanner library, archived | [13](13_security/chapter.md): 4.7 Guardrails | no example |  |
| LLM-as-judge | A model grades outputs, after calibration | [6](06_evaluation/chapter.md): 4.5 LLM as judge | run | [`ex04_judge.py`](06_evaluation/code/ex04_judge.py) |
| LLMLingua | Prompt compression | [3](03_prompt_context/chapter.md): 4.16 Compressing prompts | NOT RUN | [`ex10_compression.py`](03_prompt_context/code/ex10_compression.py) |
| LM Studio | Desktop app for local models | [1](01_llm_foundations/chapter.md): Tools in this chapter | NOT RUN | snippet in chapter |
| LMDeploy | InternLM serving engine | [11](11_serving_cost/chapter.md): Tools in this chapter | NOT RUN | [`gpu/other_engines.sh`](11_serving_cost/code/gpu/other_engines.sh) |
| Locust | Python load testing | [2](02_apis_backend/chapter.md): 4.5 Backend frameworks | run | [`locustfile.py`](02_apis_backend/code/locustfile.py) |
| LoRA | Train small adapter matrices | [10](10_fine_tuning/chapter.md): 2.5 LoRA: the maths | run | [`ex04_lora_sft.py`](10_fine_tuning/code/ex04_lora_sft.py) |
| MCP (Model Context Protocol) | Standard way to give tools and data to AI apps | [9](09_mcp_protocols/chapter.md): 4.1 Function calling vs MCP | run | [`server.py`](09_mcp_protocols/code/server.py) |
| MCP Inspector | Test UI and CLI for MCP servers | [9](09_mcp_protocols/chapter.md): 4.3 Choosing a client or host | run | snippet in chapter |
| Mem0 | Memory library | [7](07_agents/chapter.md): 5 Tools in this chapter | run | [`tool_mem0.py`](07_agents/code/tool_mem0.py) |
| mergekit | Model merging | [10](10_fine_tuning/chapter.md): 4.12 Merging | NOT RUN | [`not_run/mergekit_slerp.yaml`](10_fine_tuning/code/not_run/mergekit_slerp.yaml) |
| Microsoft Agent Framework | Successor to AutoGen and Semantic Kernel | [8](08_frameworks/chapter.md): 4.13 AutoGen, Microsoft Agent Framework, Semantic Kernel | run | [`ex12_agent_framework.py`](08_frameworks/code/ex12_agent_framework.py) |
| Microsoft Presidio | PII detection and masking | [13](13_security/chapter.md): 4.6 PII detection and redaction | run | [`pii_eval.py`](13_security/code/pii_eval.py) |
| Milvus (Lite) | Vector database | [4](04_embeddings_search/chapter.md): 4.3 Vector stores compared | run | [`ex09_vector_dbs.py`](04_embeddings_search/code/ex09_vector_dbs.py) |
| MLflow | Experiments, registry, tracing, evaluation | [12](12_llmops/chapter.md): 4.2 Trace backends | run | [`ex_mlflow.py`](12_llmops/code/ex_mlflow.py) |
| Model routing and cascades | Send easy work to cheaper models | [11](11_serving_cost/chapter.md): 4.5 Model routing and cascades | run | [`cascade.py`](11_serving_cost/code/cascade.py) |
| MoE and reasoning models | Model families and their trade-offs | [1](01_llm_foundations/chapter.md): 2.10 Mixture of experts (MoE) | run | [`ex07_moe_training.py`](01_llm_foundations/code/ex07_moe_training.py) |
| Multi-agent systems (supervisor, handoff, swarm) | Several agents sharing work | [7](07_agents/chapter.md): 4.9 Multi-agent | run | [`patterns.py`](07_agents/code/patterns.py) |
| Multimodal RAG and OCR pipelines | Answer from images, scans and tables | [14](14_multimodal/chapter.md): 4.6 Multimodal RAG: three designs | run | [`ex04_multimodal_rag.py`](14_multimodal/code/ex04_multimodal_rag.py) |
| n8n | Visual automation with agents | [8](08_frameworks/chapter.md): 4.15 No-code and low-code: n8n and Flowise | run | [`nocode/run_n8n.sh`](08_frameworks/code/nocode/run_n8n.sh) |
| NeMo Guardrails | NVIDIA's configurable rails | [13](13_security/chapter.md): Tools in this chapter | run | [`rails_nemo.py`](13_security/code/rails_nemo.py) |
| Neo4j | Graph database queried with Cypher | [5](05_rag/chapter.md): 4.11 GraphRAG | NOT RUN | [`tool_cohere_neo4j.py`](05_rag/code/tool_cohere_neo4j.py) |
| NetworkX | Graphs in memory | [5](05_rag/chapter.md): 4.11 GraphRAG | run | [`ex06_graph_sql.py`](05_rag/code/ex06_graph_sql.py) |
| nh3 | HTML sanitiser | [13](13_security/chapter.md): 4.5 Output handling | run | [`guards.py`](13_security/code/guards.py) |
| NLP and classic ML refresher | Tokens, TF-IDF, metrics, leakage for interviews | [17](17_career/chapter.md): 4 NLP and ML refresher, aimed at interviews | run | [`ml_demos.py`](17_career/code/ml_demos.py) |
| NumPy | Arrays | [1](01_llm_foundations/chapter.md): Tools in this chapter | run | [`ex01_attention.py`](01_llm_foundations/code/ex01_attention.py) |
| NVIDIA Dynamo | Multi-node serving coordinator | [11](11_serving_cost/chapter.md): Tools in this chapter | no example |  |
| Ollama | Local model runner | [11](11_serving_cost/chapter.md): Tools in this chapter | NOT RUN | [`gpu/ollama.sh`](11_serving_cost/code/gpu/ollama.sh) |
| OPA | General policy engine (Rego) | [13](13_security/chapter.md): 4.3 Permissions and multi-tenancy | run | [`tool_authz_servers.py`](13_security/code/tool_authz_servers.py) |
| OpenAI Agents SDK | Agents, handoffs, guardrails | [8](08_frameworks/chapter.md): 4.9 OpenAI Agents SDK | run | [`ex07_openai_agents.py`](08_frameworks/code/ex07_openai_agents.py) |
| OpenAI API | Hosted OpenAI models | [2](02_apis_backend/chapter.md): 2.3 What a model API looks like | run offline | [`providers.py`](02_apis_backend/code/providers.py) |
| OpenAI Batch and Claude Message Batches | Cheap asynchronous bulk calls | [2](02_apis_backend/chapter.md): 2.17 Batch APIs | run offline | [`batch.py`](02_apis_backend/code/batch.py) |
| OpenFGA | Relationship-based authorization | [13](13_security/chapter.md): 4.3 Permissions and multi-tenancy | run | [`tool_authz_servers.py`](13_security/code/tool_authz_servers.py) |
| OpenRouter, Portkey, Helicone | Hosted model gateways | [2](02_apis_backend/chapter.md): 4.7 Gateways and unified libraries | NOT RUN | snippet in chapter |
| OpenSearch | Open search engine with hybrid and vectors | [15](15_cloud/chapter.md): 4.5 Vector stores on AWS | run offline | [`ex03_vector_stores.py`](15_cloud/code/ex03_vector_stores.py) |
| OpenTelemetry (GenAI conventions, Collector) | Traces and metrics standard | [12](12_llmops/chapter.md): 2.4 OpenTelemetry GenAI conventions | run | [`app/telemetry.py`](12_llmops/code/app/telemetry.py) |
| Opik | Open LLM tracing and eval platform | [6](06_evaluation/chapter.md): 4.11 Evaluation libraries | run | [`tool_eval_libs.py`](06_evaluation/code/tool_eval_libs.py) |
| pandas | Data tables | [17](17_career/chapter.md): 4.6 Leakage | run | [`feature_point_in_time.py`](17_career/code/feature_point_in_time.py) |
| Parent-document and sentence-window retrieval | Search small, send more context | [5](05_rag/chapter.md): 4.7 Parent-document and sentence window | run | [`ex04_context_patterns.py`](05_rag/code/ex04_context_patterns.py) |
| PEFT | Parameter-efficient fine-tuning library | [10](10_fine_tuning/chapter.md): 4.4 Other PEFT methods | run | [`ex07_peft_variants.py`](10_fine_tuning/code/ex07_peft_variants.py) |
| pgvector (PostgreSQL) | Vectors inside Postgres | [4](04_embeddings_search/chapter.md): 6.7 Filtering in pgvector | run | [`ex06_pgvector.py`](04_embeddings_search/code/ex06_pgvector.py) |
| Phoenix (Arize) | Open LLM tracing and evals | [12](12_llmops/chapter.md): 4.2 Trace backends | run | [`stack/docker-compose.yml`](12_llmops/code/stack/docker-compose.yml) |
| Pinecone | Managed vector database | [4](04_embeddings_search/chapter.md): 4.3 Vector stores compared | NOT RUN | [`ex11_hosted_not_run.py`](04_embeddings_search/code/ex11_hosted_not_run.py) |
| pip-audit, picklescan, safetensors, CycloneDX | Supply-chain checks | [13](13_security/chapter.md): 4.11 Supply chain and poisoning | run | [`supply_chain.py`](13_security/code/supply_chain.py) |
| Piper and eSpeak NG | Local text to speech | [14](14_multimodal/chapter.md): 6.6 Text to speech (`ex06`) | run | [`ex06_text_to_speech.py`](14_multimodal/code/ex06_text_to_speech.py) |
| Postgres row level security | The database enforces tenant filters | [13](13_security/chapter.md): 4.3 Permissions and multi-tenancy | run | [`rls.sql`](13_security/code/rls.sql) |
| Prometheus | Metrics and alert rules | [12](12_llmops/chapter.md): 4.6 Metrics and alerting (Prometheus, Alertmanager, Grafana) | run | [`stack/prometheus.yml`](12_llmops/code/stack/prometheus.yml) |
| Prompt engineering (few-shot, chaining, caching) | Writing and testing prompts | [3](03_prompt_context/chapter.md): 4.2 Few-shot | run | [`ex02_few_shot.py`](03_prompt_context/code/ex02_few_shot.py) |
| Prompt Guard 2 | Meta's injection classifier | [13](13_security/chapter.md): Tools in this chapter | NOT RUN | [`gated_guards.py`](13_security/code/gated_guards.py) |
| Prompt injection and red teaming | Attacks through text, and testing for them | [13](13_security/chapter.md): 4.1 Prompt injection | run | [`attacks.py`](13_security/code/attacks.py) |
| promptfoo | Compare prompts and red-team from YAML | [3](03_prompt_context/chapter.md): 4.14 Prompt tests | run | [`promptfoo/promptfooconfig.yaml`](03_prompt_context/code/promptfoo/promptfooconfig.yaml) |
| PromptLayer | Hosted prompt registry | [3](03_prompt_context/chapter.md): 4.13 Templates and versioning | NOT RUN | [`hosted_registries.py`](03_prompt_context/code/hosted_registries.py) |
| Pydantic | Data validation | [2](02_apis_backend/chapter.md): 4.2 Structured output | run | [`app.py`](02_apis_backend/code/app.py) |
| Pydantic AI | Typed agents | [8](08_frameworks/chapter.md): 4.11 Pydantic AI | run | [`ex11_pydantic_ai.py`](08_frameworks/code/ex11_pydantic_ai.py) |
| PyMuPDF and pypdf | PDF text extraction | [4](04_embeddings_search/chapter.md): 4.6 Ingestion | run | [`ex10_parsers.py`](04_embeddings_search/code/ex10_parsers.py) |
| PyRIT | Microsoft's red-teaming toolkit | [13](13_security/chapter.md): 4.10 Red teaming your own system | run | [`pyrit_demo.py`](13_security/code/pyrit_demo.py) |
| PySpark | Distributed data processing | [15](15_cloud/chapter.md): 4.14 Databricks and PySpark for GenAI | run | [`ex11_spark_pipeline.py`](15_cloud/code/ex11_spark_pipeline.py) |
| pytest | Test runner | [6](06_evaluation/chapter.md): Tools in this chapter | run | [`test_eval.py`](06_evaluation/code/test_eval.py) |
| Python | The book's language | [2](02_apis_backend/chapter.md): 4.5 Backend frameworks | run | [`app.py`](02_apis_backend/code/app.py) |
| PyTorch | Deep learning library | [1](01_llm_foundations/chapter.md): Tools in this chapter | run | [`ex01_attention.py`](01_llm_foundations/code/ex01_attention.py) |
| Qdrant | Vector database | [4](04_embeddings_search/chapter.md): 4.3 Vector stores compared | run | [`ex09_vector_dbs.py`](04_embeddings_search/code/ex09_vector_dbs.py) |
| QLoRA | LoRA on a 4-bit base model | [10](10_fine_tuning/chapter.md): 2.6 QLoRA and quantization | run | [`ex04_lora_sft.py`](10_fine_tuning/code/ex04_lora_sft.py) |
| Quantization (GGUF, AWQ, GPTQ) | Smaller weights for cheaper serving | [11](11_serving_cost/chapter.md): 2.9 Quantization for serving | run | [`build_llamacpp.sh`](11_serving_cost/code/build_llamacpp.sh) |
| Qwen3Guard | Open safety classifier | [13](13_security/chapter.md): Tools in this chapter | run | [`classifiers.py`](13_security/code/classifiers.py) |
| RAG (naive, hybrid, rerank) | Retrieve text, then generate with it | [5](05_rag/chapter.md): 4.1 Naive RAG | run | [`ex02_retrieval.py`](05_rag/code/ex02_retrieval.py) |
| Ragas | RAG and agent metrics | [6](06_evaluation/chapter.md): 4.11 Evaluation libraries | run | [`tool_eval_libs.py`](06_evaluation/code/tool_eval_libs.py) |
| RapidOCR | OCR on ONNX Runtime | [14](14_multimodal/chapter.md): 6.1 OCR against small VLMs (`ex01`) | run | [`ex01_ocr_vs_vlm.py`](14_multimodal/code/ex01_ocr_vs_vlm.py) |
| RAPTOR and hierarchical retrieval | Summaries as a tree over chunks | [5](05_rag/chapter.md): 4.10 Hierarchical retrieval and RAPTOR | run | [`ex04_context_patterns.py`](05_rag/code/ex04_context_patterns.py) |
| Ray Serve | Python model serving with autoscaling | [11](11_serving_cost/chapter.md): Tools in this chapter | NOT RUN | [`gpu/ray_serve_app.py`](11_serving_cost/code/gpu/ray_serve_app.py) |
| Redis | Shared cache, limits and queues | [2](02_apis_backend/chapter.md): 4.9 Shared state: Redis and databases | run | [`tool_redis.py`](02_apis_backend/code/tool_redis.py) |
| Regression tests in CI, A/B tests, canary | Gate changes and compare in production | [6](06_evaluation/chapter.md): 4.8 Regression tests in CI | run | [`ex07_regression.py`](06_evaluation/code/ex07_regression.py) |
| Reinforcement fine-tuning, RLHF, GRPO | Training from rewards or preferences | [10](10_fine_tuning/chapter.md): 4.10 Reinforcement fine-tuning | run | [`ex12_grpo.py`](10_fine_tuning/code/ex12_grpo.py) |
| ScaNN | Google's nearest-neighbour library | [4](04_embeddings_search/chapter.md): 6.11 ScaNN and three other tools | run | [`ex12_more_tools.py`](04_embeddings_search/code/ex12_more_tools.py) |
| scikit-learn and SciPy | Metrics and statistics | [6](06_evaluation/chapter.md): 6 Code | run | [`ex02_metrics.py`](06_evaluation/code/ex02_metrics.py) |
| Semantic caching | Reuse answers to similar questions | [3](03_prompt_context/chapter.md): 4.11 Prompt caching | run | [`ex06_caching.py`](03_prompt_context/code/ex06_caching.py) |
| Semantic Kernel | Microsoft's older framework | [8](08_frameworks/chapter.md): 4.13 AutoGen, Microsoft Agent Framework, Semantic Kernel | run | [`ex16_semantic_kernel.py`](08_frameworks/code/ex16_semantic_kernel.py) |
| sentence-transformers | Embedding and reranking models | [4](04_embeddings_search/chapter.md): 4.4 Tools in this chapter | run | [`ex02_dense_hybrid.py`](04_embeddings_search/code/ex02_dense_hybrid.py) |
| SentencePiece and tokenizers | Tokenizer libraries | [1](01_llm_foundations/chapter.md): 2.3 Tokenization | run | [`ex02_tokenizers.py`](01_llm_foundations/code/ex02_tokenizers.py) |
| Server-sent events and streaming | Send tokens as they are produced | [2](02_apis_backend/chapter.md): 2.12 Streaming | run | [`app.py`](02_apis_backend/code/app.py) |
| SGLang | GPU serving engine | [11](11_serving_cost/chapter.md): Tools in this chapter | NOT RUN | [`gpu/other_engines.sh`](11_serving_cost/code/gpu/other_engines.sh) |
| ShieldGemma | Google's open safety classifier | [13](13_security/chapter.md): Tools in this chapter | NOT RUN | [`gated_guards.py`](13_security/code/gated_guards.py) |
| Silero VAD and Smart Turn | Speech and end-of-turn detection | [14](14_multimodal/chapter.md): 6.7 Turn detection and latency (`ex07`, `ex10`, `ex08`) | run | [`ex07_voice_agent.py`](14_multimodal/code/ex07_voice_agent.py) |
| smolagents, Vercel AI SDK, Mastra, Inngest | Other agent frameworks | [8](08_frameworks/chapter.md): 4.16 Others you may see in job posts | NOT RUN |  |
| Snowflake Cortex Search | Hybrid search inside Snowflake | [15](15_cloud/chapter.md): 4.16 Search inside a data warehouse: Snowflake and BigQuery | NOT RUN | [`warehouse_search.sql`](15_cloud/code/warehouse_search.sql) |
| SpiceDB | Relationship-based authorization | [13](13_security/chapter.md): 4.3 Permissions and multi-tenancy | run | [`tool_authz_servers.py`](13_security/code/tool_authz_servers.py) |
| SPLADE and neural sparse | Learned sparse retrieval | [4](04_embeddings_search/chapter.md): 2.9 Dense, sparse, learned sparse, late interaction | run | [`ex05_sparse_late.py`](04_embeddings_search/code/ex05_sparse_late.py) |
| SQL and text-to-SQL | Answer from databases, with guards | [5](05_rag/chapter.md): 4.18 Text-to-SQL | run | [`ex06_graph_sql.py`](05_rag/code/ex06_graph_sql.py) |
| SQLite | File database | [2](02_apis_backend/chapter.md): 4.9 Shared state: Redis and databases | run | [`store.py`](02_apis_backend/code/store.py) |
| Strands Agents | AWS agent SDK | [8](08_frameworks/chapter.md): 4.14 AWS: Strands Agents and Amazon Bedrock AgentCore | run | [`ex17_strands.py`](08_frameworks/code/ex17_strands.py) |
| Streamlit | Python web apps for demos | [2](02_apis_backend/chapter.md): 4.5 Backend frameworks | run | [`ui_streamlit.py`](02_apis_backend/code/ui_streamlit.py) |
| Structured output and tool calling | Schema-checked replies and function calls | [2](02_apis_backend/chapter.md): 2.13 Structured output: schema, validation, repair | run offline | [`providers.py`](02_apis_backend/code/providers.py) |
| System design method | Requirements, sizing, latency, failure | [16](16_system_design/chapter.md): 2.2 The method | run | [`estimator.py`](16_system_design/code/estimator.py) |
| Temporal | Durable workflows | [2](02_apis_backend/chapter.md): 4.10 Queues and durable jobs | NOT RUN | [`tool_temporal.py`](02_apis_backend/code/tool_temporal.py) |
| tenacity | Retry library | [2](02_apis_backend/chapter.md): 4.3 Retry policy | run | [`tool_libraries.py`](02_apis_backend/code/tool_libraries.py) |
| TensorRT LLM | NVIDIA's serving engine | [11](11_serving_cost/chapter.md): Tools in this chapter | NOT RUN | [`gpu/other_engines.sh`](11_serving_cost/code/gpu/other_engines.sh) |
| Terraform | Multi-cloud infrastructure as code | [15](15_cloud/chapter.md): 5.8 Infrastructure as code (Terraform) | run | [`terraform/aws/main.tf`](15_cloud/code/terraform/aws/main.tf) |
| Tesseract | Classic OCR engine | [14](14_multimodal/chapter.md): 6.1 OCR against small VLMs (`ex01`) | run | [`ex01_ocr_vs_vlm.py`](14_multimodal/code/ex01_ocr_vs_vlm.py) |
| TextGrad | Prompt rewriting from written criticism | [3](03_prompt_context/chapter.md): 4.15 Automatic prompt optimisation | NOT RUN | [`other_providers.py`](03_prompt_context/code/other_providers.py) |
| TGI | Hugging Face server, maintenance mode | [11](11_serving_cost/chapter.md): Tools in this chapter | NOT RUN | [`gpu/other_engines.sh`](11_serving_cost/code/gpu/other_engines.sh) |
| tiktoken | OpenAI's tokenizer | [1](01_llm_foundations/chapter.md): Tools in this chapter | NOT RUN | snippet in chapter |
| Tinker | Hosted training loop | [10](10_fine_tuning/chapter.md): Tools in this chapter | NOT RUN | [`not_run/tinker_sft.py`](10_fine_tuning/code/not_run/tinker_sft.py) |
| torchtune | PyTorch recipes, wound down | [10](10_fine_tuning/chapter.md): Tools in this chapter | no example |  |
| Triton Inference Server | NVIDIA general model server | [11](11_serving_cost/chapter.md): Tools in this chapter | NOT RUN | [`gpu/other_engines.sh`](11_serving_cost/code/gpu/other_engines.sh) |
| TRL | SFT, DPO and RL trainers | [10](10_fine_tuning/chapter.md): 4.5 SFT and instruction tuning | run | [`ex04_lora_sft.py`](10_fine_tuning/code/ex04_lora_sft.py) |
| TruLens | LLM feedback functions | [6](06_evaluation/chapter.md): 4.11 Evaluation libraries | no example |  |
| TypeScript MCP SDK | Official Node package for MCP | [9](09_mcp_protocols/chapter.md): 4.2 Choosing how to build a server | run | [`typescript/server.mjs`](09_mcp_protocols/code/typescript/server.mjs) |
| Unity Catalog | Databricks permissions and registry | [15](15_cloud/chapter.md): 4.14 Databricks and PySpark for GenAI | NOT RUN |  |
| Unsloth | Fast, low-memory fine-tuning | [10](10_fine_tuning/chapter.md): Tools in this chapter | NOT RUN | [`not_run/unsloth_qlora.py`](10_fine_tuning/code/not_run/unsloth_qlora.py) |
| Unstructured | Typed elements from many file types | [4](04_embeddings_search/chapter.md): 4.6 Ingestion | run | [`ex12_more_tools.py`](04_embeddings_search/code/ex12_more_tools.py) |
| Uvicorn and Gunicorn | Python web servers | [2](02_apis_backend/chapter.md): 4.5 Backend frameworks | run | [`app.py`](02_apis_backend/code/app.py) |
| Vector databases (choosing) | Stores built for nearest-neighbour search | [4](04_embeddings_search/chapter.md): 4.3 Vector stores compared | run | [`ex09_vector_dbs.py`](04_embeddings_search/code/ex09_vector_dbs.py) |
| verl and OpenRLHF | Large-scale RL training | [10](10_fine_tuning/chapter.md): Tools in this chapter | no example |  |
| Vespa | Search and ranking engine | [4](04_embeddings_search/chapter.md): 4.3 Vector stores compared | run offline | [`ex12_more_tools.py`](04_embeddings_search/code/ex12_more_tools.py) |
| vLLM | GPU serving engine | [11](11_serving_cost/chapter.md): Tools in this chapter | NOT RUN | [`gpu/vllm_serve.sh`](11_serving_cost/code/gpu/vllm_serve.sh) |
| Voice agents | Speech in, model, speech out | [14](14_multimodal/chapter.md): 2.8 Voice agents | run | [`ex07_voice_agent.py`](14_multimodal/code/ex07_voice_agent.py) |
| Weaviate | Vector database | [4](04_embeddings_search/chapter.md): 4.3 Vector stores compared | NOT RUN | [`ex11_hosted_not_run.py`](04_embeddings_search/code/ex11_hosted_not_run.py) |
| WebSocket | Two-way connection | [2](02_apis_backend/chapter.md): 2.12 Streaming | run | [`tool_web.py`](02_apis_backend/code/tool_web.py) |
| Weights & Biases and Trackio | Experiment tracking | [10](10_fine_tuning/chapter.md): Tools in this chapter | no example |  |
| Zep and Graphiti | Memory service and temporal graph | [7](07_agents/chapter.md): Short examples for tools without a file in `code/` | run offline | [`tool_hosted_memory.py`](07_agents/code/tool_hosted_memory.py) |
