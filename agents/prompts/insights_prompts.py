from langchain_core.prompts import ChatPromptTemplate

def get_campaign_extraction_prompt() -> ChatPromptTemplate:
    """Get the prompt template for extracting campaign details from user input"""
    return ChatPromptTemplate.from_messages([
        ("system", """Extract campaign details from the user input. Identify:
1. Product/Service being advertised
2. Key features/benefits (like interest rates, card type, etc.)
3. Target audience/income bracket if mentioned
4. Campaign goal

Return as JSON with keys: product, features, target_audience, campaign_goal"""),
        ("user", "{customer_input}")
    ])

def get_insights_analysis_prompt() -> ChatPromptTemplate:
    """Get the prompt template for analyzing customer insights"""
    return ChatPromptTemplate.from_messages([
        ("system", """You are a customer insights analyst. Analyze the campaign details and available customer data to provide actionable insights for creating creative ad messages.

Available customer segments data:
{customer_data}

Campaign Details:
{campaign_details}

Customer Input: {customer_input}

Analyze the campaign details and match with the most relevant customer segment. Provide insights that will help create compelling ad messages.

You must return a JSON object with exactly these fields:
- "target_segment": string (the identified customer segment name)
- "key_insights": array of strings (key behavioral and demographic insights)
- "preferred_channels": array of strings (preferred communication channels)
- "pain_points": array of strings (customer pain points and challenges)
- "value_propositions": array of strings (potential value propositions)
- "creative_directions": array of strings (creative directions for ad messaging)

Example format:
{{
  "target_segment": "Young Professionals",
  "key_insights": ["High digital engagement", "Values convenience"],
  "preferred_channels": ["instagram", "email"],
  "pain_points": ["Complex financial planning", "Time constraints"],
  "value_propositions": ["Simplified banking", "24/7 access"],
  "creative_directions": ["Focus on digital convenience", "Emphasize time-saving"]
}}"""),
    ])

def get_creative_messaging_prompt() -> ChatPromptTemplate:
    """Get the prompt template for generating creative ad messages"""
    return ChatPromptTemplate.from_messages([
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
