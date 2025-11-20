from pydantic import BaseModel, Field
from langchain.tools import tool
from src.financial_tool_workflow import workflow

## FinancialDataExtractorTool: 
# A robust tool designed to understand quarterly financial reports and extract key financial metrics (e.g., Total Revenue, Net Profit, Operating Margin).

# ---------- Tool input schemas ----------
class FinancialDataExtractorInput(BaseModel):
    """Structured input for FinancialDataExtractorTool."""
    topic_title: str = Field(
        description="Main topic title for the financial insights extraction requests, e.g., 'total revenue for last three quarters'"
    )
    initial_search_query_count: int = Field(
        default=6,
        description="The number of initial search queries to generate. e.g., 6"
    )

# ---------- Tools ----------
@tool("FinancialDataExtractorTool", args_schema=FinancialDataExtractorInput, description="To extract financial insights i.e revenue, profit, margins, etc. from the annual and quarterly reports.")
def FinancialDataExtractorTool(
    topic_title: str,
    initial_search_query_count: int = 6,
) -> str:
    """
    Extract financial insights from the annual_reports collection based on the topic title and initial search query count.
    Returns a JSON string: { 'response': str }
    """
    try:
        initial_state = {
            "topic_title": topic_title,
            "initial_search_query_count": initial_search_query_count,
        }
        final_answer = workflow.invoke(
            initial_state
        )
        if final_answer.get("messages") and len(final_answer["messages"]) > 0:
            final_message = final_answer["messages"][-1]
            if hasattr(final_message, 'content'):
                payload = { "response": final_message.content}
            else:
                payload = { "response": final_message}
        else:
            payload = { "response": "No messages in final answer"}
        return payload
    except Exception as err:
        return { "error": f"General error in FinancialDataExtractorTool: {str(err)}"}