import json
import traceback
from dotenv import load_dotenv

load_dotenv()
from langchain_core.messages import AIMessage
from langgraph.types import Send
from langgraph.graph import StateGraph
from langgraph.graph import START, END
from langchain_core.runnables import RunnableConfig
from langchain_openai import ChatOpenAI
from langchain.agents import create_agent
from src.configuration import settings
from src.retriever_tools import (
    query_annual_reports,
    query_quarterly_reports,
)
from src.state import (
    OverallState,
    QueryGenerationState,
    ReflectionState,
    RetrievalAgentState,
)
from src.configuration import Configuration
from src.prompts import (
    get_current_date,
    query_writer_instructions,
    retrieval_agent_instructions,
    reflection_instructions,
    answer_instructions,
)
from src.logging_helper_function import (
    print_workflow,
    print_input,
    print_output,
    print_info,
    print_error,
    print_warning,
)

from langchain.agents.middleware import ToolCallLimitMiddleware

middleware = [
    ToolCallLimitMiddleware(
        tool_name="query_annual_reports", run_limit=10, exit_behavior="continue"
    ),
    ToolCallLimitMiddleware(
        tool_name="query_quarterly_reports", run_limit=10, exit_behavior="continue"
    ),
]

# Initialize Configuration
api_keys = settings.api_keys
base_url = settings.base_url
reasoning_effort = settings.reasoning_effort
model_name = settings.model_name


def get_next_api_key() -> str:
    settings.api_key_index = (settings.api_key_index + 1) % len(api_keys)
    return api_keys[settings.api_key_index]


# Node 1: Generate Query
def generate_query(state: OverallState, config: RunnableConfig) -> QueryGenerationState:
    """Node that generates a search queries based on the extracted topic title.

    Args:
        state: Current graph state containing the User's question
        config: Configuration for the runnable, including LLM provider settings

    Returns:
        Dictionary with state update, including search_query key containing the generated query
    """
    print_workflow("=" * 80)
    print_workflow("NODE: generate_query - Starting query generation")
    print_workflow("=" * 80)

    print_input(f"Research Topic: {state.get('topic_title', 'N/A')}")
    print_info(f"State keys: {list(state.keys())}")

    configurable = Configuration.from_runnable_config(config)

    if state.get("initial_search_query_count") is None:
        state["initial_search_query_count"] = configurable.number_of_initial_queries

    print_info(f"Initial search query count: {state['initial_search_query_count']}")

    retry = 0
    max_retries = 2
    result = None
    while retry < max_retries:
        try:
            print_info(f"Attempt {retry + 1}/{max_retries} to generate queries")
            api_key = get_next_api_key()
            print_info(f"Using API key index: {settings.api_key_index % len(api_keys)}")
            llm = ChatOpenAI(
                model=model_name,
                api_key=api_key,
                base_url=base_url,
                reasoning_effort=reasoning_effort,
            )
            current_date = get_current_date()
            formatted_prompt = query_writer_instructions.format(
                current_date=current_date,
                research_topic=state["topic_title"],
                number_queries=state["initial_search_query_count"],
            )
            print_input(f"Prompt sent to LLM (length: {len(formatted_prompt)} chars)")
            result = llm.invoke(formatted_prompt)
            cleaned_content = (
                result.content.replace("```json", "")
                .replace("```", "")
                .replace("json", "")
            )
            print_output(f"LLM Response (length: {len(cleaned_content)} chars)")
            print_output(f"Raw response: {cleaned_content[:200]}...")
            result = json.loads(cleaned_content)
            print_info(f"Successfully parsed JSON response")
            break
        except json.JSONDecodeError as e:
            print_error(f"JSON decode error on attempt {retry + 1}: {str(e)}")
            retry += 1
            if retry < max_retries:
                print_info("Retrying...")
                continue
            else:
                print_error("Max retries reached. Returning empty query list.")
                return {"query_list": []}
        except Exception as e:
            print_error(f"Unexpected error in generate_query: {str(e)}")
            retry += 1

    if result:
        query_list = result.get("query", [])
        print_output(f"Generated {len(query_list)} queries:")
        for idx, query in enumerate(query_list, 1):
            print_output(f"  {idx}. {query}")
        print_workflow("generate_query completed successfully")
        return {"query_list": query_list}
    else:
        print_error("No result from LLM. Returning empty query list.")
        return {"query_list": []}


def continue_to_retrieval_agent(state: QueryGenerationState):
    """Node that sends the generated search queries to the retrieval agent node.

    This is used to spawn n number of retrieval agent nodes, one for each search query.
    """
    print_workflow("=" * 80)
    print_workflow("ROUTING: continue_to_retrieval_agent - Distributing queries")
    print_workflow("=" * 80)

    query_list = state.get("query_list", [])
    print_info(f"Distributing {len(query_list)} queries to retrieval agents")

    sends = []
    for idx, search_query in enumerate(query_list):
        print_info(f"  Query {idx + 1}: {search_query[:100]}...")
        sends.append(
            Send("retrieval_agent", {"search_query": search_query, "id": int(idx)})
        )

    print_workflow(f"Created {len(sends)} Send operations")
    return sends


def retrieval_agent(state: RetrievalAgentState, config: RunnableConfig) -> OverallState:
    """Node that performs research using the native RAG tool calling using retrieval agent.
    Executes a retrieval agent call using the native RAG tool.

    Args:
        state: Current graph state containing the search query and research loop count
        config: Configuration for the runnable

    Returns:
        Dictionary with state update, including sources_gathered, research_loop_count, and retrieval_agent_result
    """
    print_workflow("=" * 80)
    print_workflow("NODE: retrieval_agent - Starting retrieval")
    print_workflow("=" * 80)

    search_query = state.get("search_query", "N/A")
    agent_id = state.get("id", "N/A")
    print_input(f"Search Query (ID: {agent_id}): {search_query}")
    print_info(f"State keys: {list(state.keys())}")

    try:
        tools = [query_annual_reports, query_quarterly_reports]
        print_info(f"Available tools: {[tool.name for tool in tools]}")

        api_key = get_next_api_key()
        print_info(f"Using API key index: {settings.api_key_index % len(api_keys)}")

        llm = ChatOpenAI(
            model=model_name,
            api_key=api_key,
            base_url=base_url,
            reasoning_effort=reasoning_effort,
        )
        print_info(f"Initialized LLM: {model_name}")

        agent = create_agent(
            model=llm,
            tools=tools,
            system_prompt=retrieval_agent_instructions,
            debug=False,
            middleware=middleware,
        )
        print_info("Created retrieval agent with tools")

        print_input(f"Invoking agent with query: {search_query[:100]}...")
        agent_response = agent.invoke(
            {
                "messages": [
                    {
                        "role": "user",
                        "content": f"""Note: If tool call limits are exceeded, generate the final output using the information already available and provide a partial response if necessary. Avoid repeatedly attempting to call tools to produce the final output. Instead, stop and complete the response with the existing data. Input Task/Question: {search_query}"""
                    }
                ]
            },
            config={"recursion_limit": 70},
        )

        agent_response_content = (
            agent_response["messages"][-1]
            .content.replace("```json", "")
            .replace("```", "")
            .replace("json", "")
        )
        print_output(
            f"Agent response received (length: {len(agent_response_content)} chars)"
        )
        print_output(f"Response preview: {agent_response_content[:200]} ...")

        if (
            agent_response_content == "Insufficient grounded evidence to answer."
            or agent_response_content is None
            or agent_response_content.strip() == ""
        ):
            print_warning("Insufficient grounded evidence to answer.")
            return {
                "sources_gathered": [],
                "search_query": [search_query],
                "research_result": [],
            }
        try:
            agent_response = json.loads(agent_response_content)
            sources_count = len(agent_response.get("grounding", []))
            answer_length = len(agent_response.get("answer", ""))

            print_output(f"Parsed JSON successfully")
            print_output(f"  - Sources gathered: {sources_count}")
            print_output(f"  - Answer length: {answer_length} chars")

            if sources_count > 0:
                print_info(f"First source: {agent_response['grounding'][0][:100]}...")

            print_workflow(f"retrieval_agent (ID: {agent_id}) completed successfully")

            return {
                "sources_gathered": agent_response["grounding"],
                "search_query": [search_query],
                "research_result": [agent_response["answer"]],
            }
        except json.JSONDecodeError as e:
            print_error(f"JSON decode error: {str(e)}")
            return {
                "sources_gathered": [],
                "search_query": [search_query],
                "research_result": [],
            }
    except Exception as e:
        print_error(f"Error in retrieval agent (ID: {agent_id}): {str(e)}")
        print_error(f"Traceback: {traceback.format_exc()}")
        return {
            "sources_gathered": [],
            "search_query": [search_query],
            "research_result": [],
        }


def reflection(state: OverallState, config: RunnableConfig) -> ReflectionState:
    """Node that identifies knowledge gaps and generates potential follow-up queries.

    Analyzes the current summary to identify areas for further research and generates
    potential follow-up queries. Uses structured output to extract
    the follow-up query in JSON format.

    Args:
        state: Current graph state containing the running summary and research topic
        config: Configuration for the runnable, including LLM provider settings

    Returns:
        Dictionary with state update, including search_query key containing the generated follow-up query
    """
    print_workflow("=" * 80)
    print_workflow("NODE: reflection - Analyzing research results")
    print_workflow("=" * 80)

    state["research_loop_count"] = state.get("research_loop_count", 0) + 1
    loop_count = state["research_loop_count"]

    print_info(f"Research loop count: {loop_count}")
    print_info(f"Number of research results: {len(state.get('research_result', []))}")
    print_info(f"Number of queries run so far: {len(state.get('search_query', []))}")

    research_results = state.get("research_result", [])
    if research_results:
        total_length = sum(len(str(r)) for r in research_results)
        print_info(f"Total research result length: {total_length} chars")
        print_info(f"First result preview: {str(research_results[0])[:200]}...")

    retry = 0
    max_retries = 2
    result = None
    while retry < max_retries:
        try:
            print_info(f"Attempt {retry + 1}/{max_retries} to analyze research")
            api_key = get_next_api_key()
            print_info(f"Using API key index: {settings.api_key_index % len(api_keys)}")

            llm = ChatOpenAI(
                model=model_name,
                api_key=api_key,
                base_url=base_url,
                reasoning_effort=reasoning_effort,
            )
            current_date = get_current_date()
            formatted_prompt = reflection_instructions.format(
                current_date=current_date,
                research_topic=state["topic_title"],
                summaries="\n\n---\n\n".join(state["research_result"]),
            )
            print_input(f"Reflection prompt (length: {len(formatted_prompt)} chars)")
            print_input(f"Prompt preview: {formatted_prompt[:200]}...")

            result = llm.invoke(formatted_prompt)
            cleaned_content = (
                result.content.replace("```json", "")
                .replace("```", "")
                .replace("json", "")
            )
            print_output(
                f"LLM reflection response (length: {len(cleaned_content)} chars)"
            )
            print_output(f"Response preview: {cleaned_content[:200]}...")
            result = json.loads(cleaned_content)
            print_info("Successfully parsed reflection JSON")
            break
        except json.JSONDecodeError as e:
            print_error(f"JSON decode error on attempt {retry + 1}: {str(e)}")
            retry += 1
            if retry < max_retries:
                print_info("Retrying...")
                continue
            else:
                print_error("Max retries reached. Returning insufficient evidence.")
                return {
                    "is_sufficient": False,
                    "knowledge_gap": "Insufficient grounded evidence to answer.",
                    "follow_up_queries": [],
                    "research_loop_count": state["research_loop_count"],
                    "number_of_ran_queries": len(state["search_query"]),
                }
        except Exception as e:
            print_error(f"Unexpected error in reflection: {str(e)}")
            retry += 1

    if result:
        is_sufficient = result.get("is_sufficient", False)
        knowledge_gap = result.get("knowledge_gap", "")
        follow_up_queries = result.get("follow_up_queries", [])

        print_output(f"Reflection analysis complete:")
        print_output(f"  - Is sufficient: {is_sufficient}")
        print_output(
            f"  - Knowledge gap: {knowledge_gap[:100]}..."
            if len(knowledge_gap) > 100
            else f"  - Knowledge gap: {knowledge_gap}"
        )
        print_output(f"  - Follow-up queries: {len(follow_up_queries)}")

        if follow_up_queries:
            for idx, query in enumerate(follow_up_queries, 1):
                print_output(f"    {idx}. {query}")

        print_workflow("reflection completed successfully")
        return {
            "is_sufficient": is_sufficient,
            "knowledge_gap": knowledge_gap,
            "follow_up_queries": follow_up_queries,
            "research_loop_count": state["research_loop_count"],
            "number_of_ran_queries": len(state["search_query"]),
        }
    else:
        print_error("No result from LLM. Returning insufficient evidence.")
        return {
            "is_sufficient": False,
            "knowledge_gap": "Insufficient grounded evidence to answer.",
            "follow_up_queries": [],
            "research_loop_count": state["research_loop_count"],
            "number_of_ran_queries": len(state["search_query"]),
        }


def evaluate_research(
    state: ReflectionState,
    config: RunnableConfig,
) -> OverallState:
    """Routing function that determines the next step in the research flow.

    Controls the research loop by deciding whether to continue gathering information
    or to finalize the summary based on the configured maximum number of research loops.

    Args:
        state: Current graph state containing the research loop count
        config: Configuration for the runnable, including max_research_loops setting

    Returns:
        String literal indicating the next node to visit ("retrieval_agent" or "finalize_answer")
    """
    print_workflow("=" * 80)
    print_workflow("ROUTING: evaluate_research - Deciding next step")
    print_workflow("=" * 80)

    configurable = Configuration.from_runnable_config(config)
    max_research_loops = (
        state.get("max_research_loops")
        if state.get("max_research_loops") is not None
        else configurable.max_research_loops
    )

    is_sufficient = state.get("is_sufficient", False)
    loop_count = state.get("research_loop_count", 0)
    follow_up_queries = state.get("follow_up_queries", [])

    print_info(f"Research status:")
    print_info(f"  - Is sufficient: {is_sufficient}")
    print_info(f"  - Loop count: {loop_count}/{max_research_loops}")
    print_info(f"  - Follow-up queries available: {len(follow_up_queries)}")

    if is_sufficient or loop_count >= max_research_loops:
        reason = (
            "sufficient information found"
            if is_sufficient
            else f"max loops reached ({max_research_loops})"
        )
        print_workflow(f"Routing to finalize_answer: {reason}")
        return "finalize_answer"
    else:
        print_workflow(
            f"Routing to retrieval_agent: {len(follow_up_queries)} follow-up queries to process"
        )
        sends = [
            Send(
                "retrieval_agent",
                {
                    "search_query": follow_up_query,
                    "id": state["number_of_ran_queries"] + int(idx),
                },
            )
            for idx, follow_up_query in enumerate(follow_up_queries)
        ]
        for idx, send in enumerate(sends):
            query = follow_up_queries[idx]
            print_info(f"  Follow-up query {idx + 1}: {query[:100]}...")
        return sends


def finalize_answer(state: OverallState, config: RunnableConfig):
    """LangGraph node that finalizes the research summary.

    Prepares the final output by deduplicating and formatting sources, then
    combining them with the running summary to create a well-structured
    research report with proper citations.

    Args:
        state: Current graph state containing the running summary and sources gathered

    Returns:
        Dictionary with state update, including running_summary key containing the formatted final summary with sources
    """
    print_workflow("=" * 80)
    print_workflow("NODE: finalize_answer - Generating final answer")
    print_workflow("=" * 80)

    research_results = state.get("research_result", [])
    sources = state.get("sources_gathered", [])
    topic = state.get("topic_title", "N/A")

    print_info(f"Finalizing answer for topic: {topic}")
    print_info(f"Number of research results: {len(research_results)}")
    print_info(f"Number of sources: {len(sources)}")

    if research_results:
        total_length = sum(len(str(r)) for r in research_results)
        print_info(f"Total research content length: {total_length} chars")

    # Format the prompt
    try:
        retry = 0
        max_retries = 2
        result = None
        while retry < max_retries:
            try:
                print_info(
                    f"Attempt {retry + 1}/{max_retries} to generate final answer"
                )
                api_key = get_next_api_key()
                print_info(
                    f"Using API key index: {settings.api_key_index % len(api_keys)}"
                )

                llm = ChatOpenAI(
                    model=model_name,
                    api_key=api_key,
                    base_url=base_url,
                    reasoning_effort=reasoning_effort,
                )
                current_date = get_current_date()
                formatted_prompt = answer_instructions.format(
                    current_date=current_date,
                    research_topic=state["topic_title"],
                    summaries="\n---\n\n".join(
                        [
                            r
                            for r in state["research_result"]
                            if r != "Insufficient grounded evidence to answer."
                        ]
                    ),
                    grounding_details="\n---\n\n".join(state["sources_gathered"]),
                )
                print_input(
                    f"Final answer prompt (length: {len(formatted_prompt)} chars)"
                )
                print_input(f"Prompt preview: {formatted_prompt[:200]}...")

                result = llm.invoke(formatted_prompt)
                if not result.content:
                    raise Exception("No content in the result")

                print_output(
                    f"Final answer received (length: {len(result.content)} chars)"
                )
                print_output(f"Answer preview: {result.content[:300]}...")
                break
            except Exception as e:
                print_error(f"Error on attempt {retry + 1}: {str(e)}")
                retry += 1
                if retry < max_retries:
                    print_info("Retrying...")
                    continue
                else:
                    print_error("Max retries reached. Returning empty result.")
                    return {
                        "messages": [],
                        "sources_gathered": [],
                    }

        if result:
            answer_length = len(result.content)
            sources_count = len(sources)
            print_output(f"Final answer generated successfully:")
            print_output(f"  - Answer length: {answer_length} chars")
            print_output(f"  - Sources included: {sources_count}")
            print_workflow("finalize_answer completed successfully")
            return {
                "messages": [AIMessage(content=result.content)],
                "sources_gathered": sources,
            }
        else:
            print_error("No result from LLM. Returning empty result.")
            return {
                "messages": [],
                "sources_gathered": [],
            }
    except Exception as e:
        print_error(f"Error in finalize_answer: {str(e)}")
        print_error(f"Traceback: {traceback.format_exc()}")
        return {
            "messages": [],
            "sources_gathered": [],
        }


print_workflow("=" * 80)
print_workflow("INITIALIZING WORKFLOW GRAPH")
print_workflow("=" * 80)

builder = StateGraph(OverallState, config_schema=Configuration)
builder.add_node("generate_query", generate_query)
builder.add_node("retrieval_agent", retrieval_agent)
builder.add_node("reflection", reflection)
builder.add_node("finalize_answer", finalize_answer)

builder.add_edge(START, "generate_query")
builder.add_conditional_edges(
    "generate_query", continue_to_retrieval_agent, ["retrieval_agent"]
)
builder.add_edge("retrieval_agent", "reflection")
builder.add_conditional_edges(
    "reflection", evaluate_research, ["retrieval_agent", "finalize_answer"]
)
builder.add_edge("finalize_answer", END)
workflow = builder.compile(name="pro-search-agent")
