import google.generativeai as genai
import logging
import base64
from typing import Dict, Any, Optional
from config import settings
from PIL import Image
import io

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ImageAnalyzer:
    def __init__(self):
        # Check if Gemini API key is configured
        self.gemini_api_key = settings.gemini_api_key
        self.model = None
        
        if self.gemini_api_key:
            try:
                # Configure Gemini API
                genai.configure(api_key=self.gemini_api_key)
                self.model = genai.GenerativeModel('gemini-1.5-flash')
            except Exception as e:
                logger.error(f"Failed to initialize Gemini API: {str(e)}")
                self.gemini_api_key = None
                self.model = None
        else:
            logger.warning("Gemini API key not configured - will use fallback analysis mode")
        

    
    async def analyze_image(self, image_data: bytes, user_prompt: str = "", template_message: str = "") -> Dict[str, Any]:
        """
        Analyze an image using Gemini API and return insights.
        
        Args:
            image_data: Raw image bytes
            user_prompt: User's specific question or prompt about the image
            template_message: Template message for context
        
        Returns:
            Dictionary containing analysis results
        """
        try:
            # Check if Gemini API is available
            if not self.model or not self.gemini_api_key:
                logger.info("Gemini API not available, using fallback analysis")
                return await self._fallback_image_analysis(image_data, user_prompt, template_message)
            
            # Validate API key again (in case it was changed)
            if not settings.gemini_api_key:
                logger.warning("Gemini API key not configured, using fallback analysis")
                return await self._fallback_image_analysis(image_data, user_prompt, template_message)
            
            # Convert bytes to PIL Image
            image = Image.open(io.BytesIO(image_data))
            
            # Create the prompt for Gemini
            system_prompt = f"""
            You are Alfred, an intelligent social media content creation assistant. You're analyzing an image to provide valuable insights to help users create engaging content.

            **ANALYSIS REQUIREMENTS:**
            1. **Visual Description**: Provide a clear, detailed description of what you see in the image
            2. **Content Opportunities**: Identify potential social media content ideas based on this image
            3. **Hashtag Suggestions**: Suggest relevant hashtags for social media posts
            4. **Platform Recommendations**: Suggest which social media platforms would work best for this content
            5. **Engagement Tips**: Provide tips on how to make content from this image more engaging
            6. **Storytelling Elements**: Identify narrative elements that could make for compelling posts

            **USER CONTEXT:**
            User Prompt: {user_prompt if user_prompt else "Analyze this image for social media content creation"}
            
            **TEMPLATE MESSAGE:**
            {template_message if template_message else "No additional context provided"}

            **RESPONSE FORMAT:**
            Provide your analysis in a structured, helpful format that includes:
            - A comprehensive visual description
            - Multiple content creation ideas
            - Relevant hashtag suggestions
            - Platform-specific recommendations
            - Engagement and storytelling tips

            Be enthusiastic, professional, and provide actionable insights that will help the user create amazing social media content.
            """
            
            # Generate content using Gemini
            response = self.model.generate_content([system_prompt, image])
            
            if response and response.text:
                # Extract insights from the response
                insights = response.text.strip()
                
                # Create structured response
                analysis_result = {
                    "image_analysis": insights,
                    "user_prompt": user_prompt,
                    "template_message": template_message,
                    "analysis_type": "image_insights",
                    "model_used": "gemini-pro-vision",
                    "success": True
                }
                
                logger.info("Image analysis completed successfully")
                return analysis_result
            else:
                logger.error("Empty response from Gemini API")
                return {
                    "image_analysis": "Unable to analyze the image. Please try again.",
                    "user_prompt": user_prompt,
                    "template_message": template_message,
                    "analysis_type": "image_insights",
                    "model_used": "gemini-pro-vision",
                    "success": False,
                    "error": "Empty response from Gemini API"
                }
                
        except Exception as e:
            error_msg = str(e)
            logger.error(f"Error analyzing image: {error_msg}")
            
            # Provide specific error messages for common issues
            if "API key" in error_msg.lower() or "authentication" in error_msg.lower():
                user_friendly_error = "Authentication failed. Please check your Gemini API key."
            elif "timeout" in error_msg.lower() or "dns" in error_msg.lower() or "connection" in error_msg.lower():
                user_friendly_error = "Connection timeout. Please check your internet connection and try again."
            elif "quota" in error_msg.lower() or "limit" in error_msg.lower():
                user_friendly_error = "API quota exceeded. Please try again later or check your Gemini API usage."
            else:
                user_friendly_error = f"Analysis failed: {error_msg}"
            
            return {
                "image_analysis": user_friendly_error,
                "user_prompt": user_prompt,
                "template_message": template_message,
                "analysis_type": "image_insights",
                "model_used": "gemini-pro-vision",
                "success": False,
                "error": error_msg
            }
    
    async def _fallback_image_analysis(self, image_data: bytes, user_prompt: str = "", template_message: str = "") -> Dict[str, Any]:
        """Fallback image analysis when Gemini API is not available."""
        try:
            # Basic image analysis using PIL
            image = Image.open(io.BytesIO(image_data))
            
            # Get basic image information
            width, height = image.size
            format_name = image.format
            mode = image.mode
            
            # Create a basic analysis based on image properties
            analysis = f"""🖼️ **Image Analysis (Fallback Mode)**

**Image Details:**
- Dimensions: {width} x {height} pixels
- Format: {format_name}
- Color Mode: {mode}

**Content Suggestions:**
Since I'm running in fallback mode (Gemini API not configured), here are some general tips:

1. **Image Quality**: This {width}x{height} image can work well for social media
2. **Platform Recommendations**: 
   - LinkedIn: Professional content, business insights
   - Instagram: Visual storytelling, lifestyle content
   - Twitter: Quick insights, trending topics
   - Facebook: Community engagement, family-friendly content

3. **Content Ideas:**
   - Share insights related to the image subject
   - Ask your audience what they see or think
   - Use it as a conversation starter
   - Combine with relevant hashtags

**To get full AI-powered analysis:**
Please set your `GEMINI_API_KEY` environment variable and restart the server.

**User Prompt:** {user_prompt if user_prompt else "No specific prompt provided"}
**Target Platform:** {template_message if template_message else "General social media"}

This fallback analysis gives you basic guidance while you set up the full Gemini AI integration! 🚀"""
            
            return {
                "image_analysis": analysis,
                "user_prompt": user_prompt,
                "template_message": template_message,
                "analysis_type": "fallback_analysis",
                "model_used": "fallback_mode",
                "success": True,
                "fallback_mode": True
            }
            
        except Exception as e:
            logger.error(f"Error in fallback image analysis: {str(e)}")
            return {
                "image_analysis": f"Fallback analysis failed: {str(e)}. Please check your image file and try again.",
                "user_prompt": user_prompt,
                "template_message": template_message,
                "analysis_type": "fallback_analysis",
                "model_used": "fallback_mode",
                "success": False,
                "error": str(e),
                "fallback_mode": True
            }
    
    async def analyze_image_for_content_creation(self, image_data: bytes, platform: str = "linkedin", domain: str = "business") -> Dict[str, Any]:
        """
        Analyze an image specifically for content creation on a given platform and domain.
        
        Args:
            image_data: Raw image bytes
            platform: Target social media platform
            domain: Content domain/topic area
        
        Returns:
            Dictionary containing platform-specific content insights
        """
        try:
            # Convert bytes to PIL Image
            image = Image.open(io.BytesIO(image_data))
            
            # Create platform-specific prompt
            platform_prompt = f"""
            You are Alfred, an expert social media content creator. Analyze this image specifically for {platform} content creation in the {domain} domain.

            **PLATFORM-SPECIFIC ANALYSIS FOR {platform.upper()}:**
            1. **Visual Assessment**: Describe what you see and how it relates to {domain}
            2. **Content Ideas**: Generate 3-5 specific post ideas for {platform}
            3. **Hashtag Strategy**: Suggest relevant hashtags for {platform} in {domain}
            4. **Engagement Tactics**: How to make this content engaging on {platform}
            5. **Professional Context**: How to position this for {domain} audience on {platform}
            6. **Call-to-Action Ideas**: Suggest compelling CTAs for {platform}

            **{platform.upper()} BEST PRACTICES:**
            - Optimize for professional networking and thought leadership
            - Use industry-specific language and terminology
            - Focus on value-driven content that educates or inspires
            - Include data, insights, or actionable takeaways
            - Maintain professional tone while being engaging

            Provide specific, actionable insights that will help create viral, engaging content on {platform}.
            """
            
            # Generate content using Gemini
            response = self.model.generate_content([platform_prompt, image])
            
            if response and response.text:
                insights = response.text.strip()
                
                analysis_result = {
                    "image_analysis": insights,
                    "platform": platform,
                    "domain": domain,
                    "analysis_type": "platform_specific_insights",
                    "model_used": "gemini-pro-vision",
                    "success": True
                }
                
                logger.info(f"Platform-specific image analysis completed for {platform}")
                return analysis_result
            else:
                logger.error("Empty response from Gemini API for platform-specific analysis")
                return {
                    "image_analysis": f"Unable to analyze the image for {platform} content creation. Please try again.",
                    "platform": platform,
                    "domain": domain,
                    "analysis_type": "platform_specific_insights",
                    "model_used": "gemini-pro-vision",
                    "success": False,
                    "error": "Empty response from Gemini API"
                }
                
        except Exception as e:
            logger.error(f"Error in platform-specific image analysis: {str(e)}")
            return {
                "image_analysis": f"Error analyzing image for {platform}: {str(e)}",
                "platform": platform,
                "domain": domain,
                "analysis_type": "platform_specific_insights",
                "model_used": "gemini-pro-vision",
                "success": False,
                "error": str(e)
            }
