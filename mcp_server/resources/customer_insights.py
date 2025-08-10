import json
import os
from mcp.server.fastmcp import FastMCP

def register_customer_insights_resource(mcp: FastMCP):
    """Register customer insights resource with the MCP server"""
    
    @mcp.resource("insights://customer_insights")
    def get_customer_insights() -> str:
        """
        Fetch customer insights data from data/customer_insights.json.
        This resource provides customer behavior, preferences, and demographic data
        that can be used for ad campaign targeting and optimization.
        """
        try:
            # Get the directory where the script is located
            script_dir = os.path.dirname(os.path.abspath(__file__))
            # Navigate to the project root (two levels up from mcp_server/resources/)
            project_root = os.path.dirname(os.path.dirname(script_dir))
            file_path = os.path.join(project_root, "data", "customer_insights.json")

            if not os.path.exists(file_path):
                return json.dumps({
                    "error": f"File not found: {file_path}",
                    "message": "Please ensure customer_insights.json exists in the data/ directory"
                })

            with open(file_path, 'r', encoding='utf-8') as file:
                data = json.load(file)

            return json.dumps(data, indent=2)
        except Exception as e:
            return json.dumps({
                "error": f"Error reading customer insights: {str(e)}"
            })
