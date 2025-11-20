import json
from dataclasses import dataclass
from typing import Any, Dict, List, Optional
from langchain_core.prompts import PromptTemplate
from langchain_openai import ChatOpenAI  
from src.configuration import settings
from src.prompts import FILTER_EXTRACTION_SYSTEM, FILTER_EXTRACTION_USER, FOLLOWUPS_SYSTEM, FOLLOWUPS_USER, SYNTHESIS_SYSTEM, SYNTHESIS_USER
import chromadb
from langchain_huggingface import HuggingFaceEmbeddings
from pathlib import Path

# -----------------------------
# Utility dataclasses
# -----------------------------
@dataclass
class RetrievalQuery:
    query_text: str
    where: Optional[Dict[str, Any]]  # Chroma where filter

@dataclass
class RetrievedChunk:
    text: str
    metadata: Dict[str, Any]


## Utility Functions
QUARTER_MAP = {
        'Jan': 'Q4', 'January': 'Q4',
        'Feb': 'Q4', 'February': 'Q4',
        'Mar': 'Q4', 'March': 'Q4',
        'Apr': 'Q1', 'April': 'Q1',
        'May': 'Q1',
        'Jun': 'Q1', 'June': 'Q1',
        'Jul': 'Q2', 'July': 'Q2',
        'Aug': 'Q2', 'August': 'Q2',
        'Sep': 'Q2', 'September': 'Q2',
        'Oct': 'Q3', 'October': 'Q3',
        'Nov': 'Q3', 'November': 'Q3',
        'Dec': 'Q3', 'December': 'Q3'
    }
    
MONTH_NUM_MAP = {
    'Jan': 1, 'January': 1,
    'Feb': 2, 'February': 2,
    'Mar': 3, 'March': 3,
    'Apr': 4, 'April': 4,
    'May': 5,
    'Jun': 6, 'June': 6,
    'Jul': 7, 'July': 7,
    'Aug': 8, 'August': 8,
    'Sep': 9, 'September': 9,
    'Oct': 10, 'October': 10,
    'Nov': 11, 'November': 11,
    'Dec': 12, 'December': 12
}

api_keys = settings.api_keys

# -----------------------------
# Helper: normalize where filters to meet single top-level operator rule
# -----------------------------
def _validate_where(where_obj: Dict[str, Any]) -> Dict[str, Any]:
    """
    Enforce field-first operator format:
      - {"year": {"$gte": 2023}}
      - {"quarter": {"$eq": "Q3"}}
      - {"$and": [ {...}, {...} ]}
      - {"$or":  [ {...}, {...} ]}
    Fallback: {"year": {"$gte": 2023}}
    """
    def _is_field_clause(obj):
        if not isinstance(obj, dict) or len(obj) != 1:
            return False
        field, inner = next(iter(obj.items()))
        if field not in ("year", "quarter"):
            return False
        if not isinstance(inner, dict) or len(inner) != 1:
            return False
        op, val = next(iter(inner.items()))
        if field == "year" and op in ("$eq", "$gt", "$gte", "$lt", "$lte") and isinstance(val, int):
            return True
        if field == "quarter" and op == "$eq" and val in ("Q1","Q2","Q3","Q4"):
            return True
        return False

    if not isinstance(where_obj, dict) or len(where_obj) != 1:
        return {"year": {"$gte": 2023}}

    key = next(iter(where_obj.keys()))
    if key in ("$and", "$or"):
        arr = where_obj.get(key)
        if not isinstance(arr, list) or len(arr) < 2:
            return {"year": {"$gte": 2023}}
        if all(_is_field_clause(item) for item in arr):
            return where_obj
        return {"year": {"$gte": 2023}}

    # Single field clause
    if _is_field_clause(where_obj):
        return where_obj

    return {"year": {"$gte": 2023}}


# -----------------------------
# Helper: deduplicate and cap evidence
# -----------------------------
def _dedupe_and_cap(chunks: List[RetrievedChunk], cap: int = 150) -> List[RetrievedChunk]:
    """
    Remove duplicate retrieved chunks (multiple variants often hit the same text)
    and cap total results to avoid token explosion during synthesis.
    """
    print(f"Deduping and capping chunks to {cap}...")
    seen = set()
    deduped = []
    for c in chunks:
        key = (c.metadata.get("filename"), c.metadata.get("page_number"), c.metadata.get("collection_name"), hash(c.text[:200]))
        if key in seen:
            continue
        seen.add(key)
        deduped.append(c)
        if len(deduped) >= cap:
            break
    return deduped

def get_next_api_key() -> str:
    settings.api_key_index = (settings.api_key_index + 1) % len(api_keys)
    return api_keys[settings.api_key_index]

class QualitativeAnalysisToolWorkflow:
    """
    Ingest financial documents (annual and quarterly reports) into ChromaDB
    with metadata filtering for quarters and years.
    """    
    def __init__(self, chroma_db_path: str = settings.chroma_db_path):
        """
        Initialize the Qualitative Analysis Tool Workflow.
        """
        self.chroma_db_path = Path(chroma_db_path)
        self.chroma_db_path.mkdir(parents=True, exist_ok=True)
        
        self.client = chromadb.PersistentClient(
            path=str(self.chroma_db_path),
        )
        
        self.conference_meet_ppt_collection = self.client.get_or_create_collection(
            name=settings.conference_meet_ppt_collection_name,
            metadata={
                "description": "Conference meeting presentations (ppt converted to pdf) with month and year metadata"
            },
        )

        self.conference_meet_transcript_collection = self.client.get_or_create_collection(
            name=settings.conference_meet_transcript_collection_name,
            metadata={
                "description": "Conference meeting transcripts with month and year metadata"
            },
        )
        
        self.embeddings = HuggingFaceEmbeddings(
            model_name=settings.embedding_model_name,
            model_kwargs={"device": settings.embedding_model_device},
            cache_folder=settings.embedding_model_cache_folder
        )

    def _query_collection(self, collection, query_text: str, where: Optional[Dict[str, Any]], embedding_model: HuggingFaceEmbeddings, k: int = 10) -> List[RetrievedChunk]:
        print(f"Querying collection: {collection.name}")
        print(f"Query text: {query_text}")
        print(f"Where: {where}")
        print(f"K: {k}")
        
        query_embeddings = embedding_model.embed_query(query_text)

        print(f"Query embeddings: {query_embeddings}")

        collection_name = collection.name

        print(f"Collection name: {collection_name}")

        results = collection.query(
            query_embeddings=query_embeddings,
            n_results=k,
            where=where or {}
        )

        print(f"Results: {results}")

        out: List[RetrievedChunk] = []
        docs = results.get("documents", [[]])[0] if results.get("documents") else []
        metas = results.get("metadatas", [[]])[0] if results.get("metadatas") else []
        for meta in metas:
            meta["collection_name"] = collection_name

        for text, meta in zip(docs, metas):
            out.append(RetrievedChunk(text=text, metadata=meta))
        return out
        
    def _extract_filters(self, user_query: str) -> Dict[str, Any]:
        try:
            api_key = get_next_api_key()
            print(f"Using API key index: {settings.api_key_index % len(api_keys)}")
            llm = ChatOpenAI(
                model=settings.model_name,
                api_key=api_key,
                base_url=settings.base_url,
                reasoning_effort=settings.reasoning_effort
            )
            prompt = PromptTemplate(input_variables=["query"], template=FILTER_EXTRACTION_USER)
            msg = [
                {"role": "system", "content": FILTER_EXTRACTION_SYSTEM},
                {"role": "user", "content": prompt.format(query=user_query)},
            ]
            resp = llm.invoke(msg)
            data = json.loads(resp.content)
        except Exception:
            data = {
                "where": {"year": {"$gte": 2023}},
                "needs_collections": ["conference_meet_ppt", "conference_meet_transcript"],
            }
        where = _validate_where(data.get("where", {"year": {"$gte": 2023}}))
        return {"where": where, "needs": ["conference_meet_ppt", "conference_meet_transcript"]}


    def _generate_followups(self, user_query: str) -> List[str]:
        try:
            api_key = get_next_api_key()
            print(f"Using API key index: {settings.api_key_index % len(api_keys)}")
            llm = ChatOpenAI(
                model=settings.model_name,
                api_key=api_key,
                base_url=settings.base_url,
                reasoning_effort=settings.reasoning_effort
            )
            prompt = PromptTemplate(input_variables=["query"], template=FOLLOWUPS_USER)
            msg = [
                {"role": "system", "content": FOLLOWUPS_SYSTEM},
                {"role": "user", "content": prompt.format(query=user_query)},
            ]
            resp = llm.invoke(msg)
            lst = json.loads(resp.content)
            if isinstance(lst, list) and len(lst) == 10:
                return lst
        except Exception:
            pass
        # Fallback set of 10 if parsing fails
        return [
            "What recurring themes does management emphasize across recent calls?",
            "How does management describe demand trends and customer pipeline?",
            "What forward-looking guidance and catalysts are highlighted?",
            "What risks or headwinds are repeatedly mentioned?",
            "How does leadership characterize competitive positioning?",
            "What tone and sentiment shifts are evident across quarters?",
            "What cost, margin, or efficiency levers are prioritized?",
            "What product or roadmap updates signal future direction?",
            "How do macroeconomic factors influence their outlook?",
            "What execution plans and milestones are tracked?"
        ]

    def _retrieve(self, followups: List[str], k_per_variant: int = 10) -> List[RetrievedChunk]:
        all_chunks: List[RetrievedChunk] = []
        for qtext in followups:
            per_followup_filter = self._extract_filters(qtext)["where"]
            print (">>>>>>>>>>>>"*20)
            print(f"Followup: {qtext}")
            print(f"Filter: {per_followup_filter}")
            print (">>>>>>>>>>>>"*20)
            ppt_hits = self._query_collection(
                self.conference_meet_ppt_collection,
                qtext,
                per_followup_filter,
                self.embeddings,
                k=k_per_variant
            )
            tr_hits = self._query_collection(
                self.conference_meet_transcript_collection,
                qtext,
                per_followup_filter,
                self.embeddings,
                k=k_per_variant
            )
            all_chunks.extend(ppt_hits)
            all_chunks.extend(tr_hits)
        return all_chunks


    def _synthesize(self,user_query: str, chunks: List[RetrievedChunk]) -> Dict[str, Any]:
        evidence = []
        for c in chunks:
            print(f"Processing chunk: {c}")            
            meta = c.metadata or {}
            if hasattr(c, 'text'):
                evidence.append({
                    "text": c.text,
                    "collection_name": meta.get("collection_name"),
                    "filename": meta.get("filename"),
                    "page_number": meta.get("page_number"),
                })
            else:
                print(f"Warning: Chunk missing 'text' field: {c}")
        
        if not evidence:
            print("Warning: No evidence available for synthesis.")
            return {"answer": "Insufficient grounded evidence to answer.", "grounding": []}

        msg = [
            {"role": "system", "content": SYNTHESIS_SYSTEM},
            {"role": "user", "content": SYNTHESIS_USER.format(user_query=user_query,evidence_json=json.dumps(evidence[:300], ensure_ascii=False))},
        ]
        try:
            retry = 0
            max_retries = 2
            while retry < max_retries:
                try:
                    api_key = get_next_api_key()
                    print(f"Using API key index: {settings.api_key_index % len(api_keys)}")
                    llm = ChatOpenAI(
                        model=settings.model_name,
                        api_key=api_key,
                        base_url=settings.base_url,
                        reasoning_effort=settings.reasoning_effort
                    )
                    resp = llm.invoke(msg)
                    data = json.loads(resp.content)
                    if "answer" in data and "grounding" in data:
                        return data
                except Exception:
                    retry += 1
                    if retry < max_retries:
                        print(f"Error synthesizing final JSON on attempt {retry + 1}/{max_retries}. Retrying...")
                        continue
                    else:
                        print("Max retries reached. Returning insufficient grounded evidence to answer.")
                        return {"answer": "Insufficient grounded evidence to answer.", "grounding": []}
        except Exception:
            print("Error synthesizing final JSON. Returning insufficient grounded evidence to answer.")
            return {"answer": "Insufficient grounded evidence to answer.", "grounding": []}


    def run(self, user_query: str) -> Dict[str, Any]:
        try:
            # Step 1: generate follow-ups
            print("Generating follow-ups...")
            followups = self._generate_followups(user_query)
            print(f"Followups: {followups}")

            # Step 2: retrieve 10 chunks per variant per follow-up from both collections
            print("Retrieving chunks...")
            raw_chunks = self._retrieve(followups, k_per_variant=10)
            print(f"Raw chunks: {raw_chunks}")

            # Step 3: dedupe and cap to a reasonable synthesis size
            print("Deduping and capping chunks...")
            # Remove duplicate retrieved chunks (multiple variants often hit the same text)
            # and cap total results to avoid token explosion during synthesis.
            chunks = _dedupe_and_cap(raw_chunks, cap=250)
            print(f"Chunks: {chunks}")

            # Step 4: synthesize final JSON
            print("Synthesizing final JSON...")
            synthesis_response = self._synthesize(user_query, chunks)
            print(f"Synthesis response: {synthesis_response}")
            return synthesis_response

        except Exception as e:
            print(f"Error in run: {e}")
            return { "error": f"General error in run: {str(e)}"}

workflow = QualitativeAnalysisToolWorkflow(chroma_db_path=settings.chroma_db_path)