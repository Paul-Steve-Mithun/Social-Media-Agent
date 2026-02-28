"""
Image generation module using Stability AI and Pollinations API as fallback.
"""
import urllib.parse
import requests
import logging
import os
import base64
from datetime import datetime
from typing import Optional
from config import settings

logger = logging.getLogger(__name__)

class ImageGenerator:
    """Generate images using Stability AI Stable Diffusion 3.5 Large and Pollinations as fallback."""
    
    def __init__(self):
        """Initialize the image generator."""
        self.stability_api_key = getattr(settings, 'stability_api_key', None)
        self.pollinations_base_url = "https://image.pollinations.ai/prompt"
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        
        # Create uploads directory if it doesn't exist
        os.makedirs('uploads', exist_ok=True)
        
        if self.stability_api_key:
            if not self.stability_api_key.startswith('sk-'):
                logger.warning("⚠️ Stability AI API key format looks incorrect. Should start with 'sk-'")
            else:
                # List available engines to help debug
                engines = self.list_stability_engines()
                if not engines:
                    logger.warning("⚠️ No Stability AI engines found - API key might be invalid or expired")
        else:
            logger.warning("⚠️ Stability AI API key not configured! Add STABILITY_API_KEY to your .env file")
        
    def generate_image(self, prompt: str, width: int = 1024, height: int = 1024) -> Optional[str]:
        """
        Generate an image from a text prompt using Stability AI Stable Diffusion XL.
        Falls back to Pollinations if Stability AI fails.
        
        Args:
            prompt: Text description for the image
            width: Image width (default: 1024)
            height: Image height (default: 1024)
            
        Returns:
            Local file path of the generated image or None if failed
        """
        try:
            # Try Stability AI first (immediate, high quality)
            if self.stability_api_key:
                stability_result = self._generate_stability_ai(prompt, width, height)
                if stability_result:
                    return stability_result
            
            # Fallback to Pollinations if Stability AI fails or not configured
            return self._generate_pollinations_fallback(prompt, width, height)
                
        except Exception as e:
            logger.error(f"Unexpected error in generate_image: {str(e)}")
            # Final fallback to Pollinations
            return self._generate_pollinations_fallback(prompt, width, height)
    
    def _clean_prompt(self, prompt: str) -> str:
        """
        Clean the prompt for better image generation.
        
        Args:
            prompt: Raw prompt text
            
        Returns:
            Cleaned prompt suitable for image generation
        """
        # Remove special characters that might cause issues
        cleaned = prompt.strip()
        
        # Remove quotes and excessive punctuation
        cleaned = cleaned.replace('"', '').replace("'", "")
        cleaned = cleaned.replace('...', '')
        
        # Enhance the prompt, but avoid forcing illustration when asking for photorealistic/photo
        low = cleaned.lower()
        if ('photo' not in low) and ('photoreal' not in low) and ('realistic' not in low):
            if 'illustration' not in low:
                cleaned += ', professional illustration'
        
        if 'style' not in cleaned.lower():
            cleaned += ', modern style'
        
        # Add quality enhancements
        if 'quality' not in cleaned.lower():
            cleaned += ', high quality'
        
        # Limit length to avoid URL length issues
        if len(cleaned) > 200:
            cleaned = cleaned[:200].strip()
        
        # Ensure it ends properly
        if not cleaned.endswith('.'):
            cleaned += '.'
            
        return cleaned
    
    def _generate_stability_ai(self, prompt: str, width: int, height: int) -> Optional[str]:
        """
        Generate image using Stability AI Stable Diffusion XL.
        
        Args:
            prompt: Text description for the image
            width: Image width
            height: Image height
            
        Returns:
            Local file path of the generated image or None if failed
        """
        try:
            if not self.stability_api_key:
                logger.warning("Stability AI API key not configured")
                return None
            
            # Use Stable Diffusion XL model (correct engine ID)
            url = "https://api.stability.ai/v1/generation/stable-diffusion-xl-1024-v1-0/text-to-image"
            
            headers = {
                "Authorization": f"Bearer {self.stability_api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json"
            }
            
            # Enhanced prompt for better results
            enhanced_prompt = self._enhance_prompt_for_stability(prompt)

            # The SDXL 1024 endpoint expects 1024x1024; clamp to avoid 400s
            req_width = 1024
            req_height = 1024
            
            data = {
                "text_prompts": [
                    {
                        "text": enhanced_prompt,
                        "weight": 1
                    }
                ],
                "cfg_scale": 7,
                "height": req_height,
                "width": req_width,
                "samples": 1,
                "steps": 30,
                "style_preset": "photographic"  # Professional, high-quality style
            }
            
            response = self.session.post(url, headers=headers, json=data, timeout=60)
            
            if response.status_code != 200:
                error_text = response.text
                logger.error(f"Stability AI API error {response.status_code}: {error_text}")
                response.raise_for_status()
            
            result = response.json()
            
            if 'artifacts' in result and len(result['artifacts']) > 0:
                # Get the base64 image data
                image_data = result['artifacts'][0]['base64']
                
                # Save the image locally and return the path
                image_path = self._save_stability_image(image_data, prompt, width, height)
                if image_path:
                    return image_path
                else:
                    logger.error("Failed to save Stability AI image")
                    return None
            else:
                logger.error("No image artifacts returned from Stability AI")
                return None
                
        except Exception as e:
            logger.error(f"Stability AI generation failed: {str(e)}")
            return None
    
    def _enhance_prompt_for_stability(self, prompt: str) -> str:
        """Enhance prompt for better Stability AI results."""
        # Clean the prompt - keep it simple to avoid API issues
        cleaned = prompt.strip()
        
        # Remove markdown and special characters
        cleaned = cleaned.replace("**", "").replace("*", "").replace("`", "")
        cleaned = cleaned.replace("\n", " ").replace("\r", " ")
        cleaned = " ".join(cleaned.split())
        
        # Limit length to avoid issues
        if len(cleaned) > 150:
            cleaned = cleaned[:150].strip()
        
        # Add minimal enhancements
        if 'professional' not in cleaned.lower():
            cleaned += ', professional'
        
        if 'high quality' not in cleaned.lower():
            cleaned += ', high quality'
        
        return cleaned
    
    def _save_stability_image(self, base64_data: str, prompt: str, width: int, height: int) -> Optional[str]:
        """Save Stability AI base64 image data to local file."""
        try:
            # Create filename from prompt
            safe_prompt = "".join(c for c in prompt[:50] if c.isalnum() or c in (' ', '-', '_')).rstrip()
            safe_prompt = safe_prompt.replace(' ', '_')
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            
            filename = f"stability_ai_{safe_prompt}_{timestamp}.png"
            filepath = os.path.join('uploads', filename)
            
            # Decode and save the image
            image_bytes = base64.b64decode(base64_data)
            with open(filepath, 'wb') as f:
                f.write(image_bytes)
            
            return f"/uploads/{filename}"  # Return URL path for frontend
            
        except Exception as e:
            logger.error(f"Failed to save Stability AI image: {str(e)}")
            return None
    
    def _download_pollinations_image(self, image_url: str, prompt: str, width: int, height: int) -> Optional[str]:
        """Download Pollinations AI image and save to local file."""
        try:
            logger.info(f"Downloading Pollinations image from: {image_url}")
            
            # Create filename from prompt
            safe_prompt = "".join(c for c in prompt[:50] if c.isalnum() or c in (' ', '-', '_')).rstrip()
            safe_prompt = safe_prompt.replace(' ', '_')
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            
            filename = f"pollinations_{safe_prompt}_{timestamp}.png"
            filepath = os.path.join('uploads', filename)
            
            # Download the image
            response = self.session.get(image_url, timeout=60)
            response.raise_for_status()
            
            # Save the image
            with open(filepath, 'wb') as f:
                f.write(response.content)
            
            logger.info(f"Successfully downloaded and saved Pollinations image: {filename}")
            return f"/uploads/{filename}"  # Return URL path for frontend
            
        except Exception as e:
            logger.error(f"Failed to download Pollinations image: {str(e)}")
            return None
    
    def _generate_pollinations_fallback(self, prompt: str, width: int, height: int) -> Optional[str]:
        """Fallback to Pollinations AI if Stability AI fails."""
        try:
            # Clean and encode the prompt
            clean_prompt = self._clean_prompt(prompt)
            encoded_prompt = urllib.parse.quote(clean_prompt)
            
            # Build the image URL
            image_url = f"{self.pollinations_base_url}/{encoded_prompt}?width={width}&height={height}&model=flux&enhance=true"
            
            # Download and save the image locally
            local_image_path = self._download_pollinations_image(image_url, prompt, width, height)
            if local_image_path:
                return local_image_path
            else:
                # Fallback to URL if download fails
                logger.warning("Failed to download Pollinations image, returning URL")
                return image_url
                
        except Exception as e:
            logger.error(f"Pollinations fallback failed: {str(e)}")
            return None
    
    def generate_social_media_image(self, prompt: str) -> Optional[str]:
        """
        Generate a social media optimized image.
        
        Args:
            prompt: Text description for the image
            
        Returns:
            URL of the generated image optimized for social media
        """
        # Social media optimal dimensions (square format)
        return self.generate_image(prompt, width=1080, height=1080)
    
    def enhance_prompt_for_image(self, content_text: str, domain: str = "", platform: str = "") -> str:
        """
        Create an enhanced image prompt based on content.
        
        Args:
            content_text: The generated content text
            domain: The content domain
            platform: The target platform
            
        Returns:
            Enhanced prompt for image generation
        """
        # Extract key concepts from content
        content_words = content_text.lower().split()
        key_concepts = []
        
        for word in content_words:
            if len(word) > 3 and word not in ['the', 'and', 'for', 'with', 'this', 'that', 'will', 'are', 'from', 'news', 'about', 'have', 'been', 'they', 'their', 'said', 'when', 'where', 'what', 'how', 'why']:
                key_concepts.append(word)
        
        # Take top 3-4 most meaningful concepts
        key_concepts = key_concepts[:4]
        
        # Create a visual prompt
        if key_concepts:
            visual_prompt = f"modern professional illustration featuring {' '.join(key_concepts)}, clean design, high quality, {domain} style"
        else:
            visual_prompt = f"modern professional illustration about {content_text[:50]}, clean design, high quality"
        
        # Add platform-specific enhancements
        if platform == 'linkedin':
            visual_prompt += ", business professional, corporate style"
        elif platform == 'instagram':
            visual_prompt += ", visually appealing, vibrant colors"
        elif platform == 'twitter':
            visual_prompt += ", clean, modern, shareable"
        
        return visual_prompt
    
    def generate_story_image(self, prompt: str) -> Optional[str]:
        """
        Generate a story/vertical format image.
        
        Args:
            prompt: Text description for the image
            
        Returns:
            URL of the generated vertical image
        """
        # Story format dimensions
        return self.generate_image(prompt, width=1080, height=1920)
    
    def list_stability_engines(self) -> list:
        """List available Stability AI engines."""
        try:
            if not self.stability_api_key:
                logger.warning("Stability AI API key not configured")
                return []
            
            url = "https://api.stability.ai/v1/engines/list"
            headers = {
                "Authorization": f"Bearer {self.stability_api_key}",
                "Accept": "application/json"
            }
            
            response = self.session.get(url, headers=headers, timeout=30)
            if response.status_code == 200:
                engines = response.json()
                
                # Handle different response formats
                if isinstance(engines, list):
                    # Direct list of engines
                    engine_names = [engine.get('name', 'Unknown') if isinstance(engine, dict) else str(engine) for engine in engines]
                elif isinstance(engines, dict) and 'engines' in engines:
                    # Nested engines object
                    engine_names = [engine.get('name', 'Unknown') for engine in engines['engines']]
                else:
                    # Try to extract engine names from any structure
                    engine_names = []
                    if isinstance(engines, dict):
                        for key, value in engines.items():
                            if key == 'engines' or 'engine' in key.lower():
                                if isinstance(value, list):
                                    engine_names = [engine.get('name', 'Unknown') if isinstance(engine, dict) else str(engine) for engine in value]
                                    break
                
                return engine_names
            else:
                logger.error(f"Failed to list engines: {response.status_code}")
                return []
                
        except Exception as e:
            logger.error(f"Error listing Stability AI engines: {str(e)}")
            return []
    
    def test_connection(self) -> bool:
        """
        Test if the Pollinations API is accessible.
        
        Returns:
            True if the API is accessible, False otherwise
        """
        try:
            test_prompt = "test image"
            test_url = f"{self.pollinations_base_url}/{urllib.parse.quote(test_prompt)}?width=100&height=100"
            
            response = self.session.head(test_url, timeout=5)
            
            # Pollinations returns various status codes, accept 200 and redirects
            if response.status_code in [200, 301, 302, 307, 308]:
                return True
            else:
                return False
                
        except Exception as e:
            logger.error(f"Pollinations API connection test failed: {str(e)}")
            return False
