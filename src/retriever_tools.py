import json
from typing import Optional, Dict, Any, List
from datetime import datetime
import chromadb
from pydantic import BaseModel, Field
from langchain.tools import tool
from langchain_openai import ChatOpenAI
from src.configuration import settings
from src.prompts import RELEVANCE_FILTER_USER, RELEVANCE_FILTER_SYSTEM_PROMPT

# ---------- Configuration ----------
CHROMA_DB_PATH = settings.chroma_db_path
ANNUAL_COLLECTION = settings.annual_collection_name
QUARTERLY_COLLECTION = settings.quarterly_collection_name

# Embedding Model Initialization
from langchain_huggingface import HuggingFaceEmbeddings
embed_model = HuggingFaceEmbeddings(
    model_name=settings.embedding_model_name,
    model_kwargs={"device": settings.embedding_model_device},
    cache_folder=settings.embedding_model_cache_folder
)

# ---------- Helper: connect to Chroma ----------
def _get_collection(name: str):
    client = chromadb.PersistentClient(
        path=CHROMA_DB_PATH,
    )
    return client.get_collection(name=name)

# ---------- Helper: API key management ----------
def _get_next_api_key() -> str:
    """Get next API key from settings with rotation."""
    settings.api_key_index = (settings.api_key_index + 1) % len(settings.api_keys)
    return settings.api_keys[settings.api_key_index]


# ---------- Helper: Filter relevant chunks using LLM ----------
def _filter_relevant_chunks(query_text: str, hits: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Filter retrieved chunks using LLM to identify relevant ones.
    Returns only chunks that the LLM deems relevant to the query.
    """
    if not hits:
        return hits
    
    try:
        # Prepare chunk data for LLM
        chunks_for_llm = []
        for idx, hit in enumerate(hits):
            chunk_id = hit.get("source", {}).get("id", f"chunk_{idx}")
            chunk_text = hit.get("text", "")[:1000]  # Limit text length for efficiency
            chunks_for_llm.append({
                "id": chunk_id,
                "text": chunk_text
            })
        
        # Create user prompt
        user_prompt = RELEVANCE_FILTER_USER.format(query_text=query_text, chunks_for_llm=json.dumps(chunks_for_llm, ensure_ascii=False, indent=2))

        # Initialize LLM
        api_key = _get_next_api_key()
        llm = ChatOpenAI(
            model=settings.model_name,
            api_key=api_key,
            base_url=settings.base_url,
            reasoning_effort=settings.reasoning_effort,
            temperature=0.1,  # Low temperature for consistent filtering
        )
        
        # Call LLM
        messages = [
            {"role": "system", "content": RELEVANCE_FILTER_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt}
        ]
        
        response = llm.invoke(messages)
        response_content = response.content.strip()
        
        # Clean JSON response (remove markdown code blocks if present)
        response_content = response_content.replace("```json", "").replace("```", "").strip()
        
        # Parse LLM response
        filter_result = json.loads(response_content)
        relevant_ids = set(filter_result.get("relevant_chunk_ids", []))
        
        # Filter hits based on relevant IDs
        filtered_hits = [
            hit for hit in hits 
            if hit.get("source", {}).get("id") in relevant_ids
        ]
        
        return filtered_hits if filtered_hits else hits  # Return original if all filtered out
        
    except Exception as e:
        # On any error, return original hits (fail gracefully)
        print(f"Warning: LLM relevance filtering failed: {str(e)}. Returning all chunks.")
        return hits

# ---------- Tool input schemas ----------
class ChromaQueryInput(BaseModel):
    """Structured input for Chroma collection queries."""
    query_text: str = Field(
        description="Semantic query texts; may be ignored if no embeddings exist, fallback to content filters"
    )
    n_results: int = Field(
        default=8, description="Number of results to return"
    )
    where: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Chroma metadata filter (e.g., {'year': 2024})",
    )

# ---------- Tools ----------
@tool("query_annual_reports", args_schema=ChromaQueryInput)
def query_annual_reports(
    query_text: str,
    n_results: int = 8,
    where: Optional[Dict[str, Any]] = None,
) -> str:
    """
    Query the annual_reports collection with metadata/content filters and return grounded chunks with sources.
    Returns a JSON string: { 'hits': [ { 'text': str, 'score': float|None, 'source': {...} } ], 'used': {...} }
    """
    try:
        col = _get_collection(ANNUAL_COLLECTION)
        query_vec = embed_model.embed_query(str(query_text))
        
        used_op = "query"
        try:
            results = col.query(
                query_embeddings=query_vec,
                n_results=n_results,
                where=where,
            )
        except Exception as e_query:
            used_op = "get"
            error_message = str(e_query)
            if 'where' in error_message and where is not None:
                return json.dumps({"error": f"Invalid 'where' filter provided: {error_message}", "used": {"op": "get", "where": where, "n_results": n_results, "query_text": query_text}})
            try:
                results = col.get(where=where, limit=n_results)
            except Exception as e_get:
                return json.dumps({"error": f"Failed to query with get operation: {str(e_get)}", "used": {"op": "get", "where": where, "n_results": n_results, "query_text": query_text}})

        hits = []
        if used_op == "query":
            for docs, metas, ids, dists in zip(
                results.get("documents", []),
                results.get("metadatas", []),
                results.get("ids", []),
                results.get("distances", []),
            ):
                for text, meta, id_, dist in zip(docs, metas, ids, dists):
                    if not text:
                        continue
                    hits.append({
                        "text": text,
                        "score": float(dist) if dist is not None else None,
                        "source": {
                            "id": id_,
                            "filename": meta.get("filename"),
                            "file_path": meta.get("file_path"),
                            "page_number": meta.get("page_number"),
                            "year": meta.get("year"),
                            "fiscal_year": meta.get("fiscal_year"),
                            "report_type": meta.get("report_type"),
                            "has_tables": meta.get("has_tables"),
                            "ingestion_date": meta.get("ingestion_date"),
                        },
                    })
        else:
            docs = results.get("documents", []) or []
            metas = results.get("metadatas", []) or []
            ids = results.get("ids", []) or []
            for text, meta, id_ in zip(docs, metas, ids):
                if not text:
                    continue
                hits.append({
                    "text": text,
                    "score": None,
                    "source": {
                        "id": id_,
                        "filename": meta.get("filename"),
                        "file_path": meta.get("file_path"),
                        "page_number": meta.get("page_number"),
                        "year": meta.get("year"),
                        "fiscal_year": meta.get("fiscal_year"),
                        "report_type": meta.get("report_type"),
                        "has_tables": meta.get("has_tables"),
                        "ingestion_date": meta.get("ingestion_date"),
                    },
                })

        # Filter chunks using LLM for relevance
        # hits = _filter_relevant_chunks(query_text, hits)

        payload = {
            "hits": hits,
            "used": {
                "op": used_op,
                "where": where,
                "n_results": n_results,
                "query_text": query_text,
                "timestamp": datetime.utcnow().isoformat(),
            },
            "collection": ANNUAL_COLLECTION,
        }
        return json.dumps(payload, ensure_ascii=False)
    except Exception as err:
        return json.dumps({"error": f"General error in query_annual_reports: {str(err)}"})


@tool("query_quarterly_reports", args_schema=ChromaQueryInput)
def query_quarterly_reports(
    query_text: str,
    n_results: int = 8,
    where: Optional[Dict[str, Any]] = None,
) -> str:
    """
    Query the quarterly_reports collection with metadata/content filters and return grounded chunks with sources.
    Returns a JSON string: { 'hits': [ { 'text': str, 'score': float|None, 'source': {...} } ], 'used': {...} }
    """
    try:
        col = _get_collection(QUARTERLY_COLLECTION)
        query_vec = embed_model.embed_query(str(query_text))
        
        used_op = "query"
        try:
            results = col.query(
                query_embeddings=query_vec,
                n_results=n_results,
                where=where,
            )
        except Exception as e_query:
            used_op = "get"
            error_message = str(e_query)
            if 'where' in error_message and where is not None:
                return json.dumps({"error": f"Invalid 'where' filter provided: {error_message}", "used": {"op": "get", "where": where, "n_results": n_results, "query_text": query_text}})
            try:
                results = col.get(where=where, limit=n_results)
            except Exception as e_get:
                return json.dumps({"error": f"Failed to query with get operation: {str(e_get)}", "used": {"op": "get", "where": where, "n_results": n_results, "query_text": query_text}})

        hits = []
        if used_op == "query":
            for docs, metas, ids, dists in zip(
                results.get("documents", []),
                results.get("metadatas", []),
                results.get("ids", []),
                results.get("distances", []),
            ):
                for text, meta, id_, dist in zip(docs, metas, ids, dists):
                    if not text:
                        continue
                    hits.append({
                        "text": text,
                        "score": float(dist) if dist is not None else None,
                        "source": {
                            "id": id_,
                            "filename": meta.get("filename"),
                            "file_path": meta.get("file_path"),
                            "page_number": meta.get("page_number"),
                            "year": meta.get("year"),
                            "quarter": meta.get("quarter"),
                            "month": meta.get("month"),
                            "month_num": meta.get("month_num"),
                            "report_type": meta.get("report_type"),
                            "has_tables": meta.get("has_tables"),
                            "ingestion_date": meta.get("ingestion_date"),
                        },
                    })
        else:
            docs = results.get("documents", []) or []
            metas = results.get("metadatas", []) or []
            ids = results.get("ids", []) or []
            for text, meta, id_ in zip(docs, metas, ids):
                if not text:
                    continue
                hits.append({
                    "text": text,
                    "score": None,
                    "source": {
                        "id": id_,
                        "filename": meta.get("filename"),
                        "file_path": meta.get("file_path"),
                        "page_number": meta.get("page_number"),
                        "year": meta.get("year"),
                        "quarter": meta.get("quarter"),
                        "month": meta.get("month"),
                        "month_num": meta.get("month_num"),
                        "report_type": meta.get("report_type"),
                        "has_tables": meta.get("has_tables"),
                        "ingestion_date": meta.get("ingestion_date"),
                    },
                })

        # Filter chunks using LLM for relevance
        hits = _filter_relevant_chunks(query_text, hits)

        payload = {
            "hits": hits,
            "used": {
                "op": used_op,
                "where": where,
                "n_results": n_results,
                "query_text": query_text,
                "timestamp": datetime.utcnow().isoformat(),
            },
            "collection": QUARTERLY_COLLECTION,
        }
        return json.dumps(payload, ensure_ascii=False)
    except Exception as err:
        return json.dumps({"error": f"General error in query_quarterly_reports: {str(err)}"})