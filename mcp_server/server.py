from mcp.server.fastmcp import FastMCP
from tools.wikipedia_tools import register_wikipedia_tools
from resources.customer_insights import register_customer_insights_resource
from resources.ads_insights import register_ads_insights_resource

# Initialize MCP server
mcp = FastMCP("WikipediaSearch")

# Register tools and resources
register_wikipedia_tools(mcp)
register_customer_insights_resource(mcp)
register_ads_insights_resource(mcp)

# Run the MCP server
if __name__ == "__main__":
    print("Starting MCP Wikipedia Server...")
    mcp.run(transport="stdio")