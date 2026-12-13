"""MCP server over stdio. Run alone: python -m voiceagent.mcp_server"""
from mcp.server.fastmcp import FastMCP
from . import data

DESCRIPTIONS = {
    "find_campaigns": "Find campaigns by brand name. Call first to get a campaign_id. Empty search lists all.",
    "get_performance": "Spend, qualifying outcomes and cost per outcome. group_by: ad, platform, region or channel. Dates are YYYY-MM-DD.",
    "get_quality": "Secondary quality rates (returns, rejections and so on) per ad in a campaign.",
    "get_ad": "Copy, call to action and media path of one ad.",
    "get_brief": "The campaign brief: goals, audience and rules.",
}
server = FastMCP("ad-data", log_level="WARNING")
for fn in data.TOOLS:
    server.add_tool(fn, description=DESCRIPTIONS[fn.__name__])

if __name__ == "__main__":
    server.run()
