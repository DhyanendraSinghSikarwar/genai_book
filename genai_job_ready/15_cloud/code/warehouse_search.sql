-- Vector search inside a data warehouse. NOT RUN (no account).
-- Syntax from search results of the vendor docs; check the reference before use.

-- Snowflake: a managed hybrid search service over a table.
CREATE OR REPLACE CORTEX SEARCH SERVICE policy_search
  ON chunk_text
  ATTRIBUTES department              -- only these columns can be filtered on
  WAREHOUSE = app_wh
  TARGET_LAG = '1 hour'
  AS SELECT chunk_text, department, source FROM policy_chunks;

-- BigQuery: nearest neighbours of one query embedding (exact search without a vector index).
SELECT base.source, base.chunk_text, distance
FROM VECTOR_SEARCH(
  TABLE rag.policy_chunks, 'embedding',
  (SELECT @query_embedding AS embedding),
  top_k => 5, distance_type => 'COSINE');
