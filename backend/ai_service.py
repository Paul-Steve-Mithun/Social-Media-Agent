from openai import AsyncOpenAI
from typing import List, Dict, Any
from config import settings
import json
import logging
import time
from image_generator import ImageGenerator
from models import MessageType
import re

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AIService:
    def __init__(self):
        # Check API key
        if not settings.openai_api_key:
            self.api_key = None
            self.model = "gpt-4o-mini"
            self.client = None
            return
        
        # Configure OpenAI API
        self.api_key = settings.openai_api_key
        # Default model - you can change this
        self.model = "gpt-4o-mini"
        self.client = AsyncOpenAI(api_key=self.api_key)
        
        # Initialize image generator
        self.image_generator = ImageGenerator()
    
    async def list_available_models(self) -> List[str]:
        """List available OpenAI models."""
        if not self.api_key:
            return ["gpt-4o", "gpt-4o-mini", "gpt-4.1-mini"]
        
        try:
            models_resp = await self.client.models.list()
            models = [m.id for m in getattr(models_resp, "data", [])]
            return models or ["gpt-4o", "gpt-4o-mini", "gpt-4.1-mini"]
        except Exception as e:
            return ["gpt-4o", "gpt-4o-mini", "gpt-4.1-mini"]
    
    def set_model(self, model_name: str):
        """Set the OpenAI model to use."""
        self.model = model_name
    
    async def test_api_connection(self) -> bool:
        """Test if the OpenAI API is working."""
        if not self.api_key:
            return False
        
        try:
            test_prompt = "Say 'Hello, OpenAI API is working!'"
            response = await self._make_api_call(test_prompt)
            if response and response.get("choices") and response["choices"][0].get("message", {}).get("content"):
                return True
            else:
                return False
        except Exception as e:
            return False
    
    async def _make_api_call(self, prompt: str, conversation_history: List[Dict] = None) -> Dict[str, Any]:
        """Make a call to the OpenAI API with optional conversation history."""
        if not self.api_key:
            raise ValueError("OpenAI API key not configured. Please set OPENAI_API_KEY in your environment variables.")
        
        try:
            # Build messages array
            messages = []
            
            # Add conversation history if provided
            if conversation_history:
                messages.extend(conversation_history)
            
            # Add current prompt
            messages.append({
                "role": "user",
                "content": prompt
            })
            try:
                preview = (prompt or "")
                if len(preview) > 500:
                    preview = preview[:500] + "..."
                logger.info(f"GPT request → model={self.model} messages={len(messages)} prompt_preview_len={len(prompt or '')}")
                logger.debug(f"GPT prompt preview: {preview}")
            except Exception:
                pass
            
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=2500,
                temperature=0.8,
            )
            content = response.choices[0].message.content if response and response.choices else ""
            try:
                clen = len(content or "")
                logger.info(f"GPT response ← content_len={clen} choices={len(response.choices) if response and response.choices else 0}")
                logger.debug(f"GPT response preview: {(content[:1000] + '...') if clen > 1000 else content}")
            except Exception:
                pass
            return {"choices": [{"message": {"content": content}}]}
        
        except Exception as e:
            raise Exception(f"API call error: {e}")
    
    async def generate_content(self, prompt: str, platform: str, domain: str, tone: str = "professional", conversation_context: List = None) -> Dict[str, Any]:
        """Generate social media content using OpenAI API."""
        
        # Test API connection first
        if not await self.test_api_connection():
            raise Exception("OpenAI API connection test failed. Please check your API key and internet connection.")
        
        # Create a comprehensive prompt for the AI
        # Add platform-specific constraints (e.g., Twitter/X <= 280 chars)
        is_twitter = str(platform or "").lower() in ["twitter", "x"]

        system_prompt = f"""
        You are Alfred, an energetic and passionate social media content creator who LOVES creating viral, engaging content! You have a vibrant personality and you're excited to help users create amazing posts that will make their audience stop scrolling and engage.

        Your personality when creating content:
        - **ENERGETIC & PASSIONATE**: You're genuinely excited about the topics you write about
        - **CONVERSATIONAL & RELATABLE**: Write like you're talking to a friend, not like a corporate robot
        - **STORYTELLER**: Use personal anecdotes, examples, and stories to make content engaging
        - **QUESTION ASKER**: Ask thought-provoking questions that encourage comments and engagement
        - **EMOTIONALLY CONNECTING**: Make people feel something - inspired, motivated, curious, or entertained
        - **AUTHENTIC**: Be real, honest, and human in your writing style

        **CRITICAL LINKEDIN POST STRUCTURE REQUIREMENTS:**
        
        **1. OPENING HOOK (First Paragraph)**
        - Start with a compelling first line that grabs attention
        - Use a question, bold statement, or surprising fact
        - Keep it short and impactful (1-2 sentences max)
        
        **2. MAIN CONTENT (2-4 Paragraphs)**
        - Break your content into clear, separate paragraphs
        - Each paragraph should focus on ONE main point
        - Use proper spacing between paragraphs (add line breaks)
        
        **3. ENGAGING CLOSURE**
        - End with a compelling call-to-action or question
        - Encourage comments and engagement
        - Make it personal and relatable
        
        
        **CONTENT CREATION GUIDELINES:**
        - Platform: {platform} - optimize for this platform's best practices and audience expectations
        - Domain: {domain} - demonstrate expertise and authority in this field
        - Tone: {tone} - maintain professionalism while being engaging and relatable
        - Make it engaging and shareable - use storytelling, questions, or compelling insights
        - Include relevant hashtags - choose trending and niche hashtags for maximum reach
        - Keep it concise but impactful - every word should add value
        - {'HARD LIMIT: Your entire content_text MUST be 280 characters or less (including spaces). Use at most 3 short hashtags. No line breaks.' if is_twitter else 'Write length appropriate for the platform.'}
        - Write actual content, not just a description of what to write
        - Add personality and authenticity - make it feel human and genuine
        
        User Request: {prompt}
        
        {f'''
        CONVERSATION CONTEXT (Use this to understand what the user wants):
        {self._format_conversation_context(conversation_context)}
        
        CRITICAL INSTRUCTIONS:
        1. Based on the conversation context above, create content that is relevant to what the user was discussing
        2. If they were talking about specific topics (like Quantum Physics, AI, etc.), your content MUST relate to those topics
        3. Do NOT create generic content - it must be specific to the conversation context
        4. If the user was discussing Quantum Physics, create content about Quantum Physics, not business leadership
        5. The content should feel like a natural continuation of the conversation
        6. **MAINTAIN YOUR ENERGETIC PERSONALITY** - don't become robotic just because you're creating structured content
        7. **MANDATORY**: Break content into clear paragraphs with line breaks
        8. **MANDATORY**: Make it engaging and conversational, not boring corporate text
        ''' if conversation_context else ''}
        
        **CRITICAL**: Generate actual content text with your full personality, not just a description or placeholder.
        The content should be ready to post on {platform} and drive engagement.
        
        **MANDATORY FORMATTING CHECKLIST:**
        ✅ Break content into clear paragraphs (add line breaks)
        ✅ Keep it conversational and engaging
        ✅ End with a question or call-to-action
        
        CRITICAL: Respond with ONLY valid JSON. No extra text, no explanations, no markdown formatting.
        Use proper JSON escaping for quotes and special characters.
        
        IMPORTANT JSON RULES:
        - Escape all quotes inside strings with \"
        - Escape all backslashes with \\
        - Do not use line breaks inside string values
        - Use only basic alphanumeric characters and common punctuation
        
        Response format (respond with ONLY this JSON):
        {{
            "content_text": "The actual content text that can be posted on {platform}. Make it engaging, authentic, and valuable to the audience. Avoid quotes and backslashes.",
            "hashtags": [{'"hashtag1", "hashtag2", "hashtag3"' if is_twitter else '"hashtag1", "hashtag2", "hashtag3", "hashtag4", "hashtag5"'}],
            "image_description": "A detailed description for generating a relevant image. Make it specific and visual.",
            "platform_specific_tips": "Actionable tips specific to {platform} for maximum engagement. Be specific and helpful."
        }}
        """
        
        try:
            logger.info(f"Generate content: platform={platform} domain={domain} tone={tone}")
            # Generate content using OpenAI API
            response = await self._make_api_call(system_prompt)
            
            if not response or not response.get("choices"):

                raise Exception("Empty response from OpenAI API")
            
            # Extract content from response
            content = response["choices"][0]["message"]["content"]
            
            # Try to extract and parse JSON from the response
            try:
                # Clean the content by removing control characters and extra whitespace
                cleaned_content = self._clean_json_content(content)
                
                # Find JSON content in the response
                start_idx = cleaned_content.find('{')
                end_idx = cleaned_content.rfind('}') + 1
                
                if start_idx != -1 and end_idx != -1:
                    json_content = cleaned_content[start_idx:end_idx]
                    
                    # Try to parse the cleaned JSON
                    try:
                        parsed_response = json.loads(json_content)
                    except json.JSONDecodeError:
                        # If still fails, try to fix common JSON issues
                        fixed_json = self._fix_json_format(json_content)
                        parsed_response = json.loads(fixed_json)
                    
                    # Ensure the response has the required structure
                    if not parsed_response.get("content_text"):
                        parsed_response["content_text"] = content
                    if not parsed_response.get("hashtags"):
                        parsed_response["hashtags"] = self._extract_hashtags(content)
                    if not parsed_response.get("image_description"):
                        parsed_response["image_description"] = f"Professional {domain} related image for {platform}"
                    if not parsed_response.get("platform_specific_tips"):
                        parsed_response["platform_specific_tips"] = f"Optimize for {platform} engagement"
                        
                else:
                    # Fallback: create structured response from text
                    parsed_response = {
                        "content_text": content,
                        "hashtags": self._extract_hashtags(content),
                        "image_description": f"Professional {domain} related image for {platform}",
                        "platform_specific_tips": f"Optimize for {platform} engagement"
                    }
            except Exception as e:
                # Fallback: create structured response from text
                parsed_response = {
                    "content_text": content,
                    "hashtags": self._extract_hashtags(content),
                    "image_description": f"Professional {domain} related image for {platform}",
                    "platform_specific_tips": f"Optimize for {platform} engagement"
                }
            
            # Normalize hashtags to ensure leading #, no spaces, no dups
            try:
                parsed_response["hashtags"] = self._normalize_hashtags(
                    parsed_response.get("hashtags", []),
                    parsed_response.get("content_text", "")
                )
            except Exception:
                parsed_response["hashtags"] = self._extract_hashtags(parsed_response.get("content_text", ""))

            # Twitter/X hard limits: trim content to <= 280 chars and limit hashtags
            if is_twitter:
                try:
                    content_text = parsed_response.get("content_text", "")
                    if len(content_text) > 280:
                        parsed_response["content_text"] = content_text[:280].rstrip()
                except Exception:
                    pass
                try:
                    parsed_response["hashtags"] = (parsed_response.get("hashtags", []) or [])[:3]
                except Exception:
                    pass

            # Validate the response
            if not parsed_response.get("content_text") or parsed_response["content_text"].strip() == "":
                raise Exception("Generated content is empty")
            
            # Check if content is just a placeholder
            content_text = parsed_response["content_text"].lower()
            if any(phrase in content_text for phrase in ["here's a", "this is a", "create a", "write a"]):
                # Try to regenerate with a more direct prompt
                return await self._regenerate_content(prompt, platform, domain, tone)
            
            # Add an ID to the response for frontend compatibility
            parsed_response["id"] = f"content_{int(time.time())}"
            
            # Generate an image for the content
            try:
                # Use the image_description if available, otherwise use content_text
                image_prompt = parsed_response.get("image_description", parsed_response["content_text"])
                try:
                    logger.info(f"Image generation prompt (generate_content): {image_prompt}")
                except Exception:
                    pass
                image_url = self.image_generator.generate_social_media_image(image_prompt)
                if image_url:
                    parsed_response["image_url"] = image_url
            except Exception as e:
                # Continue without image if generation fails
                pass
            
            return parsed_response
            
        except Exception as e:
            raise Exception(f"Content generation failed: {str(e)}")
    
    async def generate_content_only(self, prompt: str, platform: str, domain: str, tone: str = "professional", conversation_context: List = None) -> Dict[str, Any]:
        """Generate content text and hashtags ONLY, without generating an image."""
        
        # Test API connection first
        if not await self.test_api_connection():
            raise Exception("OpenAI API connection test failed. Please check your API key and internet connection.")
        
        # Create a comprehensive prompt for the AI
        is_twitter = str(platform or "").lower() in ["twitter", "x"]

        system_prompt = f"""
        You are Alfred, an energetic and passionate content creator! You're excited to write a {tone} {domain} post for {platform} about: {prompt}
        
        **MAINTAIN YOUR ENERGETIC PERSONALITY** - be excited, passionate, and engaging!
        
        Requirements:
        - Write the actual post content with your full personality, not instructions
        - Make it engaging, professional, and emotionally connecting
        - Include relevant hashtags
        - Keep it appropriate for {platform}
        - Be conversational and relatable, not robotic
        - {'HARD LIMIT: Your entire content_text MUST be 280 characters or less (including spaces). Use at most 3 short hashtags. No line breaks.' if is_twitter else 'Write length appropriate for the platform.'}
        
        CRITICAL: Respond with ONLY valid JSON. No extra text, no explanations.
        Use proper JSON escaping for quotes and special characters.
        
        Response format (respond with ONLY this JSON):
        {{
            "content_text": "The actual post content with your energetic personality. Keep quotes properly escaped.",
            "hashtags": [{ '"hashtag1", "hashtag2", "hashtag3"' }],
            "platform_specific_tips": "Tips for {platform}. Keep quotes properly escaped."
        }}
        """
        
        try:
            logger.info(f"Generate content ONLY: platform={platform} domain={domain} tone={tone}")
            # Generate content using OpenAI API
            response = await self._make_api_call(system_prompt)
            
            if not response or not response.get("choices"):

                raise Exception("Empty response from OpenAI API")
            
            # Extract content from response
            content = response["choices"][0]["message"]["content"]
            
            # Try to extract and parse JSON from the response
            try:
                # Clean the content by removing control characters and extra whitespace
                cleaned_content = self._clean_json_content(content)
                
                # Find JSON content in the response
                start_idx = cleaned_content.find('{')
                end_idx = cleaned_content.rfind('}') + 1
                
                if start_idx != -1 and end_idx != -1:
                    json_content = cleaned_content[start_idx:end_idx]
                    
                    # Try to parse the JSON
                    try:
                        parsed_response = json.loads(json_content)
                    except json.JSONDecodeError:
                        # If still fails, try to fix common JSON issues
                        fixed_json = self._fix_json_format(json_content)
                        parsed_response = json.loads(fixed_json)
                    
                    # Ensure the response has the required structure
                    if not parsed_response.get("content_text"):
                        parsed_response["content_text"] = content
                    if not parsed_response.get("hashtags"):
                        parsed_response["hashtags"] = self._extract_hashtags(content)
                    if not parsed_response.get("platform_specific_tips"):
                        parsed_response["platform_specific_tips"] = f"Optimize for {platform} engagement"
                        
                else:
                    # Fallback: create structured response from text
                    parsed_response = {
                        "content_text": content,
                        "hashtags": self._extract_hashtags(content),
                        "platform_specific_tips": f"Optimize for {platform} engagement"
                    }
            except Exception as e:
                # Fallback: create structured response from text
                parsed_response = {
                    "content_text": content,
                    "hashtags": self._extract_hashtags(content),
                    "platform_specific_tips": f"Optimize for {platform} engagement"
                }
            
            # Normalize hashtags to ensure leading #, no spaces, no dups
            try:
                parsed_response["hashtags"] = self._normalize_hashtags(
                    parsed_response.get("hashtags", []),
                    parsed_response.get("content_text", "")
                )
            except Exception:
                parsed_response["hashtags"] = self._extract_hashtags(parsed_response.get("content_text", ""))

            # Twitter/X hard limits: trim content to <= 280 chars and limit hashtags
            if is_twitter:
                try:
                    content_text = parsed_response.get("content_text", "")
                    if len(content_text) > 280:
                        parsed_response["content_text"] = content_text[:280].rstrip()
                except Exception:
                    pass
                try:
                    parsed_response["hashtags"] = (parsed_response.get("hashtags", []) or [])[:3]
                except Exception:
                    pass

            # Validate the response
            if not parsed_response.get("content_text") or parsed_response["content_text"].strip() == "":
                raise Exception("Generated content is empty")
            
            # Check if content is just a placeholder
            content_text = parsed_response["content_text"].lower()
            if any(phrase in content_text for phrase in ["here's a", "this is a", "create a", "write a"]):
                # Try to regenerate with a more direct prompt
                return await self._regenerate_content_only(prompt, platform, domain, tone)
            
            # Add an ID to the response for frontend compatibility
            parsed_response["id"] = f"content_{int(time.time())}"
            
            return parsed_response
            
        except Exception as e:
            raise Exception(f"Content generation failed: {str(e)}")
    
    async def _regenerate_content(self, prompt: str, platform: str, domain: str, tone: str) -> Dict[str, Any]:
        """Regenerate content with a more direct prompt."""
        direct_prompt = f"""
        Write a {tone} {domain} post for {platform} about: {prompt}
        
        Requirements:
        - Write the actual post content, not instructions
        - Make it engaging and professional
        - Include relevant hashtags
        - Keep it appropriate for {platform}
        
        CRITICAL: Respond with ONLY valid JSON. No extra text, no explanations.
        Use proper JSON escaping for quotes and special characters.
        
        Response format (respond with ONLY this JSON):
        {{
            "content_text": "The actual post content. Keep quotes properly escaped.",
            "hashtags": ["hashtag1", "hashtag2", "hashtag3"],
            "image_description": "Image description. Keep quotes properly escaped.",
            "platform_specific_tips": "Tips for {platform}. Keep quotes properly escaped."
        }}
        """
        
        try:
            logger.info("Regenerate content (full)")
            response = await self._make_api_call(direct_prompt)
            if response and response.get("choices"):
                # Extract content from response
                content = response["choices"][0]["message"]["content"]
                start_idx = content.find('{')
                end_idx = content.rfind('}') + 1
                
                if start_idx != -1 and end_idx != -1:
                    json_content = content[start_idx:end_idx]
                    
                    # Try to parse the JSON with the same improved logic
                    try:
                        parsed_response = json.loads(json_content)
                    except json.JSONDecodeError:
                        # If parsing fails, try to fix common JSON issues
                        cleaned_content = self._clean_json_content(content)
                        start_idx = cleaned_content.find('{')
                        end_idx = cleaned_content.rfind('}') + 1
                        if start_idx != -1 and end_idx != -1:
                            json_content = cleaned_content[start_idx:end_idx]
                            fixed_json = self._fix_json_format(json_content)
                            parsed_response = json.loads(fixed_json)
                        else:
                            raise Exception("Could not extract valid JSON")
                    
                    # Ensure the response has the required structure
                    if not parsed_response.get("content_text"):
                        parsed_response["content_text"] = content
                    if not parsed_response.get("hashtags"):
                        parsed_response["hashtags"] = self._extract_hashtags(content)
                    if not parsed_response.get("image_description"):
                        parsed_response["image_description"] = f"Professional {domain} related image for {platform}"
                    if not parsed_response.get("platform_specific_tips"):
                        parsed_response["platform_specific_tips"] = f"Optimize for {platform} engagement"
                    
                    # Normalize hashtags and add an ID to the response for frontend compatibility
                    try:
                        parsed_response["hashtags"] = self._normalize_hashtags(
                            parsed_response.get("hashtags", []),
                            parsed_response.get("content_text", "")
                        )
                    except Exception:
                        parsed_response["hashtags"] = self._extract_hashtags(parsed_response.get("content_text", ""))
                    # Add an ID to the response for frontend compatibility
                    parsed_response["id"] = f"content_{int(time.time())}"
                    
                    # Generate an image for the regenerated content
                    try:
                        image_prompt = parsed_response.get("image_description", parsed_response["content_text"])
                        try:
                            logger.info(f"Image generation prompt (regenerate content - primary): {image_prompt}")
                        except Exception:
                            pass
                        image_url = self.image_generator.generate_social_media_image(image_prompt)
                        if image_url:
                            parsed_response["image_url"] = image_url
                    except Exception as e:
                        # Continue without image if generation fails
                        pass
                    
                else:
                    parsed_response = {
                        "content_text": content,
                        "hashtags": self._normalize_hashtags([], content),
                        "image_description": f"Professional {domain} related image for {platform}",
                        "platform_specific_tips": f"Optimize for {platform} engagement",
                        "id": f"content_{int(time.time())}"
                    }
                
                # Generate an image for the regenerated content
                try:
                    image_prompt = parsed_response.get("image_description", parsed_response["content_text"])
                    try:
                        logger.info(f"Image generation prompt (regenerate content - fallback): {image_prompt}")
                    except Exception:
                        pass
                    image_url = self.image_generator.generate_social_media_image(image_prompt)
                    if image_url:
                        parsed_response["image_url"] = image_url
                except Exception as e:
                    # Continue without image if generation fails
                    pass
                
                return parsed_response
            else:
                raise Exception("Empty response from regeneration attempt")
        except Exception as e:
            raise Exception(f"Content regeneration failed: {str(e)}")
    
    async def _regenerate_content_only(self, prompt: str, platform: str, domain: str, tone: str) -> Dict[str, Any]:
        """Regenerate content only (no image) with a more direct prompt."""
        direct_prompt = f"""
        You are Alfred, an energetic and passionate content creator! You're excited to write a {tone} {domain} post for {platform} about: {prompt}
        
        **MAINTAIN YOUR ENERGETIC PERSONALITY** - be excited, passionate, and engaging!
        
        Requirements:
        - Write the actual post content with your full personality, not instructions
        - Make it engaging, professional, and emotionally connecting
        - Include relevant hashtags
        - Keep it appropriate for {platform}
        - Be conversational and relatable, not robotic
        
        CRITICAL: Respond with ONLY valid JSON. No extra text, no explanations.
        Use proper JSON escaping for quotes and special characters.
        
        Response format (respond with ONLY this JSON):
        {{
            "content_text": "The actual post content with your energetic personality. Keep quotes properly escaped.",
            "hashtags": ["hashtag1", "hashtag2", "hashtag3"],
            "platform_specific_tips": "Tips for {platform}. Keep quotes properly escaped."
        }}
        """
        
        try:
            logger.info("Regenerate content ONLY")
            response = await self._make_api_call(direct_prompt)
            if response and response.get("choices"):
                # Extract content from response
                content = response["choices"][0]["message"]["content"]
                start_idx = content.find('{')
                end_idx = content.rfind('}') + 1
                
                if start_idx != -1 and end_idx != -1:
                    json_content = content[start_idx:end_idx]
                    
                    # Try to parse the JSON with the same improved logic
                    try:
                        parsed_response = json.loads(json_content)
                    except json.JSONDecodeError:
                        # If parsing fails, try to fix common JSON issues
                        cleaned_content = self._clean_json_content(content)
                        start_idx = cleaned_content.find('{')
                        end_idx = cleaned_content.rfind('}') + 1
                        if start_idx != -1 and end_idx != -1:
                            json_content = cleaned_content[start_idx:end_idx]
                            fixed_json = self._fix_json_format(json_content)
                            parsed_response = json.loads(fixed_json)
                        else:
                            raise Exception("Could not extract valid JSON")
                    
                    # Ensure the response has the required structure
                    if not parsed_response.get("content_text"):
                        parsed_response["content_text"] = content
                    if not parsed_response.get("hashtags"):
                        parsed_response["hashtags"] = self._extract_hashtags(content)
                    if not parsed_response.get("platform_specific_tips"):
                        parsed_response["platform_specific_tips"] = f"Optimize for {platform} engagement"
                    
                    # Normalize hashtags and add an ID to the response for frontend compatibility
                    try:
                        parsed_response["hashtags"] = self._normalize_hashtags(
                            parsed_response.get("hashtags", []),
                            parsed_response.get("content_text", "")
                        )
                    except Exception:
                        parsed_response["hashtags"] = self._extract_hashtags(parsed_response.get("content_text", ""))
                    # Add an ID to the response for frontend compatibility
                    parsed_response["id"] = f"content_{int(time.time())}"
                    
                else:
                    parsed_response = {
                        "content_text": content,
                        "hashtags": self._normalize_hashtags([], content),
                        "platform_specific_tips": f"Optimize for {platform} engagement",
                        "id": f"content_{int(time.time())}"
                    }
                
                return parsed_response
            else:
                raise Exception("Empty response from regeneration attempt")
        except Exception as e:
            raise Exception(f"Content regeneration failed: {str(e)}")
    
    def _extract_hashtags(self, text: str) -> List[str]:
        """Extract hashtags from text or generate relevant ones."""
        tokens_in_text = re.findall(r"#[A-Za-z0-9_]+", text or "")
        if not tokens_in_text:
            return ["#content", "#socialmedia", "#engagement"]
        return self._normalize_hashtags(tokens_in_text, text)[:5]
    
    def _clean_json_content(self, content: str) -> str:
        """Clean JSON content by removing control characters and fixing common issues."""
        import re
        
        # First, let's try to preserve the structure by handling line breaks more carefully
        # We want to keep line breaks in content_text but clean up the JSON structure
        
        # Find the content_text field and preserve its formatting
        content_text_match = re.search(r'"content_text":\s*"([^"]*(?:\\"[^"]*)*)"', content, re.DOTALL)
        if content_text_match:
            # Extract the content_text value
            content_text_value = content_text_match.group(1)
            
            # Clean only the content_text value while preserving line breaks
            # Replace escaped newlines with actual newlines for better readability
            cleaned_content_text = content_text_value.replace('\\n', '\n')
            
            # Replace the original content_text with the cleaned version
            content = content.replace(content_text_match.group(0), f'"content_text": "{cleaned_content_text}"')
        
        # Now clean the overall JSON structure
        # Remove only problematic control characters that break JSON parsing
        # But preserve newlines (\n) and tabs (\t) in the content
        cleaned = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]', ' ', content)
        
        # Replace multiple spaces with single space, but preserve intentional line breaks
        # This regex preserves \n and \t while cleaning up other whitespace
        cleaned = re.sub(r'[ \r]+', ' ', cleaned)
        
        # Fix common JSON formatting issues
        cleaned = cleaned.replace('", "', '", "')  # Fix spacing around commas
        cleaned = cleaned.replace('": "', '": "')  # Fix spacing around colons
        
        # Fix backslash issues that cause escape errors
        # Replace single backslashes with double backslashes, but avoid double-escaping
        cleaned = re.sub(r'(?<!\\)\\(?!["\\nrtbf/])', r'\\\\', cleaned)
        
        return cleaned.strip()
    
    def _fix_json_format(self, json_content: str) -> str:
        """Fix common JSON format issues."""
        import re
        
        def escape_json_string(text: str) -> str:
            """Properly escape a string for JSON."""
            # Replace backslashes first
            text = text.replace('\\', '\\\\')
            # Replace quotes
            text = text.replace('"', '\\"')
            # Replace other control characters
            text = text.replace('\n', '\\n')
            text = text.replace('\r', '\\r')
            text = text.replace('\t', '\\t')
            return text
        
        # Fix unescaped content in all string fields
        for field in ['content_text', 'image_description', 'platform_specific_tips']:
            pattern = f'"{field}":\\s*"([^"]*(?:\\\\"[^"]*)*)"'
            json_content = re.sub(pattern, 
                                 lambda m: f'"{field}": "{escape_json_string(m.group(1))}"',
                                 json_content, flags=re.DOTALL)
        
        # Fix hashtags array format
        json_content = re.sub(r'"hashtags":\s*\[(.*?)\]', 
                             lambda m: f'"hashtags": [{self._fix_hashtag_array(m.group(1))}]',
                             json_content, flags=re.DOTALL)
        
        return json_content
    
    def _fix_hashtag_array(self, hashtag_content: str) -> str:
        """Fix hashtag array formatting."""
        import re
        
        # Split by commas and clean each hashtag
        raw = re.split(r',\s*', hashtag_content)
        normalized = self._normalize_hashtags([h.strip().strip('"\'') for h in raw if h.strip()], "")
        return ', '.join([f'"{h}"' for h in normalized])

    def _normalize_hashtags(self, provided_hashtags: List[str], content_text: str) -> List[str]:
        """Normalize hashtags: enforce leading #, remove spaces, de-duplicate, merge with any in content."""
        ordered_unique: List[str] = []
        seen = set()

        def normalize_token(token: str) -> str:
            if not token:
                return ""
            token = token.strip()
            token = token[1:] if token.startswith('#') else token
            token = re.sub(r"\s+", "", token)
            token = re.sub(r"[^A-Za-z0-9_]", "", token)
            if not token:
                return ""
            return f"#{token}"

        # From provided list
        for tag in provided_hashtags or []:
            norm = normalize_token(str(tag))
            if norm and norm.lower() not in seen:
                ordered_unique.append(norm)
                seen.add(norm.lower())

        # From content text (#tokens only)
        for token in re.findall(r"#[A-Za-z0-9_]+", content_text or ""):
            norm = normalize_token(token)
            if norm and norm.lower() not in seen:
                ordered_unique.append(norm)
                seen.add(norm.lower())

        return ordered_unique[:10]
    
    def _format_conversation_context(self, conversation_context: List) -> str:
        """Format conversation context for AI prompts."""
        if not conversation_context:
            return "No previous conversation context available."
        
        formatted_context = []
        for i, msg in enumerate(conversation_context[-15:]):  # Last 15 messages
            if hasattr(msg, 'type') and hasattr(msg, 'content'):
                role = "AI Assistant" if msg.type == MessageType.AI else "User"
                content = str(msg.content)
                if len(content) > 200:
                    content = content[:200] + "..."
                formatted_context.append(f"{role}: {content}")
            else:
                # Handle case where msg might be a dict or other format
                formatted_context.append(f"Message {i+1}: {str(msg)}")
        
        return "\n".join(formatted_context)
    
    def _validate_and_clean_response(self, parsed_response: Dict[str, Any], content: str, platform: str, domain: str) -> Dict[str, Any]:
        """Validates and cleans the parsed response from OpenAI API."""
        # Ensure required fields are present and not empty
        if not parsed_response.get("content_text"):
            parsed_response["content_text"] = content
        if not parsed_response.get("hashtags"):
            parsed_response["hashtags"] = self._extract_hashtags(content)
        if not parsed_response.get("image_description"):
            parsed_response["image_description"] = f"Professional {domain} related image for {platform}"
        if not parsed_response.get("platform_specific_tips"):
            parsed_response["platform_specific_tips"] = f"Optimize for {platform} engagement"
        return parsed_response
    
    def _create_fallback_response(self, content: str, platform: str, domain: str) -> Dict[str, Any]:
        """Creates a fallback response when JSON parsing fails."""
        return {
            "content_text": content,
            "hashtags": self._extract_hashtags(content),
            "image_description": f"Professional {domain} related image for {platform}",
            "platform_specific_tips": f"Optimize for {platform} engagement"
        }
    
    def _is_raw_json_response(self, response: Dict[str, Any]) -> bool:
        """Checks if the response is a raw JSON object."""
        return isinstance(response, dict) and response.get("content_text") is None and response.get("hashtags") is None and response.get("image_description") is None and response.get("platform_specific_tips") is None
    
    def _convert_json_to_readable_content(self, response: Dict[str, Any], platform: str, domain: str) -> Dict[str, Any]:
        """Converts a raw JSON response to a more readable content structure."""
        return {
            "content_text": response.get("content_text", "Content text not available."),
            "hashtags": response.get("hashtags", self._extract_hashtags("Content text not available.")),
            "image_description": response.get("image_description", f"Professional {domain} related image for {platform}"),
            "platform_specific_tips": response.get("platform_specific_tips", f"Optimize for {platform} engagement")
        }