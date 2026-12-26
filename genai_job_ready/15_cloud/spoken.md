# Chapter 15, spoken version: GenAI on the cloud

This is the voice version. Listen once, then explain each part aloud in your own words.

One warning first. Nothing in this chapter was run in a real cloud account. The cloud code was checked offline, and the data pipeline and model tracking were run on one computer. Names and prices change quickly, so check them before an interview.

## The idea

A generative AI system in any cloud has the same boxes. Somebody logs in. A request reaches your application. The application searches your documents, checks safety rules, calls a model, and writes logs. Documents arrive through a data pipeline. Every cloud sells these boxes under its own names. Learn the boxes, then learn the names.

## Amazon

On Amazon, the model service is Bedrock. You call many models in one way, using the Converse interface. Always read why the model stopped. It may have finished, asked for a tool, run out of length, or been blocked.

Bedrock can also run retrieval for you, which is called Knowledge Bases. It has Guardrails for safety and personal data. Remember one gap. In the Converse interface, the guardrail does not check what your tools return, so check retrieved text yourself. For agents, use AgentCore. The older Bedrock Agents is closed to new customers, so say that if someone asks.

SageMaker is different. Bedrock is for using a model. SageMaker is for running your own model on machines you choose.

For your application code, use Lambda for short bursts, containers on ECS for a steady service, and Kubernetes on EKS if your team already runs it.

## Microsoft

On Azure, the platform is now called Microsoft Foundry. You create a deployment of a model and call it by the name you gave it. Use identity instead of keys.

Know the deployment types. Global means your request can be processed anywhere. Data zone means inside a larger zone. Regional means inside your own geography. Provisioned means you reserve capacity and pay for it by time.

Azure AI Search does keyword search, vector search and reranking together. To deploy your own model, use Azure Machine Learning. Put the new version beside the old one, send it a copy of traffic first, then a small share, then everything. Keep a way back.

## Google

Google has renamed Vertex AI to Gemini Enterprise Agent Platform. People still say Vertex. You use the Google Gen AI library, and Cloud Run or Kubernetes for your application.

## Databricks

Databricks is popular where company data already lives. Spark splits data work across many machines. A common pattern has three layers: raw data, cleaned data, and ready-to-search pieces. Only compute embeddings for pieces that changed. MLflow keeps model versions, and you promote one by moving a label called an alias.

## Security and India

Three habits matter. Programs use identities, not passwords. Traffic to the model stays on a private network. The permission filter runs inside the search, using groups from the login, never from the user's message.

For data staying in India, check where processing happens, not only where files are stored. On Amazon there is an India routing option for some Claude models. Some safety features can send data outside India. On Azure in South India, the newest models were offered only as global or Asia Pacific zone deployments, and both can process data outside India. So say early that new and local may not come together.

## Cost

Measure tokens for each request. Then shorten the context, reuse the cached part of the prompt, use a smaller model for easy questions, and do offline work in batches. Buy reserved capacity only when the traffic is steady.

## Say it in an interview

I choose the cloud where the data and identity already are. Then I check that the model is available in the right region. I use identities instead of keys, private endpoints, a permission filter in retrieval, limits and retries for throttling, monitoring with a budget, and a release with rollback. Everything is written as code, so it can be reviewed and repeated.

## Check yourself

What is the difference between using a model and running a model? Why can a routing option break a data rule? Why must the group come from the login? What would you check first if the bill doubled?
