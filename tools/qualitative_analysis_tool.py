from pydantic import BaseModel, Field
from langchain.tools import tool
from src.qualitative_analysis_tool_workflow import workflow

## QualitativeAnalysisTool: 
# A RAG-based tool that performs semantic search and analysis across 2-3 past earnings call transcripts to identify recurring themes, management sentiment, and forward-looking statements.

# ---------- Tool input schemas ----------
class QualitativeAnalysisInput(BaseModel):
    """Structured input for QualitativeAnalysisTool."""
    search_query: str = Field(
        description="The search query to perform qualitative analysis on. e.g., 'management sentiment in 2024 Q3 earnings call', 'management description of statements and themes in 2024 Q3 earnings call'"
    )

# ---------- Tools ----------
@tool("QualitativeAnalysisTool", args_schema=QualitativeAnalysisInput, description="To performs semantic search and analysis across 2-3 past earnings call transcripts to identify recurring themes, management sentiment, and forward-looking statements.")
def QualitativeAnalysisTool(
    search_query: str
) -> str:
    """
    Perform qualitative analysis across 2-3 past earnings call transcripts based on the search query.
    Returns a JSON string: { 'response': str }
    """
    try:
        final_answer = workflow.run(search_query)
        return final_answer
    except Exception as err:
        return { "error": f"General error in QualitativeAnalysisTool: {str(err)}"}