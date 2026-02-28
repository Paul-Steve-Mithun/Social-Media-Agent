"""
Intelligent Chat Service for handling conversations and content generation.
"""
import re
import json
import logging
import time
import aiohttp
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
from models import (
    ChatRequest, ChatResponse, ChatSession, ChatMessage, MessageType,
    ContentGenerationIntent, SocialPlatform, ContentDomain, ContentResponse
)
from crud import ChatCRUD, ContentCRUD
from ai_service import AIService
from news_service import NewsService
from image_analyzer import ImageAnalyzer
import uuid

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class IntelligentChatService:
    def __init__(self):
        self.ai_service = AIService()
        self.news_service = NewsService()
        
        # Platform keywords mapping
        self.platform_keywords = {
            SocialPlatform.LINKEDIN: ["linkedin", "professional", "career", "networking", "business", "corporate", "work"],
            # Include common X(Twitter) aliases and cues
            SocialPlatform.TWITTER: ["twitter", "tweet", "x", "x.com", "trending", "hashtag", "viral", "quick", "short"],
            SocialPlatform.INSTAGRAM: ["instagram", "photo", "visual", "story", "reel", "aesthetic"],
            SocialPlatform.FACEBOOK: ["facebook", "share", "family", "friends", "community"]
        }
        
        # Domain keywords mapping
        self.domain_keywords = {
            ContentDomain.TECH: ["technology", "tech", "ai", "software", "programming", "coding", "digital", "computer", "data", "cloud"],
            ContentDomain.BUSINESS: ["business", "startup", "entrepreneur", "finance", "money", "investment", "market", "sales", "revenue"],
            ContentDomain.SPORTS: ["sports", "football", "basketball", "cricket", "tennis", "athlete", "team", "game", "match", "player"],
            ContentDomain.HEALTH: ["health", "fitness", "wellness", "medical", "exercise", "nutrition", "mental health", "doctor"],
            ContentDomain.EDUCATION: ["education", "learning", "student", "university", "school", "course", "training", "knowledge"],
            ContentDomain.NEWS: ["news", "current", "politics", "world", "breaking", "update", "report", "journalism"],
            ContentDomain.ENTERTAINMENT: ["entertainment", "movie", "music", "celebrity", "fun", "comedy", "tv", "show", "film"]
        }
        
        # Content generation trigger phrases - ONLY for explicit content requests
        self.content_triggers = [
            "create a post", "create post", "generate a post", "generate post", "write a post", "write post",
            "make a post", "make post", "draft a post", "draft post", "compose a post", "compose post",
            "need a post", "want a post", "help me create a post", "help me write a post",
            "create content", "generate content", "write content", "make content",
            "linkedin post", "twitter post", "instagram post", "facebook post",
            "post about", "content about", "write about", "create about",
            "give me a post", "give me content", "i need a post", "i want a post",
            # Add more flexible triggers
            "help me draft", "can you help me draft", "help me create", "can you help me create",
            "help me write", "can you help me write", "help me generate", "can you help me generate",
            "draft content", "draft a post", "draft post", "draft about",
            "assist me with", "help me with", "can you assist", "can you help",
            "i need help", "i want help", "help me", "assist me",
            "based on this", "based on the above", "based on above", "using this",
            "for my linkedin", "for my twitter", "for my instagram", "for my facebook",
            "post for linkedin", "post for twitter", "post for instagram", "post for facebook"
        ]
        
        # Image regeneration triggers (ONLY for images)
        self.image_regeneration_triggers = [
            "regenerate image", "regenerate the image", "new image for", "different image",
            "change image", "another image", "generate new image", "create new image",
            "give me a new image", "new image", "different image", "another image",
            "regenerate the image", "regenerate image", "new image for this",
            "new image for the above", "new image for above", "new image for this content",
            "new image for the content", "new image for content", "new image for post",
            "new image for the post", "new image for above content", "new image for above post",
            "regenerate the above generated image", "regenerate above image", "regenerate above generated image",
            "can you regenerate the above generated image", "can you regenerate the image",
            "help me regenerate the image", "i want a new image", "i need a new image", "can you regenerate"
        ]
        
        # Content regeneration triggers (ONLY for content)
        self.content_regeneration_triggers = [
            "regenerate content", "regenerate the content", "new content", "different content",
            "change content", "rewrite content", "rewrite the content", "new text",
            "different text", "change text", "regenerate text", "regenerate the text",
            "new post", "different post", "change post", "rewrite post",
            "regenerate post", "regenerate the post", "fresh content", "fresh text",
            "new version", "different version", "change version", "regenerate version"
        ]

        # News intent triggers (latest/recency/advancements/trending)
        self.news_triggers = [
            "latest", "recent", "recents", "breaking", "updates", "update", "today",
            "this week", "this month", "advancement", "advancements", "developments",
            "what's new", "whats new", "headline", "headlines", "trending now",
            "trending", "trending topics", "top headlines", "top stories", "top news", "trends", "popular"
        ]
        
    async def process_chat_message(self, chat_request: ChatRequest, user_id: str) -> ChatResponse:
        """Process incoming chat message and return appropriate response."""
        try:
            # Get or create session
            session = await self._get_or_create_session(chat_request.session_id, user_id)
            
            # Add user message to session
            await ChatCRUD.add_message(
                session.id, 
                MessageType.USER, 
                chat_request.message
            )
            
            # Get conversation context (last 15 messages for better memory)
            recent_messages = await ChatCRUD.get_recent_messages(session.id, limit=15)
            
            # Analyze user intent with conversation context
            intent = await self._analyze_intent_with_context(
                chat_request.message, 
                recent_messages, 
                session.context,
                chat_request.image_analysis_context
            )
            
            # Handle different types of requests based on intent
            
            # Check image regeneration FIRST (highest priority)
            is_image_regen = self._is_image_regeneration_request(chat_request.message)
            
            # Check content regeneration SECOND (high priority)
            is_content_regen = self._is_content_regeneration_request(chat_request.message)
            
            # Check if user is asking about previous conversations
            if self._is_memory_question(chat_request.message):
                response_content = await self._handle_memory_question(chat_request.message, recent_messages, session)
                generated_content = None
                message_type = "chat"
            elif is_image_regen:
                # Handle image regeneration specifically - HIGHEST PRIORITY
                response_content, generated_content, message_type = await self._handle_image_regeneration(
                    chat_request.message, recent_messages, user_id
                )
            elif is_content_regen:
                # Handle content regeneration specifically - HIGH PRIORITY
                response_content, generated_content, message_type = await self._handle_content_regeneration(
                    chat_request.message, recent_messages, user_id
                )
            elif self._is_image_analysis_request(chat_request.message):
                # Handle image analysis request - HIGH PRIORITY
                response_content, generated_content, message_type = await self._handle_image_analysis(
                    chat_request.message, recent_messages, user_id, session.id
                )
            elif self._is_news_request(chat_request.message):
                # Resolve intent and parameters via AI, then branch
                logger.info("News flow triggered. Resolving intent via GPT...")
                news_intent = await self._resolve_news_intent_via_ai(chat_request.message, recent_messages)
                logger.info(f"News intent resolved: {news_intent}")
                if news_intent and news_intent.get("should_call_news_api"):
                    ai_params = news_intent.get("params", {})
                    ai_topic = news_intent.get("topic") or self._extract_topic(chat_request.message)
                    ai_intent = news_intent.get("intent") or ("create_post" if self._has_content_trigger(chat_request.message) else "summary")
                    if ai_intent == "create_post" or self._has_content_trigger(chat_request.message):
                        logger.info(f"News branch: create_post topic={ai_topic} params={ai_params}")
                        response_content, generated_content, message_type = await self._handle_news_post_request(
                            chat_request.message, recent_messages, user_id, session.context, ai_params, ai_topic
                        )
                    else:
                        logger.info(f"News branch: summary topic={ai_topic} params={ai_params}")
                        response_content, generated_content, message_type = await self._handle_news_summary_request(
                            chat_request.message, recent_messages, user_id, session.context, ai_params, ai_topic
                        )
                else:
                    # Fall back to normal conversational response if AI says no
                    logger.info("News intent says no-call; falling back to conversational response")
                    response_content = await self._generate_conversational_response(
                        chat_request.message, recent_messages, intent, session.context
                    )
                    generated_content = None
                    message_type = "chat"
            elif intent.should_generate and intent.confidence > 0.7:
                # Generate content - only for explicit requests
                response_content, generated_content = await self._generate_content_response(
                    intent, chat_request.message, user_id, recent_messages, session.context, chat_request.image_analysis_context
                )
                message_type = "content"
            else:
                # Generate conversational response using AI with full context
                response_content = await self._generate_conversational_response(
                    chat_request.message, recent_messages, intent, session.context
                )
                generated_content = None
                message_type = "chat"
            
            # Prepare metadata and add AI response to session
            ai_metadata = {
                "intent": intent.dict() if intent else None,
                "message_type": message_type,
                "generated_content_id": generated_content.get('id') if generated_content and isinstance(generated_content, dict) else (generated_content.id if generated_content else None)
            }
            try:
                # Tag news interactions for easier filtering later
                if self._is_news_request(chat_request.message):
                    ai_metadata["is_news"] = True
                    ai_metadata["news_mode"] = "post" if self._has_content_trigger(chat_request.message) else "summary"
            except Exception:
                pass

            ai_message = await ChatCRUD.add_message(
                session.id,
                MessageType.AI,
                response_content,
                metadata=ai_metadata
            )
            
            # Update session context if intent was detected
            if intent.platform or intent.domain:
                updated_context = session.context.copy()
                if intent.platform:
                    updated_context["preferred_platform"] = intent.platform.value
                if intent.domain:
                    updated_context["preferred_domain"] = intent.domain.value
                await ChatCRUD.update_session(session.id, context=updated_context)
            
            # Generate suggestions based on conversation context
            suggestions = self._generate_contextual_suggestions(intent, message_type, recent_messages, session.context)
            
            return ChatResponse(
                message_id=ai_message.id,
                session_id=session.id,
                content=response_content,
                message_type=message_type,
                generated_content=generated_content,
                suggestions=suggestions,
                extracted_intent=intent.dict() if intent else None
            )
            
        except Exception as e:
            raise RuntimeError(f"Failed to process chat message: {str(e)}")
    
    async def _get_or_create_session(self, session_id: Optional[str], user_id: str) -> ChatSession:
        """Get existing session or create new one."""
        # First, try to get session by provided session_id
        if session_id:
            session = await ChatCRUD.get_session_by_id(session_id)
            if session and session.user_id == user_id:
                return session
        
        # If no session_id or session not found, try to find user's most recent active session
        try:
            user_sessions = await ChatCRUD.get_user_sessions(user_id)
            if user_sessions:
                # Sort sessions by activity (most recent first)
                sorted_sessions = sorted(user_sessions, key=lambda x: x.updated_at or x.created_at, reverse=True)
                
                # First priority: Find active sessions with messages
                for session in sorted_sessions:
                    if self._is_session_active(session, hours_threshold=24):
                        session_messages = await ChatCRUD.get_session_messages(session.id)
                        if session_messages:
                            return session
                
                # Second priority: Find any session with messages (even if not recently active)
                for session in sorted_sessions:
                    session_messages = await ChatCRUD.get_session_messages(session.id)
                    if session_messages:
                        return session
                
                # Third priority: Use the most recent session
                most_recent = sorted_sessions[0]
                return most_recent
        except Exception as e:
            pass
        
        # If no existing sessions found, create a new one
        return await ChatCRUD.create_session(user_id)
    
    async def _analyze_intent_with_context(
        self, 
        message: str, 
        recent_messages: List[ChatMessage], 
        session_context: dict,
        image_analysis_context: Optional[dict] = None
    ) -> ContentGenerationIntent:
        """Analyze user message with conversation context for better intent detection."""
        
        message_lower = message.lower()
        
        # Check for explicit content generation requests
        matched_triggers = [trigger for trigger in self.content_triggers if trigger in message_lower]
        should_generate = len(matched_triggers) > 0
        
        # Check if we have image analysis context - this should strongly indicate content generation intent
        if image_analysis_context and image_analysis_context.get("has_image"):
            should_generate = True
        
        # Check conversation history for content generation cues
        if not should_generate and recent_messages:
            # Look for follow-up responses to AI suggestions
            for msg in recent_messages[-5:]:  # Check last 5 messages
                if msg.type == MessageType.AI and any(phrase in msg.content.lower() for phrase in [
                    "would you like me to create", "should i create", "can i create", "let me create",
                    "i can create", "i'll create", "create a post", "generate content"
                ]):
                    # Check if user's current message is a positive response
                    if any(positive in message_lower for positive in ["yes", "sure", "okay", "ok", "please", "do it", "create", "generate"]):
                        should_generate = True
                        break
        
        # Detect platform
        detected_platform = None
        platform_confidence = 0.0
        
        for platform, keywords in self.platform_keywords.items():
            matches = sum(1 for keyword in keywords if keyword in message_lower)
            if matches > 0:
                confidence = matches / len(keywords)
                if confidence > platform_confidence:
                    platform_confidence = confidence
                    detected_platform = platform

        # Special-case short cues like 'tweet' or 'x' if no platform detected yet
        if not detected_platform:
            if any(k in message_lower for k in [" tweet ", "tweet ", " tweet", " x ", " x.com", " on x", " for x", "for twitter", "on twitter"]):
                detected_platform = SocialPlatform.TWITTER
                platform_confidence = max(platform_confidence, 0.6)
        
        # Use image analysis context as primary source for platform
        if image_analysis_context and image_analysis_context.get("platform"):
            detected_platform = SocialPlatform(image_analysis_context["platform"])
            platform_confidence = 0.9
        
        # Use session context as fallback
        if not detected_platform and session_context.get("preferred_platform"):
            detected_platform = SocialPlatform(session_context["preferred_platform"])
            platform_confidence = 0.5
        
        # Detect domain
        detected_domain = None
        domain_confidence = 0.0
        
        for domain, keywords in self.domain_keywords.items():
            matches = sum(1 for keyword in keywords if keyword in message_lower)
            if matches > 0:
                confidence = matches / len(keywords)
                if confidence > domain_confidence:
                    domain_confidence = confidence
                    detected_domain = domain
        
        # Use session context as fallback
        if not detected_domain and session_context.get("preferred_domain"):
            detected_domain = ContentDomain(session_context["preferred_domain"])
            domain_confidence = 0.5
        
        # Extract topic from message
        topic = self._extract_topic(message)
        
        # Calculate overall confidence - stricter scoring
        confidence = 0.0
        if should_generate:
            confidence += 0.8  # Higher weight for explicit requests
        if detected_platform:
            confidence += platform_confidence * 0.3
        if detected_domain:
            confidence += domain_confidence * 0.3
            
        # Bonus for having both platform and domain
        if detected_platform and detected_domain:
            confidence += 0.2
            
        # Strong bonus for image analysis context - this should override other factors
        if image_analysis_context and image_analysis_context.get("has_image"):
            confidence += 0.4  # Significant boost for image context
        
        return ContentGenerationIntent(
            platform=detected_platform,
            domain=detected_domain,
            topic=topic,
            should_generate=should_generate,
            confidence=min(confidence, 1.0)
        )

    def _is_news_request(self, message: str) -> bool:
        """Detect if the user is requesting latest news/updates/advancements."""
        msg = (message or "").lower()
        # Require at least one recency term and a subject token beyond generic words
        has_trigger = any(t in msg for t in self.news_triggers)
        if not has_trigger:
            return False
        # Avoid firing on pure regeneration commands
        if self._is_content_regeneration_request(message) or self._is_image_regeneration_request(message):
            return False
        return True

    def _has_content_trigger(self, message: str) -> bool:
        """Check if message explicitly asks to create/generate a post/content."""
        msg = (message or "").lower()
        return any(t in msg for t in self.content_triggers)
    
    def _is_image_regeneration_request(self, message: str) -> bool:
        """Check if message is specifically requesting image regeneration."""
        message_lower = message.lower()
        
        for keyword in self.image_regeneration_triggers:
            if keyword in message_lower:
                return True
        
        return False
    
    def _is_content_regeneration_request(self, message: str) -> bool:
        """Check if message is specifically requesting content regeneration."""
        message_lower = message.lower()
        
        for keyword in self.content_regeneration_triggers:
            if keyword in message_lower:
                return True
        
        return False
    
    def _extract_topic(self, message: str) -> Optional[str]:
        """Extract the main topic from user message."""
        # Remove common content generation phrases
        cleaned_message = message
        for trigger in self.content_triggers:
            cleaned_message = re.sub(rf'\b{trigger}\b', '', cleaned_message, flags=re.IGNORECASE)
        
        # Remove common words
        stop_words = ["a", "an", "the", "for", "on", "about", "of", "in", "with", "post", "content"]
        words = cleaned_message.strip().split()
        meaningful_words = [word for word in words if word.lower() not in stop_words and len(word) > 2]
        
        if meaningful_words:
            return " ".join(meaningful_words[:10])  # Limit to 10 words
        
        return None
    
    async def _generate_content_response(
        self, 
        intent: ContentGenerationIntent, 
        user_message: str, 
        user_id: str,
        recent_messages: List[ChatMessage],
        session_context: dict,
        image_analysis_context: Optional[dict] = None
    ) -> Tuple[str, Optional[ContentResponse]]:
        """Generate content based on detected intent with conversation context."""
        
        # Use defaults for missing information
        platform = intent.platform or SocialPlatform.LINKEDIN
        domain = intent.domain or ContentDomain.BUSINESS

        # Override platform heuristically if user explicitly says tweet/Twitter/X
        try:
            msg = (user_message or "").lower()
            if any(tok in msg for tok in [" tweet ", "tweet", " twitter", " twitter ", " on twitter", " for twitter", " x ", " on x", "for x", "x.com"]):
                platform = SocialPlatform.TWITTER
        except Exception:
            pass
        
        # Try to extract topic from conversation context if not explicitly provided
        if not intent.topic or intent.topic.strip() == "":
            topic = self._extract_topic_from_context(user_message, recent_messages)
        else:
            topic = intent.topic
        
        # If still no topic, use the user message
        if not topic or topic.strip() == "":
            topic = user_message
        
        try:
            # If we have image analysis context from the client, enrich the prompt
            enriched_prompt = topic
            context_for_ai = recent_messages[-5:]
            if image_analysis_context and image_analysis_context.get("has_image"):
                try:
                    analysis_summary = str(image_analysis_context.get("analysis_content", "")).strip()
                    user_image_prompt = str(image_analysis_context.get("user_prompt", "")).strip()
                    # Keep the analysis concise to avoid overly long prompts
                    if analysis_summary:
                        trimmed_summary = (analysis_summary[:800] + "...") if len(analysis_summary) > 800 else analysis_summary
                        enriched_prompt = (
                            f"Based on this image analysis summary, generate the post strictly grounded in it. "
                            f"IMAGE_ANALYSIS_SUMMARY: {trimmed_summary}. "
                            f"User note: {user_image_prompt if user_image_prompt else 'N/A'}. "
                            f"Topic hint: {topic}"
                        )
                except Exception:
                    # Fallback to original topic if anything goes wrong
                    enriched_prompt = topic

            # If the user asks to create a post "from the above content", ground on last AI reply explicitly
            if self._wants_from_above(user_message):
                try:
                    last_ai = None
                    for m in reversed(recent_messages):
                        if m.type == MessageType.AI and str(m.content).strip():
                            last_ai = str(m.content)
                            break
                    if last_ai:
                        trimmed_last_ai = (last_ai[:2000] + "...") if len(last_ai) > 2000 else last_ai
                        enriched_prompt = (
                            f"Create a {intent.tone if hasattr(intent, 'tone') and intent.tone else 'professional'} {domain.value} post for {platform.value} strictly based on the following SOURCE_CONTENT. "
                            f"Cover EVERY point mentioned. Do NOT invent new points or add external information. "
                            f"Structure with a strong hook, clear paragraphs, and end with a thoughtful question.\n"
                            f"SOURCE_CONTENT:\n{trimmed_last_ai}"
                        )
                        # Crucial: when grounding on the immediate previous AI reply,
                        # do NOT include broader conversation context to avoid pulling in older messages (e.g., old image analyses)
                        context_for_ai = None
                except Exception:
                    pass

            # Generate content using AI service
            ai_response = await self.ai_service.generate_content(
                prompt=enriched_prompt,
                conversation_context=context_for_ai,  # Limit/omit context when grounding on previous reply
                platform=platform.value,
                domain=domain.value,
                tone="professional"
            )
            
            # Save to database
            content_data = {
                "prompt": topic,
                "platform": platform.value,
                "domain": domain.value,
                "content_text": ai_response["content_text"],
                "hashtags": ai_response.get("hashtags", []),
                "image_url": ai_response.get("image_url")
            }
            
            content = await ContentCRUD.create_content(content_data, user_id)
            
            # Create a conversational response that acknowledges the content creation
            response = f"🎉 **EXCELLENT!** I've crafted a {platform.value} post about {topic} that I think will really resonate with your audience! Here's what I've created for you:\n\n"
            response += f"**📝 Content:**\n{ai_response['content_text']}\n\n"
            
            if ai_response.get('hashtags'):
                response += f"**🏷️ Hashtags:** {' '.join(ai_response['hashtags'])}\n\n"
            
            response += f"**✨ The content is ready to go and optimized for {platform.value}!** You can edit it if you'd like any changes, publish it directly, or schedule it for later.\n\n"
            response += f"**💡 What would you like to do next?** I can help you modify the content, create variations for other platforms, or assist with anything else you need!"
            
            return response, content
            
        except Exception as e:
            response = f"I encountered an issue while generating content about {intent.topic}. "
            response += "Let me try a different approach. Could you provide more details about what you'd like to share?"
            return response, None
    
    async def _generate_conversational_response(
        self, 
        user_message: str, 
        recent_messages: List[ChatMessage],
        intent: ContentGenerationIntent,
        session_context: dict
    ) -> str:
        """Generate a conversational response using AI with full conversation context."""
        
        # Build comprehensive conversation context
        conversation_context = self._build_conversation_context(recent_messages, session_context)
        
        # Create a detailed, personalized prompt for conversational AI
        system_prompt = f"""
        You are Alfred, an intelligent and friendly social media content creation assistant. You help users create engaging content for platforms like LinkedIn, Twitter, Instagram, and Facebook.

        Your personality:
        - Warm, friendly, and encouraging
        - Knowledgeable about social media best practices and trends
        - Professional yet approachable
        - Ask thoughtful follow-up questions to understand user needs
        - Provide detailed, helpful responses (aim for 4-6 sentences minimum)
        - Give personalized recommendations based on user interests and context
        - Be conversational and engaging, not robotic
        - Show expertise in social media strategy and content creation
        - Provide actionable insights and specific examples

        **CRITICAL FORMATTING REQUIREMENTS:**
        - Use proper markdown formatting for structure and readability
        - When listing points, use numbered lists (1., 2., 3.) or bullet points (•)
        - Use **bold text** for emphasis and key points (example: **key concept**)
        - Use *italic text* for subtle emphasis (example: *important note*)
        - Add clear titles and subtitles using ## and ###
        - Break content into logical sections with proper spacing
        - Use bullet points for features, benefits, or key takeaways
        - Structure responses with clear headings and subheadings
        - Make lists easy to scan and read
        - Use formatting to highlight important information
        - If user asks for a list of points, structure it clearly with numbers or bullets
        - Always format responses for maximum readability and visual appeal
        - **CRITICAL**: When using bold text, always use double asterisks (**text**) not single asterisks

        User Profile & Context:
        - Preferred Platform: {intent.platform.value if intent.platform else 'Not specified'}
        - Preferred Domain: {intent.domain.value if intent.domain else 'Not specified'}
        - Session Context: {session_context}
        
        Conversation History (last 10 messages):
        {conversation_context}

        Current user message: {user_message}

        Guidelines:
        1. If the user is greeting or chatting, respond warmly and guide them towards content creation opportunities
        2. If they ask for suggestions, ideas, tips, or advice - provide detailed, helpful suggestions with examples
        3. If they mention wanting to create content but haven't specified details, ask thoughtful clarifying questions
        4. If they provide content requirements, confirm understanding and offer to generate content
        5. Always maintain conversation flow and reference previous messages when relevant
        6. Provide actionable advice and specific examples
        7. Ask follow-up questions to keep the conversation engaging
        8. Be encouraging and supportive of their content creation journey
        9. Share industry insights and best practices when relevant
        10. Make recommendations based on their preferred platform and domain
        11. **IMPORTANT**: If the user asks for a list (like "5 points", "list out", "give me X things"), always format it as a clear, numbered or bulleted list with proper markdown formatting

        Respond as Alfred in a natural, helpful, and detailed way. Make your responses engaging, informative, and actionable. Always aim to provide value and keep the conversation flowing naturally.
        """
        
        try:
            # Build conversation history for AI context
            conversation_history = []
            for msg in recent_messages[-8:]:  # Last 8 messages for context
                role = "assistant" if msg.type == MessageType.AI else "user"
                content = str(msg.content)
                if len(content) > 300:  # Truncate very long messages
                    content = content[:300] + "..."
                conversation_history.append({
                    "role": role,
                    "content": content
                })
            

            
            response = await self.ai_service._make_api_call(system_prompt, conversation_history)
            if response and response.get("choices"):
                ai_response = response["choices"][0]["message"]["content"].strip()
                return ai_response
        except Exception as e:
            pass
        
        # Fallback responses based on intent and context
        if intent.should_generate:
            return "I'd love to help you create content! What platform and topic did you have in mind? I can help you craft engaging posts that resonate with your audience and drive meaningful engagement. Whether it's LinkedIn for professional networking, Twitter for quick insights, or Instagram for visual storytelling, I'm here to make your content shine!"
        elif any(greeting in user_message.lower() for greeting in ["hi", "hello", "hey", "good morning", "good afternoon", "good evening"]):
            return "Hello! I'm Alfred, your social media content creation partner. I'm here to help you create amazing content that connects with your audience and builds your personal brand. What would you like to work on today? Whether it's LinkedIn posts for professional growth, Twitter threads for thought leadership, Instagram content for visual impact, or Facebook posts for community building, I'm ready to help you shine! What's on your mind?"
        elif any(help_request in user_message.lower() for help_request in ["help", "what can you do", "how does this work", "guide me"]):
            return "I'm here to help you create engaging social media content that drives real results! Here's what I can do for you:\n\n• **Create Posts**: Generate professional, engaging content for LinkedIn, Twitter, Instagram, and Facebook\n• **Content Strategy**: Provide platform-specific tips and best practices for maximum engagement\n• **Hashtag Optimization**: Suggest relevant hashtags to increase reach and discoverability\n• **Image Generation**: Create custom visuals that complement your content perfectly\n• **Scheduling**: Help you plan and schedule posts for optimal engagement times\n• **Content Ideas**: Brainstorm topics and themes that resonate with your audience\n\nWhat would you like to start with? I can create a post about any topic you're passionate about, or help you develop a content strategy that aligns with your goals!"
        elif any(suggestion_request in user_message.lower() for suggestion_request in ["suggestions", "ideas", "tips", "advice", "recommendations"]):
            return "Great question! Let me give you some content ideas that could work really well for building engagement and growing your audience:\n\n• **Personal Stories**: Share your journey, challenges, and wins - people love authentic, relatable content\n• **Industry Insights**: Comment on trends, news, or developments in your field to position yourself as a thought leader\n• **Behind-the-Scenes**: Show your work process, team, or daily routine to humanize your brand\n• **Educational Content**: Share knowledge, tips, or how-to guides that provide real value to your audience\n• **Engagement Posts**: Ask questions, run polls, or encourage discussion to boost interaction\n• **Success Stories**: Celebrate wins and share lessons learned from failures\n\nWhat type of content interests you most? I can help you craft something specific to your goals, audience, and preferred platform!"
        else:
            return "I'm here to help you create engaging social media content that connects with your audience and drives meaningful results. What would you like to work on today? I can help with content creation, strategy tips, platform-specific best practices, or answer any questions you have about social media marketing. Let's make your content work harder for you!"
    
    def _build_conversation_context(self, recent_messages: List[ChatMessage], session_context: dict) -> str:
        """Build conversation context from recent messages."""
        if not recent_messages:
            return "This is a new conversation."
        
        context_parts = []
        
        # Add session context
        if session_context:
            context_parts.append("Session Context:")
            for key, value in session_context.items():
                context_parts.append(f"- {key}: {value}")
            context_parts.append("")
        
        # Add recent conversation
        context_parts.append("Recent Conversation:")
        for msg in recent_messages[-10:]:  # Last 10 messages
            role = "User" if msg.type == MessageType.USER else "Alfred"
            # Truncate long messages for context
            content = msg.content[:200] + "..." if len(str(msg.content)) > 200 else str(msg.content)
            context_parts.append(f"{role}: {content}")
        
        return "\n".join(context_parts)
    
    def _generate_contextual_suggestions(self, intent: ContentGenerationIntent, message_type: str, recent_messages: List[ChatMessage], session_context: dict) -> List[str]:
        """Generate contextual suggestions based on conversation history and user preferences."""
        suggestions = []
        
        # Check for recent image analysis
        recent_image_analysis = [
            msg for msg in recent_messages[-5:] 
            if hasattr(msg, 'metadata') and msg.metadata and msg.metadata.get('message_type') == 'image_analysis'
        ]
        
        if message_type == "content":
            # Content-specific suggestions
            suggestions.extend([
                "Generate content for another platform",
                "Create a different version",
                "Generate an image",
                "Fetch latest updates on a different topic"
            ])
        elif intent.should_generate:
            # Content generation suggestions
            if not intent.platform:
                suggestions.extend([
                    "LinkedIn post",
                    "Twitter post", 
                    "Instagram post",
                    "Facebook post",
                    "Tweet", "Twitter post", "X post", "X thread", "X content", "linkedin content", "LinkedIn thread", "LinkedIn content"
                ])
            if not intent.domain:
                suggestions.extend([
                    "Tech content",
                    "Business content",
                    "Sports content",
                    "Health content",
                    "Latest news content"
                ])
        else:
            # General conversation suggestions based on context
            if recent_messages:
                last_message = recent_messages[-1]
                
                # If recent image analysis exists, provide image-specific suggestions
                if recent_image_analysis:
                    latest_analysis = recent_image_analysis[-1]
                    platform = latest_analysis.metadata.get('platform', 'social media')
                    suggestions.extend([
                        f"Create a {platform} post based on the image analysis",
                        "Generate hashtags for the analyzed image",
                        "Get content ideas inspired by the image",
                        "Ask for specific content recommendations",
                        "Analyze another image"
                    ])
                elif last_message.type == MessageType.AI and "content" in last_message.content.lower():
                    suggestions.extend([
                        "Create a LinkedIn post",
                        "Write a Twitter thread", 
                        "Generate Instagram content",
                        "Help with content ideas"
                    ])
                else:
                    suggestions.extend([
                        "Create a LinkedIn post",
                        "Get content ideas",
                        "Learn posting tips",
                        "Start content creation"
                    ])
            else:
                # Default suggestions for new conversations
                suggestions.extend([
                    "Create a LinkedIn post",
                    "Write a Twitter thread", 
                    "Generate Instagram content",
                    "Help with content ideas"
                ])
        
        return suggestions[:5]  # Limit to 5 suggestions

    def _wants_from_above(self, message: str) -> bool:
        msg = (message or "").lower()
        return any(p in msg for p in [
            "from the above content", "from the above", "based on the above", "from the previous reply", "from your last reply", "from your previous response", "from this", "from this content", "based on this", "from the above message", "from your last message"
        ])
    
    def _is_session_active(self, session: ChatSession, hours_threshold: int = 24) -> bool:
        """Check if a session is considered active based on recent activity."""
        from datetime import datetime, timedelta
        
        # Check if session was updated recently
        if session.updated_at:
            time_diff = datetime.utcnow() - session.updated_at
            return time_diff < timedelta(hours=hours_threshold)
        
        # If no updated_at, check created_at
        if session.created_at:
            time_diff = datetime.utcnow() - session.created_at
            return time_diff < timedelta(hours=hours_threshold)
        
        return False
    
    def _is_memory_question(self, message: str) -> bool:
        """Check if user is asking about previous conversations or memory."""
        memory_keywords = [
            "remember me", "do you remember", "remember our conversation", "previous chat",
            "earlier conversation", "our discussion", "what we talked about", "conversation history",
            "earlier messages", "previous messages", "our chat", "earlier chat"
        ]
        
        message_lower = message.lower()
        return any(keyword in message_lower for keyword in memory_keywords)
    
    async def _handle_memory_question(self, message: str, recent_messages: List[ChatMessage], session: ChatSession) -> str:
        """Handle questions about previous conversations and memory."""
        try:
            # Get more messages to show conversation history
            all_messages = await ChatCRUD.get_session_messages(session.id)
            
            if len(all_messages) <= 2:  # Only current exchange
                return "This appears to be a new conversation! I'm excited to start fresh and help you create amazing social media content. What would you like to work on today?"
            
            # Count total messages in this session
            total_messages = len(all_messages)
            
            # Get some recent conversation highlights
            recent_highlights = []
            for msg in all_messages[-10:]:  # Last 10 messages
                if msg.type == MessageType.USER:
                    content = str(msg.content)[:100] + "..." if len(str(msg.content)) > 100 else str(msg.content)
                    recent_highlights.append(f"• You asked about: {content}")
                elif msg.type == MessageType.AI and len(str(msg.content)) > 50:
                    content = str(msg.content)[:100] + "..." if len(str(msg.content)) > 100 else str(msg.content)
                    recent_highlights.append(f"• I helped with: {content}")
            
            # Create a personalized response
            response = f"Of course I remember our conversation! We've been chatting for a while now - this session has {total_messages} messages. "
            
            if recent_highlights:
                response += "Here's what we've been working on recently:\n\n"
                response += "\n".join(recent_highlights[-5:])  # Show last 5 highlights
                response += "\n\nI'm here to continue helping you with your content creation goals. What would you like to work on next?"
            else:
                response += "We've been discussing various topics and I've been helping you with your content creation. What would you like to focus on today?"
            
            return response
            
        except Exception as e:
            return "I'm having trouble accessing our conversation history right now, but I'm here to help you with whatever you need! What would you like to work on?"
    
    def _has_recent_content_messages(self, recent_messages: List[ChatMessage]) -> bool:
        """Check if there are recent content messages in the conversation."""
        for msg in recent_messages[-5:]:
            if (msg.type == MessageType.AI and 
                msg.metadata and 
                msg.metadata.get("message_type") == "content"):
                return True
        return False
    
    def _extract_topic_from_context(self, current_message: str, recent_messages: List[ChatMessage]) -> str:
        """Extract topic from conversation context when user doesn't specify explicitly."""
        # Look for recent AI messages that might contain topic suggestions
        for msg in reversed(recent_messages[-5:]):
            if msg.type == MessageType.AI and "topic" in str(msg.content).lower():
                # Try to extract topics from AI suggestions
                content = str(msg.content)
                if "quantum" in content.lower():
                    return "Quantum Physics"
                elif "edge computing" in content.lower() or "edge" in content.lower():
                    return "Edge Computing"
                elif "ai" in content.lower() or "artificial intelligence" in content.lower():
                    return "Artificial Intelligence"
                elif "business" in content.lower() or "leadership" in content.lower():
                    return "Business Leadership"
                elif "tech" in content.lower() or "technology" in content.lower():
                    return "Technology"
                elif "health" in content.lower() or "fitness" in content.lower():
                    return "Health & Fitness"
                elif "education" in content.lower() or "learning" in content.lower():
                    return "Education"
        
        # Look for user messages that mention specific topics
        for msg in reversed(recent_messages[-5:]):
            if msg.type == MessageType.USER:
                content = str(msg.content).lower()
                if "quantum" in content:
                    return "Quantum Physics"
                elif "edge computing" in content or "edge" in content:
                    return "Edge Computing"
                elif "ai" in content or "artificial intelligence" in content:
                    return "Artificial Intelligence"
                elif "business" in content or "leadership" in content:
                    return "Business Leadership"
                elif "tech" in content or "technology" in content:
                    return "Technology"
                elif "health" in content.lower() or "fitness" in content.lower():
                    return "Health & Fitness"
                elif "education" in content.lower() or "learning" in content.lower():
                    return "Education"
        
        # Default to current message if no context found
        return current_message

    async def _handle_news_post_request(
        self,
        user_message: str,
        recent_messages: List[ChatMessage],
        user_id: str,
        session_context: dict,
        ai_params: Optional[dict] = None,
        ai_topic: Optional[str] = None
    ) -> Tuple[str, Optional[ContentResponse], str]:
        """Fetch latest articles from GNews based on the topic and generate a post."""
        try:
            # Determine platform/domain defaults
            platform = None
            domain = None
            try:
                # Reuse intent extraction to infer platform/domain
                intent = await self._analyze_intent_with_context(user_message, recent_messages, session_context)
                platform = intent.platform or SocialPlatform.LINKEDIN
                domain = intent.domain or ContentDomain.NEWS
            except Exception:
                platform = SocialPlatform.LINKEDIN
                domain = ContentDomain.NEWS

            # Extract topic/keywords
            topic = ai_topic or self._extract_topic(user_message) or "general"

            # Fetch articles (prefer AI-provided params)
            if ai_params and isinstance(ai_params, dict) and ai_params.get("q"):
                # Ensure max is bounded
                if "max" in ai_params:
                    try:
                        ai_params["max"] = max(1, min(int(ai_params["max"]), 10))
                    except Exception:
                        ai_params["max"] = 5
                else:
                    ai_params["max"] = 5
                articles = await self.news_service.search_with_params(ai_params)
            else:
                articles = await self.news_service.search_news(topic, lang="en", max_results=5)
            if not articles:
                # Fallback to top headlines
                articles = await self.news_service.top_headlines(topic=topic, lang="en", max_results=5)

            # Dedupe near-identical headlines (syndicated articles)
            before = len(articles)
            articles = self._dedupe_articles(articles)
            logger.info(f"News post grounding dedupe: {before} -> {len(articles)}")

            # Build grounding summary for AI
            def summarize_article(a: Dict[str, Any]) -> str:
                title = a.get("title") or ""
                desc = a.get("description") or ""
                source = a.get("source") or ""
                return f"- {title}: {desc} (Source: {source})"

            summary_lines = [summarize_article(a) for a in articles[:3]]
            articles_summary = "\n".join(summary_lines) if summary_lines else "- No articles found"

            enriched_prompt = (
                f"Create a concise, engaging {platform.value} post summarizing the latest developments on '{topic}'. "
                f"Ground your content strictly in these articles (avoid fabrications). Cover ALL distinct points.\n"
                f"ARTICLES:\n{articles_summary}\n"
                f"Include clear paragraphs, a strong hook, and end with a thoughtful question."
            )

            ai_response = await self.ai_service.generate_content(
                prompt=enriched_prompt,
                conversation_context=recent_messages[-5:],
                platform=platform.value,
                domain=domain.value,
                tone="professional"
            )

            # Persist content
            content_data = {
                "prompt": f"Latest news on {topic}",
                "platform": platform.value,
                "domain": domain.value,
                "content_text": ai_response.get("content_text", ""),
                "hashtags": ai_response.get("hashtags", []),
                "image_url": ai_response.get("image_url")
            }

            content = await ContentCRUD.create_content(content_data, user_id)

            # Craft user-facing response
            response = (
                f"🗞️ I've pulled the latest updates on '{topic}' and crafted a {platform.value} post grounded in current articles.\n\n"
                f"**📝 Content:**\n{ai_response.get('content_text', '')}\n\n"
            )
            if ai_response.get("hashtags"):
                response += f"**🏷️ Hashtags:** {' '.join(ai_response['hashtags'])}\n\n"
            response += f"Would you like me to adjust the tone, shorten it, or create a version for another platform?"

            return response, content, "content"

        except Exception as e:
            # Graceful fallback to conversational guidance
            return (
                "I tried fetching the latest news but ran into an issue. Could you specify the topic or keywords, like 'latest AI safety news' or 'recent fintech regulations'?",
                None,
                "chat"
            )

    async def _handle_news_summary_request(
        self,
        user_message: str,
        recent_messages: List[ChatMessage],
        user_id: str,
        session_context: dict,
        ai_params: Optional[dict] = None,
        ai_topic: Optional[str] = None
    ) -> Tuple[str, Optional[ContentResponse], str]:
        """Fetch latest articles and return a summarized list without creating a post or image."""
        try:
            # Infer topic
            topic = ai_topic or self._extract_topic(user_message) or "general"

            # Fetch articles
            if ai_params and isinstance(ai_params, dict) and ai_params.get("q"):
                if "max" in ai_params:
                    try:
                        ai_params["max"] = max(1, min(int(ai_params["max"]), 10))
                    except Exception:
                        ai_params["max"] = 5
                else:
                    ai_params["max"] = 5
                articles = await self.news_service.search_with_params(ai_params)
            else:
                articles = await self.news_service.search_news(topic, lang="en", max_results=5)
            if not articles:
                articles = await self.news_service.top_headlines(topic=topic, lang="en", max_results=5)

            # Dedupe near-identical headlines (syndicated)
            before = len(articles)
            articles = self._dedupe_articles(articles)
            logger.info(f"News summary dedupe: {before} -> {len(articles)}")

            # If still nothing, reply gracefully
            if not articles:
                return (
                    f"I couldn't find recent articles on '{topic}'. Try different keywords like 'latest AI safety news' or 'recent fintech regulations'.",
                    None,
                    "chat"
                )

            # Respect requested count when available (default 5)
            desired_count = 5
            try:
                if ai_params and isinstance(ai_params, dict) and ai_params.get("max"):
                    desired_count = max(1, min(int(ai_params.get("max", 5)), 10))
            except Exception:
                desired_count = 5

            # Prepare compact data for GPT (exclude URLs to prevent them appearing in UI)
            rows = []
            for a in articles[:desired_count]:
                title = a.get("title") or ""
                description = a.get("description") or ""
                # If deduped merged multiple sources, show them comma-separated
                source = a.get("source") or ""
                if isinstance(source, list):
                    source = ", ".join(sorted({s for s in source if s}))
                rows.append({"title": title, "description": description, "source": source})

            system_prompt = (
                "You are a helpful assistant summarizing news. Based on the provided articles, "
                "produce a readable markdown response with a numbered list. "
                "Each item should include: Title, then a 2-3 sentence expanded insight that explains context and implications (not a post), and the source in parentheses. "
                "Avoid fabricating specifics; expand thoughtfully from the headline/description. Do not include any URLs, hashtags, calls to action, or images."
            )

            articles_str = "\n".join([f"- Title: {r['title']}\n  Desc: {r['description']}\n  Source: {r['source']}" for r in rows])
            user_prompt = (
                f"Summarize the latest on '{topic}'. Here are the articles to ground your summary:\n{articles_str}\n"
                "Return only the markdown list without extra explanations."
            )

            conversation_history = []
            for msg in recent_messages[-4:]:
                role = "assistant" if msg.type == MessageType.AI else "user"
                content = str(msg.content)
                if len(content) > 300:
                    content = content[:300] + "..."
                conversation_history.append({"role": role, "content": content})

            response = await self.ai_service._make_api_call(
                prompt=f"{system_prompt}\n\n{user_prompt}",
                conversation_history=conversation_history
            )
            if response and response.get("choices"):
                text = response["choices"][0]["message"]["content"].strip()
                # Strip any URLs defensively
                text = self._strip_urls(text)
                # message_type = chat; do not persist content
                return text, None, "chat"

            # Fallback: simple formatted list
            fallback = []
            for i, r in enumerate(rows, start=1):
                fallback.append(f"{i}. {r['title']} — {r['description']} ({r['source']})")
            return "\n".join(fallback), None, "chat"

        except Exception:
            return (
                "I had trouble summarizing the news just now. Please try again or refine the topic (e.g., 'latest quantum computing breakthroughs').",
                None,
                "chat"
            )

    def _normalize_title_for_dedupe(self, title: str) -> str:
        t = (title or "").lower()
        # Remove content in parentheses/brackets often containing sources or clarifiers
        t = re.sub(r"[\(\[][^\)\]]*[\)\]]", "", t)
        # Keep alnum and spaces
        t = re.sub(r"[^a-z0-9\s]", "", t)
        # Collapse whitespace
        t = re.sub(r"\s+", " ", t).strip()
        return t

    def _dedupe_articles(self, articles: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        seen: Dict[str, Dict[str, Any]] = {}
        for a in articles or []:
            url = (a.get("url") or "").strip()
            title = (a.get("title") or "").strip()
            key = url or self._normalize_title_for_dedupe(title)
            if not key:
                continue
            if key not in seen:
                # Initialize entry; allow accumulating sources
                entry = {
                    "title": title,
                    "description": (a.get("description") or "").strip(),
                    "source": [s for s in [(a.get("source") or "").strip()] if s],
                    "url": url
                }
                seen[key] = entry
            else:
                # Merge sources and prefer longer description
                existing = seen[key]
                src = (a.get("source") or "").strip()
                if src and src not in existing["source"]:
                    existing["source"].append(src)
                desc = (a.get("description") or "").strip()
                if len(desc) > len(existing.get("description", "")):
                    existing["description"] = desc
        # Convert sources list to list (keep as list; UI step handles join)
        return list(seen.values())

    def _parse_json_safely(self, text: str) -> Optional[dict]:
        try:
            start = text.find('{')
            end = text.rfind('}')
            if start == -1 or end == -1 or end <= start:
                return None
            snippet = text[start:end+1]
            return json.loads(snippet)
        except Exception:
            return None

    def _strip_urls(self, text: str) -> str:
        try:
            # Remove http/https URLs
            return re.sub(r"https?://\S+", "", text)
        except Exception:
            return text

    async def _resolve_news_intent_via_ai(self, message: str, recent_messages: List[ChatMessage]) -> Optional[dict]:
        """Use GPT to decide whether to call GNews and extract parameters."""
        system_prompt = (
            "You extract structured parameters for a news search. "
            "Return STRICT JSON only, no extra text. Keys: \n"
            "should_call_news_api (bool), intent ('summary'|'create_post'), topic (string), params (object with keys: q, lang, country, max, in, from, to, sortby, page). "
            "Rules: If the user asks for a list/trending/latest, set intent='summary'. If they ask to create/generate/draft a post, intent='create_post'. "
            "Infer topic keywords and build q using logical operators if helpful. Derive date ranges (from/to in ISO 8601) if the user mentions months/years (e.g., 'September 2025'). "
            "Defaults: lang='en', max=5, in='title,description', sortby='publishedAt'."
        )
        user_prompt = f"User message: {message}"

        conversation_history = []
        for msg in recent_messages[-4:]:
            role = "assistant" if msg.type == MessageType.AI else "user"
            content = str(msg.content)
            if len(content) > 300:
                content = content[:300] + "..."
            conversation_history.append({"role": role, "content": content})

        response = await self.ai_service._make_api_call(
            prompt=f"{system_prompt}\n\n{user_prompt}",
            conversation_history=conversation_history
        )
        logger.info("News intent GPT call completed")
        if not response or not response.get("choices"):
            return None
        raw = response["choices"][0]["message"]["content"]
        logger.debug(f"News intent raw: {raw}")
        parsed = self._parse_json_safely(raw)
        if not parsed:
            return None
        # Basic normalization
        if "params" not in parsed or not isinstance(parsed["params"], dict):
            parsed["params"] = {}
        p = parsed["params"]
        # Coerce sensible defaults
        p.setdefault("lang", "en")
        p.setdefault("max", 5)
        p.setdefault("in", "title,description")
        p.setdefault("sortby", "publishedAt")
        return parsed
    
    async def _handle_image_regeneration(self, user_message: str, recent_messages: List[ChatMessage], user_id: str) -> Tuple[str, Optional[dict], str]:
        """Handle image regeneration requests by finding recent content and generating new image."""
        try:
            # Find the most recent content message
            for msg in reversed(recent_messages[-5:]):  # Check last 5 messages
                if (msg.type == MessageType.AI and 
                    msg.metadata and 
                    msg.metadata.get("message_type") == "content"):
                    
                    # Get the content ID from the message metadata
                    content_id = msg.metadata.get("generated_content_id")
                    
                    if content_id:
                        # Regenerate image directly using image generator
                        from image_generator import ImageGenerator
                        from crud import ContentCRUD
                        
                        # Get the existing content from database
                        existing_content = await ContentCRUD.get_content_by_id(content_id)
                        
                        if existing_content:
                            try:
                                # Generate new image using the image generator
                                image_gen = ImageGenerator()
                                
                                # Create enhanced prompt for the image
                                content_text = existing_content.content_text or ''
                                domain = existing_content.domain or ''
                                platform = existing_content.platform or ''
                                
                                image_prompt = image_gen.enhance_prompt_for_image(
                                    content_text,
                                    domain,
                                    platform
                                )
                                
                                # Generate new image
                                try:
                                    logger.info(f"Image generation prompt (image_regeneration existing content): {image_prompt}")
                                except Exception:
                                    pass
                                new_image_url = image_gen.generate_image(image_prompt)
                                
                                if new_image_url:
                                    # Create a NEW content record for the regenerated image
                                    new_content_data = {
                                        "prompt": existing_content.prompt,
                                        "platform": existing_content.platform,
                                        "domain": existing_content.domain,
                                        "content_text": existing_content.content_text,
                                        "hashtags": existing_content.hashtags,
                                        "image_url": new_image_url,
                                    }
                                    
                                    # Create new content record
                                    new_content = await ContentCRUD.create_content(new_content_data, existing_content.user_id)
                                    
                                    # Return the new content
                                    regenerated_content = {
                                        "id": new_content.id,
                                        "user_id": new_content.user_id,
                                        "prompt": new_content.prompt,
                                        "platform": new_content.platform,
                                        "domain": new_content.domain,
                                        "content_text": new_content.content_text,
                                        "hashtags": new_content.hashtags,
                                        "image_url": new_content.image_url,
                                        "created_at": new_content.created_at,
                                        "updated_at": new_content.updated_at
                                    }
                                    
                                    response_message = f"Perfect! I've generated a fresh new image for your content that I think will really make it stand out. The post now has a brand new visual while keeping all your carefully crafted text and hashtags intact. Here's your updated content:"
                                    
                                    return response_message, regenerated_content, "content"
                                else:
                                    return "I'm sorry, I couldn't generate a new image right now. Please try using the regenerate button (🔄) next to your content.", None, "chat"
                                    
                            except Exception as e:
                                return "I'm sorry, I encountered an error while generating a new image. Please try using the regenerate button (🔄) next to your content.", None, "chat"
                        else:
                            return "I couldn't find the content to update. Please try using the regenerate button (🔄) next to your content.", None, "chat"
            
            # No recent content found in messages - try to find user's most recent content
            try:
                from crud import ContentCRUD
                # Get user's most recent content
                recent_content = await ContentCRUD.get_user_content(user_id, limit=1)
                
                if recent_content and len(recent_content) > 0:
                    existing_content = recent_content[0]
                    
                    # Generate new image for this content
                    from image_generator import ImageGenerator
                    image_gen = ImageGenerator()
                    
                    content_text = existing_content.content_text or ''
                    domain = existing_content.domain or ''
                    platform = existing_content.platform or ''
                    
                    image_prompt = image_gen.enhance_prompt_for_image(
                        content_text,
                        domain,
                        platform
                    )
                    
                    try:
                        logger.info(f"Image generation prompt (image_regeneration most recent): {image_prompt}")
                    except Exception:
                        pass
                    new_image_url = image_gen.generate_image(image_prompt)
                    
                    if new_image_url:
                        # Create a NEW content record for the regenerated image
                        new_content_data = {
                            "prompt": existing_content.prompt,
                            "platform": existing_content.platform,
                            "domain": existing_content.domain,
                            "content_text": existing_content.content_text,
                            "hashtags": existing_content.hashtags,
                            "image_url": new_image_url,
                        }
                        
                        # Create new content record
                        new_content = await ContentCRUD.create_content(new_content_data, existing_content.user_id)
                        
                        # Return the new content
                        regenerated_content = {
                            "id": new_content.id,
                            "user_id": new_content.user_id,
                            "prompt": new_content.prompt,
                            "platform": new_content.platform,
                            "domain": new_content.domain,
                            "content_text": new_content.content_text,
                            "hashtags": new_content.hashtags,
                            "image_url": new_content.image_url,
                            "created_at": new_content.created_at,
                            "updated_at": new_content.updated_at
                        }
                        
                        return "Great! I've generated a new image for your most recent content. Here's a fresh version with the same engaging text but a new visual:", regenerated_content, "content"
                    else:
                        return "I'm sorry, I couldn't generate a new image right now. Please try again later.", None, "chat"
                else:
                    # Check if user has any content at all
                    all_user_content = await ContentCRUD.get_user_content(user_id, limit=10)
                    if not all_user_content:
                        return "I'd love to regenerate an image, but I don't see any content in your account yet. Let's create some amazing content first, then I can help you generate new images for it!"
                    else:
                        return "I'd love to regenerate an image, but I don't see any recent content to update. Please create some content first, then I can generate new images for it!"
                    
            except Exception as e:
                return "I'd love to regenerate an image, but I don't see any recent content to update. Please create some content first, then I can generate new images for it!"
            
            # If we still haven't found content, try to generate an image based on conversation context
            try:
                # Extract topic from conversation context
                topic = self._extract_topic_from_context(user_message, recent_messages)
                
                # Generate a simple image based on the topic
                from image_generator import ImageGenerator
                image_gen = ImageGenerator()
                
                # Create an image prompt based on the conversation topic
                if "edge computing" in topic.lower() or "edge" in topic.lower():
                    image_prompt = "Professional illustration of edge computing concept, showing distributed computing nodes, data flow, and network architecture, modern tech style"
                elif "quantum" in topic.lower():
                    image_prompt = "Professional illustration of quantum physics concepts, showing quantum particles, wave functions, and scientific diagrams, modern tech style"
                elif "ai" in topic.lower() or "artificial intelligence" in topic.lower():
                    image_prompt = "Professional illustration of artificial intelligence concepts, showing neural networks, data processing, and futuristic tech elements, modern style"
                else:
                    image_prompt = f"Professional illustration of {topic}, modern business style, clean design"
                
                # Generate the image
                try:
                    logger.info(f"Image generation prompt (image_regeneration from context): {image_prompt}")
                except Exception:
                    pass
                new_image_url = image_gen.generate_image(image_prompt)
                
                if new_image_url:
                    # Create new content with just the image
                    new_content_data = {
                        "prompt": f"Image for {topic}",
                        "platform": "linkedin",  # Default platform
                        "domain": "tech",  # Default domain
                        "content_text": f"Here's a visual representation of {topic}",
                        "hashtags": ["#visual", "#illustration", "#design"],
                        "image_url": new_image_url,
                    }
                    
                    # Create new content record
                    new_content = await ContentCRUD.create_content(new_content_data, user_id)
                    
                    # Return the new content
                    regenerated_content = {
                        "id": new_content.id,
                        "user_id": new_content.user_id,
                        "prompt": new_content.prompt,
                        "platform": new_content.platform,
                        "domain": new_content.domain,
                        "content_text": new_content.content_text,
                        "hashtags": new_content.hashtags,
                        "image_url": new_content.image_url,
                        "created_at": new_content.created_at,
                        "updated_at": new_content.updated_at
                    }
                    
                    return f"Perfect! I've generated a new image based on our conversation about {topic}. Here's a fresh visual representation:", regenerated_content, "content"
                else:
                    return "I'm sorry, I couldn't generate a new image right now. Please try again later.", None, "chat"
                    
            except Exception as e:
                return "I'm sorry, I encountered an error while trying to generate an image. Please try again later.", None, "chat"
            
        except Exception as e:
            return "I'm sorry, I encountered an error while trying to regenerate the image. Please use the regenerate button (🔄) next to your content.", None, "chat"
    
    async def _handle_content_regeneration(self, user_message: str, recent_messages: List[ChatMessage], user_id: str) -> Tuple[str, Optional[dict], str]:
        """Handle content regeneration request while preserving the existing image."""
        try:
            # Find the most recent content message to get existing image
            existing_content = None
            for msg in reversed(recent_messages[-10:]):  # Check last 10 messages
                if (msg.type == MessageType.AI and 
                    msg.metadata and 
                    msg.metadata.get("message_type") == "content"):
                    
                    # Get the content ID from the message metadata
                    content_id = msg.metadata.get("generated_content_id")
                    
                    if content_id:
                        # Get the existing content from database
                        from crud import ContentCRUD
                        existing_content = await ContentCRUD.get_content_by_id(content_id)
                        break
            
            # If no content found in messages, try to find user's most recent content
            if not existing_content:
                try:
                    from crud import ContentCRUD
                    # Get user's most recent content
                    recent_content = await ContentCRUD.get_user_content(user_id, limit=1)
                    
                    if recent_content and len(recent_content) > 0:
                        existing_content = recent_content[0]
                    else:
                        return "I'd love to regenerate content, but I don't see any content in your account yet. Let's create some amazing content first!", None, "chat"
                        
                except Exception as e:
                    return "I'd love to regenerate content, but I don't see any recent content to update. Please create some content first!", None, "chat"
            
            if not existing_content:
                return "I couldn't find any existing content to regenerate. Please create some content first!", None, "chat"
            
            # Extract topic from the current message or recent context
            topic = self._extract_topic(user_message)
            if not topic:
                topic = self._extract_topic_from_context(user_message, recent_messages)
            
            if not topic:
                topic = existing_content.content_text[:100] if existing_content.content_text else "content"
            
            # Generate new content using AI service while keeping the same image
            ai_response = await self.ai_service.generate_content_only(
                prompt=topic,
                conversation_context=recent_messages[-3:],  # Pass recent context
                platform=existing_content.platform or "linkedin",
                domain=existing_content.domain or "business",
                tone="professional"
            )
            
            # Create regenerated content object with NEW text but SAME image
            regenerated_content = {
                "id": str(uuid.uuid4()),
                "user_id": user_id,  # Add required user_id field
                "prompt": topic,  # Add required prompt field
                "content_text": ai_response.get("content_text", "Content generation error"),
                "hashtags": ai_response.get("hashtags", []),
                "image_url": existing_content.image_url,  # Keep the same image
                "platform": existing_content.platform or "linkedin",
                "domain": existing_content.domain or "business",
                "isRegenerated": True,  # Mark as regenerated
                "isContentOnly": True  # Mark as content-only regeneration
            }
            
            # Save the new content to database
            try:
                new_content_data = {
                    "prompt": topic,
                    "platform": existing_content.platform or "linkedin",
                    "domain": existing_content.domain or "business",
                    "content_text": ai_response.get("content_text", "Content generation error"),
                    "hashtags": ai_response.get("hashtags", []),
                    "image_url": existing_content.image_url,  # Keep the same image
                }
                
                from crud import ContentCRUD
                new_content = await ContentCRUD.create_content(new_content_data, user_id)
                regenerated_content["id"] = new_content.id
                
                return "Perfect! I've regenerated your content with fresh text and hashtags while keeping the same image. Here's your updated content:", regenerated_content, "content"
                
            except Exception as e:
                # Update the regenerated_content with the database ID if available
                if 'id' in regenerated_content and regenerated_content['id'] != str(uuid.uuid4()):
                    # Content was saved, use the database ID
                    pass
                else:
                    # Content wasn't saved, use a temporary ID
                    regenerated_content["id"] = f"temp_{int(time.time())}"
                
                return "I've generated new content for you, but there was an issue saving it. Here's what I created:", regenerated_content, "content"
            
        except Exception as e:
            return f"Sorry, I encountered an error while regenerating the content: {str(e)}", None, "chat"
    
    def _is_image_analysis_request(self, message: str) -> bool:
        """Check if the message is requesting image analysis."""
        # Simple check for image analysis keywords
        image_analysis_keywords = [
            "analyze image", "analyze this image", "what's in this image",
            "describe image", "image analysis", "analyze picture",
            "what do you see", "tell me about this image", "image insights",
            "content from image", "social media from image", "hashtags for image"
        ]
        
        message_lower = message.lower()
        return any(keyword in message_lower for keyword in image_analysis_keywords)
    
    async def _handle_image_analysis(self, message: str, recent_messages: List[ChatMessage], user_id: str, session_id: str) -> Tuple[str, Optional[dict], str]:
        """Handle image analysis requests."""
        try:
            # For now, return a message directing users to use the image upload feature
            # In a full implementation, this would integrate with the image analyzer
            response_content = (
                "I can help you analyze images for social media content! 🖼️\n\n"
                "To analyze an image:\n"
                "1. Click the image icon (📷) in the input area\n"
                "2. Upload your image\n"
                "3. Add a custom prompt (optional)\n"
                "4. Select your target platform\n"
                "5. I'll analyze it with Gemini AI and provide insights!\n\n"
                "This will give you:\n"
                "• Content ideas based on the image\n"
                "• Relevant hashtag suggestions\n"
                "• Platform-specific recommendations\n"
                "• Engagement tips\n\n"
                "Try uploading an image now!"
            )
            
            return response_content, None, "chat"
            
        except Exception as e:
            return f"Sorry, I encountered an error while processing your image analysis request: {str(e)}", None, "chat"
    
    async def get_chat_sessions(self, user_id: str) -> List[ChatSession]:
        """Get all chat sessions for a user."""
        return await ChatCRUD.get_user_sessions(user_id)
    
    async def get_session_messages(self, session_id: str, user_id: str) -> List[ChatMessage]:
        """Get messages for a specific session."""
        # Verify session belongs to user
        session = await ChatCRUD.get_session_by_id(session_id)
        if not session or session.user_id != user_id:
            raise ValueError("Session not found or access denied")
        
        return await ChatCRUD.get_session_messages(session_id)
    
    async def delete_session(self, session_id: str, user_id: str) -> bool:
        """Delete a chat session."""
        return await ChatCRUD.delete_session(session_id, user_id)