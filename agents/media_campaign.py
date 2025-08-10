import asyncio
import os

from dotenv import load_dotenv
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import AnyMessage, add_messages
from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import tools_condition, ToolNode
from typing import Annotated, List
from typing_extensions import TypedDict

from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.output_parsers import JsonOutputParser
from pydantic import BaseModel, Field

from langchain_mcp_adapters.tools import load_mcp_tools
from prompts.insights_prompts import get_campaign_extraction_prompt, get_insights_analysis_prompt, get_creative_messaging_prompt

load_dotenv('.env.local')
# MCP server launch config
server_path = os.getenv("MCP_SERVER_PATH")

if not server_path:
    # Option 2: Calculate relative to current file
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    server_path = os.path.join(project_root, "mcp_server", "server.py")

server_params = StdioServerParameters(
    command="python",
    args=[server_path]
)


# Define output schema for customer insights
class CustomerInsights(BaseModel):
    target_segment: str = Field(description="Identified customer segment")
    key_insights: List[str] = Field(description="Key insights about the customer")
    preferred_channels: List[str] = Field(description="Preferred communication channels")
    pain_points: List[str] = Field(description="Customer pain points or challenges")
    value_propositions: List[str] = Field(description="Potential value propositions")
    creative_directions: List[str] = Field(description="Creative directions for ad messages")


# LangGraph state definition
class State(TypedDict):
    messages: Annotated[List[AnyMessage], add_messages]
    customer_input: str
    insights: CustomerInsights
    campaign_details: dict
    user_feedback: str


async def create_graph(session):
    # Load tools from MCP server
    tools = await load_mcp_tools(session)

    # LLM configuration
    llm = ChatOpenAI(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        temperature=float(os.getenv("OPENAI_TEMPERATURE", "0")),
        openai_api_key=os.getenv("OPENAI_API_KEY")
    )
    llm_with_tools = llm.bind_tools(tools)

    # Insights node - analyzes customer input and provides insights
    async def insights_node(state: State) -> State:
        # Get customer insights data from MCP resource
        customer_data = await session.read_resource("insights://customer_insights")

        # Extract campaign details from user input
        campaign_prompt = get_campaign_extraction_prompt()
        campaign_chain = campaign_prompt | llm | JsonOutputParser()

        try:
            campaign_details = campaign_chain.invoke({"customer_input": state["customer_input"]})
            state["campaign_details"] = campaign_details
        except Exception as e:
            print(f"Error extracting campaign details: {e}")
            state["campaign_details"] = {
                "product": "Financial Product",
                "features": [],
                "target_audience": "General",
                "campaign_goal": "Drive awareness and conversions"
            }

        insights_prompt = get_insights_analysis_prompt()

        parser = JsonOutputParser(pydantic_object=CustomerInsights)
        insights_chain = insights_prompt | llm | parser

        try:
            insights_response = insights_chain.invoke({
                "customer_data": customer_data,
                "campaign_details": state["campaign_details"],
                "customer_input": state["customer_input"]
            })

            # Handle both dict and CustomerInsights object responses
            if isinstance(insights_response, dict):
                # Ensure all required fields are present
                required_fields = ["target_segment", "key_insights", "preferred_channels", "pain_points",
                                   "value_propositions", "creative_directions"]
                for field in required_fields:
                    if field not in insights_response:
                        if field in ["key_insights", "preferred_channels", "pain_points", "value_propositions",
                                     "creative_directions"]:
                            insights_response[field] = []
                        else:
                            insights_response[field] = "General"

                state["insights"] = CustomerInsights(**insights_response)
            else:
                state["insights"] = insights_response

        except Exception as e:
            print(f"Error in insights node: {e}")
            # Provide default insights if analysis fails
            state["insights"] = CustomerInsights(
                target_segment="General",
                key_insights=["Customer needs personalized financial solutions"],
                preferred_channels=["email", "social_media"],
                pain_points=["Financial planning complexity"],
                value_propositions=["Simplified banking experience"],
                creative_directions=["Focus on ease of use and personalization"]
            )

        return state

    # Creative node - generates ad messages based on insights
    async def creative_node(state: State) -> State:
        creative_prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a creative advertising copywriter. Create compelling ad messages based on the campaign details and customer insights.

Campaign Details:
{campaign_details}

Customer Insights:
{insights}

User Feedback (if any):
{user_feedback}

Create 3 different ad message variations that incorporate the specific product features and target audience:

1. **Direct Benefit Message**: Focus on the key benefits and features
2. **Emotional Appeal Message**: Create emotional connection with the target audience
3. **Problem-Solution Message**: Address pain points and present the product as a solution

Each message should:
- Include specific product details (interest rates, card types, etc.)
- Target the identified customer segment
- Use their preferred communication channels
- Be concise and impactful (max 2-3 sentences)

Format your response clearly with numbered messages."""),
        ])

        creative_chain = creative_prompt | llm

        try:
            # Convert insights to dict for the prompt if it's a Pydantic model
            insights_dict = state["insights"].model_dump() if hasattr(state["insights"], 'model_dump') else state[
                "insights"]

            creative_response = creative_chain.invoke({
                "campaign_details": state["campaign_details"],
                "insights": insights_dict,
                "user_feedback": state.get("user_feedback", "")
            })

            # Add creative messages to state
            state["messages"].append({
                "role": "assistant",
                "content": f"Based on the customer insights, here are creative ad message suggestions:\n\n{creative_response.content}"
            })
        except Exception as e:
            print(f"Error in creative node: {e}")
            state["messages"].append({
                "role": "assistant",
                "content": "I encountered an error generating creative messages. Please try again."
            })

        return state

    # Build LangGraph with insights and creative nodes
    graph = StateGraph(State)
    graph.add_node("insights_node", insights_node)
    graph.add_node("creative_node", creative_node)
    graph.add_node("tool_node", ToolNode(tools=tools))

    # Define the flow: START -> insights_node -> creative_node -> END
    graph.add_edge(START, "insights_node")
    graph.add_edge("insights_node", "creative_node")
    graph.add_edge("creative_node", END)

    return graph.compile(checkpointer=MemorySaver())


# Entry point
async def main():
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            agent = await create_graph(session)
            print("Customer Insights & Creative Ad Generator is ready.")

            while True:
                user_input = input(
                    "\nDescribe your campaign (e.g., 'Bank xyz credit card' or 'Home loan with 7% interest for 40L income bracket'): ").strip()
                if user_input.lower() in {"exit", "quit", "q"}:
                    break

                try:
                    response = await agent.ainvoke(
                        {
                            "messages": [],
                            "customer_input": user_input,
                            "user_feedback": ""
                        },
                        config={"configurable": {"thread_id": "insights-session"}}
                    )

                    # Display campaign details
                    if "campaign_details" in response:
                        campaign = response["campaign_details"]
                        print("\n" + "=" * 50)
                        print("CAMPAIGN DETAILS")
                        print("=" * 50)
                        print(f"Product: {campaign.get('product', 'N/A')}")
                        print(f"Features: {', '.join(campaign.get('features', []))}")
                        print(f"Target Audience: {campaign.get('target_audience', 'N/A')}")
                        print(f"Campaign Goal: {campaign.get('campaign_goal', 'N/A')}")
                        print("=" * 50)

                    # Display insights
                    if "insights" in response:
                        insights = response["insights"]
                        # Handle both dict and object responses
                        if isinstance(insights, dict):
                            print("\n" + "=" * 50)
                            print("CUSTOMER INSIGHTS ANALYSIS")
                            print("=" * 50)
                            print(f"Target Segment: {insights.get('target_segment', 'N/A')}")
                            print(f"Key Insights: {', '.join(insights.get('key_insights', []))}")
                            print(f"Preferred Channels: {', '.join(insights.get('preferred_channels', []))}")
                            print(f"Pain Points: {', '.join(insights.get('pain_points', []))}")
                            print(f"Value Propositions: {', '.join(insights.get('value_propositions', []))}")
                            print(f"Creative Directions: {', '.join(insights.get('creative_directions', []))}")
                            print("=" * 50)
                        else:
                            print("\n" + "=" * 50)
                            print("CUSTOMER INSIGHTS ANALYSIS")
                            print("=" * 50)
                            print(f"Target Segment: {insights.target_segment}")
                            print(f"Key Insights: {', '.join(insights.key_insights)}")
                            print(f"Preferred Channels: {', '.join(insights.preferred_channels)}")
                            print(f"Pain Points: {', '.join(insights.pain_points)}")
                            print(f"Value Propositions: {', '.join(insights.value_propositions)}")
                            print(f"Creative Directions: {', '.join(insights.creative_directions)}")
                            print("=" * 50)

                    # Display creative messages
                    if "messages" in response and response["messages"]:
                        print("\n" + "=" * 50)
                        print("CREATIVE AD MESSAGES")
                        print("=" * 50)
                        print(response["messages"][-1].content)
                        print("=" * 50)

                    # Ask for feedback
                    feedback = input("\nWould you like alternative messages? (y/n): ").strip().lower()
                    if feedback in {"y", "yes"}:
                        feedback_details = input(
                            "What would you like to change? (e.g., 'more emotional', 'focus on benefits', 'different tone'): ").strip()

                        # Generate alternative messages
                        alt_response = await agent.ainvoke(
                            {
                                "messages": [],
                                "customer_input": user_input,
                                "user_feedback": feedback_details
                            },
                            config={"configurable": {"thread_id": "insights-session"}}
                        )

                        if "messages" in alt_response and alt_response["messages"]:
                            print("\n" + "=" * 50)
                            print("ALTERNATIVE AD MESSAGES")
                            print("=" * 50)
                            print(alt_response["messages"][-1].content)
                            print("=" * 50)

                except Exception as e:
                    print("Error:", e)


if __name__ == "__main__":
    asyncio.run(main())