"""
Chat API endpoints for intelligent conversation and content generation.
"""
from fastapi import APIRouter, HTTPException, status, Depends, File, UploadFile, Form
from typing import List, Optional
from models import (
    ChatRequest, ChatResponse, ChatSession, ChatMessage, 
    User, ImageAnalysisRequest
)
from dependencies import get_current_active_user
from chat_service import IntelligentChatService
from image_analyzer import ImageAnalyzer
import logging
from models import MessageType
from crud import ChatCRUD
from config import settings

router = APIRouter(prefix="/chat", tags=["chat"])
chat_service = IntelligentChatService()

# Configure logging first
logger = logging.getLogger(__name__)

# Initialize image analyzer with error handling
try:
    image_analyzer = ImageAnalyzer()
except Exception as e:
    image_analyzer = None

@router.post("/message", response_model=ChatResponse)
async def send_chat_message(
    chat_request: ChatRequest,
    current_user: User = Depends(get_current_active_user)
):
    """Send a chat message and get AI response."""
    try:
        response = await chat_service.process_chat_message(chat_request, current_user.id)
        return response
        
    except Exception as e:
        # Log full exception for debugging
        logger.exception(f"/chat/message failed for user {getattr(current_user, 'id', 'unknown')}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process message: {str(e)}"
        )

@router.post("/message-public", response_model=ChatResponse)
async def send_chat_message_public(
    chat_request: ChatRequest
):
    """Send a chat message and get AI response (public endpoint for testing)."""
    try:
        # Use a test user ID for public access
        test_user_id = "test_user_public"
        response = await chat_service.process_chat_message(chat_request, test_user_id)
        return response
        
    except Exception as e:
        logger.error(f"Public chat message processing failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process message: {str(e)}"
        )

@router.post("/analyze-image")
async def analyze_image(
    image: UploadFile = File(...),
    user_prompt: str = Form(""),
    platform: str = Form("linkedin"),
    session_id: Optional[str] = Form(None),
    current_user: User = Depends(get_current_active_user)
):
    """Analyze an image using Gemini AI for social media content insights.
    If no valid session_id is provided, automatically create a new chat session and store messages.
    """
    try:
        # Check if image analyzer is available
        if not image_analyzer:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Image analysis service is not available. Please check your Gemini API configuration."
            )
        
        # Validate image file
        if not image.content_type.startswith('image/'):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File must be an image"
            )
        
        # Read image data
        image_data = await image.read()
        
        # Analyze image using Gemini
        analysis_result = await image_analyzer.analyze_image(
            image_data=image_data,
            user_prompt=user_prompt,
            template_message=f"Platform: {platform}"
        )
        
        if analysis_result.get("success"):
            # Ensure we have a valid session: create if missing/invalid
            effective_session_id = None
            try:
                # Accept only numeric session ids in SQL mode
                if session_id and (not hasattr(settings, 'use_sql') or not settings.use_sql or str(session_id).isdigit()):
                    effective_session_id = session_id
            except Exception:
                effective_session_id = None

            # Create session if needed
            if not effective_session_id:
                try:
                    session = await ChatCRUD.create_session(str(current_user.id))
                    effective_session_id = session.id
                except Exception:
                    effective_session_id = None

            ai_message = None
            # If we have a session, save the user prompt and AI analysis into chat
            if effective_session_id:
                try:
                    user_message_content = f"Analyze this image: {user_prompt if user_prompt else 'Analyze this image for social media content creation'}"
                    await ChatCRUD.add_message(
                        effective_session_id,
                        MessageType.USER,
                        user_message_content,
                        metadata={
                            "has_image": True,
                            "image_analysis_request": True,
                            "platform": platform,
                            "user_prompt": user_prompt
                        }
                    )
                    ai_message = await ChatCRUD.add_message(
                        effective_session_id,
                        MessageType.AI,
                        analysis_result.get("image_analysis", "Analysis completed successfully"),
                        metadata={
                            "message_type": "image_analysis",
                            "platform": platform,
                            "analysis_type": analysis_result.get("analysis_type"),
                            "model_used": analysis_result.get("model_used"),
                            "fallback_mode": analysis_result.get("fallback_mode", False)
                        }
                    )
                except Exception:
                    pass

            return {
                "success": True,
                "image_analysis": analysis_result.get("image_analysis", "Analysis completed successfully"),
                "platform": platform,
                "user_prompt": user_prompt,
                "session_id": effective_session_id or session_id,
                "message_id": ai_message.id if ai_message else None,
                "integrated_with_chat": bool(effective_session_id and ai_message)
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=analysis_result.get("error", "Image analysis failed")
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Image analysis failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Image analysis failed: {str(e)}"
        )

@router.post("/analyze-image-public")
async def analyze_image_public(
    image: UploadFile = File(...),
    user_prompt: str = Form(""),
    platform: str = Form("linkedin"),
    session_id: Optional[str] = Form(None)
):
    """Analyze an image using Gemini AI and integrate with chat system."""
    try:
        # Check if image analyzer is available
        if not image_analyzer:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Image analysis service is not available. Please check your Gemini API configuration."
            )
        

        
        # Validate image file
        if not image.content_type.startswith('image/'):

            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File must be an image"
            )
        
        # Read image data
        image_data = await image.read()

        
        # Analyze image using Gemini

        analysis_result = await image_analyzer.analyze_image(
            image_data=image_data,
            user_prompt=user_prompt,
            template_message=f"Platform: {platform}"
        )
        
        if analysis_result.get("success"):

            
            # If we have a session_id, integrate with chat system
            if session_id:
                try:
                    # Add user message about image analysis to chat
                    user_message_content = f"Analyze this image: {user_prompt if user_prompt else 'Analyze this image for social media content creation'}"
                    
                    # Add user message to session
                    user_message = await ChatCRUD.add_message(
                        session_id,
                        MessageType.USER,
                        user_message_content,
                        metadata={
                            "has_image": True,
                            "image_analysis_request": True,
                            "platform": platform,
                            "user_prompt": user_prompt
                        }
                    )
                    
                    # Add AI response with analysis to session
                    ai_message = await ChatCRUD.add_message(
                        session_id,
                        MessageType.AI,
                        analysis_result.get("image_analysis", "Analysis completed successfully"),
                        metadata={
                            "message_type": "image_analysis",
                            "platform": platform,
                            "analysis_type": analysis_result.get("analysis_type"),
                            "model_used": analysis_result.get("model_used"),
                            "fallback_mode": analysis_result.get("fallback_mode", False)
                        }
                    )
                    

                    
                except Exception as e:
                    # Continue without chat integration
                    pass
            
            return {
                "success": True,
                "image_analysis": analysis_result.get("image_analysis", "Analysis completed successfully"),
                "platform": platform,
                "user_prompt": user_prompt,
                "session_id": session_id,
                "message_id": ai_message.id if ('ai_message' in locals() and ai_message) else None,
                "integrated_with_chat": (session_id is not None) and ('ai_message' in locals()) and bool(ai_message)
            }
        else:
            logger.error(f"Public image analysis failed: {analysis_result.get('error', 'Unknown error')}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=analysis_result.get("error", "Image analysis failed")
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Public image analysis failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Image analysis failed: {str(e)}"
        )

@router.get("/sessions", response_model=List[ChatSession])
async def get_chat_sessions(
    current_user: User = Depends(get_current_active_user)
):
    """Get all chat sessions for the current user."""
    try:
        sessions = await chat_service.get_chat_sessions(current_user.id)
        return sessions
        
    except Exception as e:
        logger.error(f"Failed to get chat sessions: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get chat sessions: {str(e)}"
        )

@router.post("/sessions", response_model=ChatSession)
async def create_chat_session(
    current_user: User = Depends(get_current_active_user)
):
    """Create a new empty chat session for the current user."""
    try:
        session = await ChatCRUD.create_session(str(current_user.id))
        return session
    except Exception as e:
        logger.error(f"Failed to create chat session: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create chat session: {str(e)}"
        )

@router.get("/sessions/{session_id}/messages", response_model=List[ChatMessage])
async def get_session_messages(
    session_id: str,
    current_user: User = Depends(get_current_active_user)
):
    """Get all messages for a specific chat session."""
    try:
        messages = await chat_service.get_session_messages(session_id, current_user.id)
        return messages
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Failed to get session messages: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get session messages: {str(e)}"
        )

@router.delete("/sessions/{session_id}")
async def delete_chat_session(
    session_id: str,
    current_user: User = Depends(get_current_active_user)
):
    """Clear a chat session and immediately create a fresh one.

    Behavior:
    - Marks the specified session inactive (does not hard-delete messages)
    - Creates a new empty session for the user
    - Returns the new session_id so the client can switch context immediately
    """
    try:
        success = await chat_service.delete_session(session_id, current_user.id)
        if success:
            # Always create a new fresh session after clearing
            new_session = await ChatCRUD.create_session(str(current_user.id))
            return {"message": "Chat session cleared", "new_session_id": new_session.id}
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chat session not found"
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete chat session: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete chat session: {str(e)}"
        )

@router.post("/test")
async def test_chat_endpoint(
    current_user: User = Depends(get_current_active_user)
):
    """Test endpoint to verify chat functionality."""
    try:
        test_request = ChatRequest(message="Hello, test message")
        response = await chat_service.process_chat_message(test_request, current_user.id)
        return {
            "status": "success",
            "message": "Chat service is working",
            "test_response": response
        }
        
    except Exception as e:
        logger.error(f"Chat test failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Chat test failed: {str(e)}"
        )

@router.post("/public-test")
async def public_test_chat_endpoint():
    """Public test endpoint that doesn't require authentication."""
    try:
        # Create a test user ID for testing
        test_user_id = "test_user_public"
        test_request = ChatRequest(message="Hello, this is a public test message")
        
        response = await chat_service.process_chat_message(test_request, test_user_id)
        return {
            "status": "success",
            "message": "Public chat test successful",
            "test_response": response
        }
        
    except Exception as e:
        logger.error(f"Public chat test failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Public chat test failed: {str(e)}"
        )

@router.get("/test-image-analyzer")
async def test_image_analyzer():
    """Test endpoint to verify image analyzer is working."""
    try:
        # Test if ImageAnalyzer can be initialized
        test_analyzer = ImageAnalyzer()
        return {
            "status": "success",
            "message": "Image analyzer is working",
            "gemini_api_configured": True
        }
    except Exception as e:
        logger.error(f"Image analyzer test failed: {str(e)}")
        return {
            "status": "error",
            "message": "Image analyzer test failed",
            "error": str(e),
            "gemini_api_configured": False
        }
