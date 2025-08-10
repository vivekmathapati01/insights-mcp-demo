import wikipedia
from mcp.server.fastmcp import FastMCP

# Configure Wikipedia API
wikipedia.set_lang("en")
wikipedia.set_rate_limiting(True)

def register_wikipedia_tools(mcp: FastMCP):
    """Register Wikipedia-related tools with the MCP server"""
    
    @mcp.tool()
    def fetch_wikipedia_info(query: str) -> dict:
        """
        Search Wikipedia for a topic and return title, summary, and URL of the best match.
        """
        try:
            # Validate query
            if not query or not query.strip():
                return {"error": "Query cannot be empty."}
            
            # Clean the query
            query = query.strip()
            
            search_results = wikipedia.search(query)
            if not search_results:
                return {"error": "No results found for your query."}

            best_match = search_results[0]
            page = wikipedia.page(best_match)

            return {
                "title": page.title,
                "summary": page.summary,
                "url": page.url
            }

        except wikipedia.DisambiguationError as e:
            return {
                "error": f"Ambiguous topic. Try one of these: {', '.join(e.options[:5])}"
            }

        except wikipedia.PageError:
            return {
                "error": "No Wikipedia page could be loaded for this query."
            }
        except Exception as e:
            return {
                "error": f"An error occurred while searching Wikipedia: {str(e)}"
            }

    @mcp.tool()
    def get_section_content(topic: str, section_title: str) -> dict:
        """
        Return the content of a specific section in a Wikipedia article.
        """
        try:
            # Validate inputs
            if not topic or not topic.strip():
                return {"error": "Topic cannot be empty."}
            if not section_title or not section_title.strip():
                return {"error": "Section title cannot be empty."}
            
            # Clean inputs
            topic = topic.strip()
            section_title = section_title.strip()
            
            page = wikipedia.page(topic)
            content = page.section(section_title)
            if content:
                return {"content": content}
            else:
                return {"error": f"Section '{section_title}' not found in article '{topic}'."}
        except wikipedia.PageError:
            return {"error": f"Wikipedia page '{topic}' not found."}
        except Exception as e:
            return {"error": f"An error occurred: {str(e)}"}
