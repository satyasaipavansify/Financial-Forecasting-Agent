"""Agent orchestrator using LangChain."""

from langchain.agents import create_agent
from langchain_openai import ChatOpenAI
from typing import Dict, Any
from src.configuration import settings
from langfuse import Langfuse
from langfuse.langchain import CallbackHandler
from src.prompts import get_current_date, forcast_agent_user_instructions
from tools import FinancialDataExtractorTool, QualitativeAnalysisTool
import json
import re
import uuid
from langgraph.checkpoint.memory import InMemorySaver

api_keys = settings.api_keys


def get_next_api_key() -> str:
    settings.api_key_index = (settings.api_key_index + 1) % len(api_keys)
    return api_keys[settings.api_key_index]


from langchain.agents.middleware import ToolCallLimitMiddleware
middleware = [
    ToolCallLimitMiddleware(
        tool_name="FinancialDataExtractorTool",
        run_limit=6,
        exit_behavior="continue"
    ),
    ToolCallLimitMiddleware(
        tool_name="QualitativeAnalysisTool",
        run_limit=3,
        exit_behavior="continue"
    )
]

class ForecastAgent:
    """Main agent for generating financial forecasts."""

    def generate_forecast(
        self,
        task: str,
    ) -> Dict[str, Any]:
        """
        Generate a forecast based on the given task.

        Args:
            task: The analytical task description
            document_paths: Optional dict with 'quarterly' and 'transcript' keys containing file paths

        Returns:
            Dictionary containing the forecast
        """
        try:
            max_retries = 2
            last_raw_output = None
            thread_id = str(uuid.uuid4())
            if settings.langfuse_tracing_enabled:
                langfuse = Langfuse(
                    secret_key=settings.langfuse_secret_key,
                    public_key=settings.langfuse_public_key,
                    host=settings.langfuse_endpoint
                )
                if langfuse.auth_check():
                    print("Langfuse client is authenticated and ready!")
                    langfuse_handler = CallbackHandler(public_key=settings.langfuse_public_key)
                else:
                    print("Langfuse authentication failed. Please check your credentials and host.")
                    langfuse_handler = None
            else:
                langfuse_handler = None

            for attempt in range(1, max_retries + 1):
                try:
                    forcast_agent_user_instructions_formatted = (
                        forcast_agent_user_instructions.format(
                            current_date=get_current_date()
                        )
                    )
                    print(
                        f"Forcast agent user instructions formatted: {forcast_agent_user_instructions_formatted}"
                    )
                    tools = [FinancialDataExtractorTool, QualitativeAnalysisTool]
                    print(f"Available tools: {[tool.name for tool in tools]}")
                    api_key = get_next_api_key()
                    print(
                        f"Using API key index: {settings.api_key_index % len(api_keys)}"
                    )
                    llm = ChatOpenAI(
                        model=settings.model_name,
                        api_key=api_key,
                        base_url=settings.base_url,
                        reasoning_effort=settings.reasoning_effort,
                    )
                    print(f"Initialized LLM: {settings.model_name}")
                    agent = create_agent(
                        model=llm,
                        tools=tools,
                        system_prompt=forcast_agent_user_instructions_formatted,
                        debug=True,
                        checkpointer=InMemorySaver(),  
                        middleware=middleware,
                    )

                    if settings.langfuse_tracing_enabled and langfuse_handler is not None:
                        config = {"recursion_limit": 14, "callbacks": [langfuse_handler], "run_name": "forecast_agent", "thread_id": thread_id }
                    else:
                        config = {"recursion_limit": 14, "thread_id": thread_id }

                    result = agent.invoke(
                        {
                            "messages": [
                                {
                                    "role": "user",
                                    "content": f"""Note: If tool call limits are exceeded, generate the final output using the information already available and provide a partial response if necessary. Avoid repeatedly attempting to call tools to produce the final output. Instead, stop and complete the response with the existing data. Input Task/Question: {task}
                                    """,
                                }
                            ]
                        },
                        config=config
                    )

                    print("\n=== FINAL ANSWER ===\n")
                    print("================" * 10)
                    print(f"Final Answer: {result['messages'][-1].content}")
                    print("================" * 10)
                    output_text = result["messages"][-1].content
                    last_raw_output = output_text
                    json_match = re.search(r"\{.*\}", output_text, re.DOTALL)
                    if json_match:
                        try:
                            forecast_json = json.loads(json_match.group())
                            return {
                                "status": "success",
                                "forecast": forecast_json,
                                "raw_output": output_text,
                            }
                        except json.JSONDecodeError:
                            pass
                    if attempt == max_retries:
                        return {
                            "status": "error",
                            "forecast": {
                                "raw_analysis": result['messages'][-1].content,
                                "note": "JSON not found in model output after retries.",
                            },
                            "raw_output": output_text,
                        }
                except Exception as e:
                    if attempt == max_retries:
                        result_obj = locals().get("result")
                        return {
                            "status": "error",
                            "forecast": {
                                "raw_analysis": result['messages'][-1].content,
                                "note": f"Final failure: {e}",
                            },
                            "raw_output": last_raw_output,
                        }

        except Exception as e:
            return {"status": "error", "error": str(e), "forecast": None}
