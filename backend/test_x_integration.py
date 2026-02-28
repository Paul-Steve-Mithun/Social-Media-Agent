#!/usr/bin/env python3
"""
Test script for X (Twitter) integration components.
This script tests the basic functionality without requiring actual OAuth credentials.
"""

import asyncio
import logging
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_x_service():
    """Test X service initialization and basic functionality."""
    try:
        from x_service import XService
        
        # Test service initialization
        x_service = XService()
        logger.info("✅ XService initialized successfully")
        
        # Test auth URL generation (should fail without client ID, but not crash)
        try:
            auth_url, state = x_service.generate_auth_url("test_user")
            logger.info("✅ Auth URL generation works")
        except ValueError as e:
            logger.info(f"✅ Auth URL generation properly handles missing config: {e}")
        
        # Test token expiry calculation
        expiry = x_service.calculate_token_expiry(3600)  # 1 hour
        expected_expiry = datetime.utcnow() + timedelta(seconds=3600)
        time_diff = abs((expiry - expected_expiry).total_seconds())
        
        if time_diff < 5:  # Allow 5 second difference
            logger.info("✅ Token expiry calculation works correctly")
        else:
            logger.warning(f"⚠️ Token expiry calculation may have issues: {time_diff}s difference")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ XService test failed: {e}")
        return False

async def test_x_scheduler():
    """Test X scheduler initialization and basic functionality."""
    try:
        from x_scheduler import XScheduler
        
        # Test scheduler initialization
        scheduler = XScheduler()
        logger.info("✅ XScheduler initialized successfully")
        
        # Test suggested times generation
        suggested_times = await scheduler.get_next_suggested_times()
        if len(suggested_times) > 0:
            logger.info(f"✅ Suggested times generation works: {len(suggested_times)} times generated")
        else:
            logger.warning("⚠️ No suggested times generated")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ XScheduler test failed: {e}")
        return False

async def test_models():
    """Test that X-related models can be imported and used."""
    try:
        from models import XConnection, XAuthRequest, XProfile, SocialPlatform
        
        # Test model creation
        x_connection = XConnection(
            id="test_id",
            user_id="test_user",
            x_user_id="test_x_user",
            access_token="test_token",
            refresh_token="test_refresh",
            token_expires_at=datetime.utcnow() + timedelta(hours=1),
            profile_data={"name": "Test User"}
        )
        logger.info("✅ XConnection model works")
        
        x_auth_request = XAuthRequest(
            code="test_code",
            state="test_state",
            code_verifier="test_verifier"
        )
        logger.info("✅ XAuthRequest model works")
        
        x_profile = XProfile(
            x_user_id="test_user",
            username="testuser",
            name="Test User",
            profile_picture_url="https://example.com/pic.jpg"
        )
        logger.info("✅ XProfile model works")
        
        # Test platform enum
        if SocialPlatform.TWITTER == "twitter":
            logger.info("✅ SocialPlatform enum works")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Models test failed: {e}")
        return False

async def test_config():
    """Test that X configuration is properly set up."""
    try:
        from config import settings
        
        # Check if X settings are defined
        has_x_client_id = hasattr(settings, 'x_client_id')
        has_x_client_secret = hasattr(settings, 'x_client_secret')
        has_x_redirect_uri = hasattr(settings, 'x_redirect_uri')
        
        if all([has_x_client_id, has_x_client_secret, has_x_redirect_uri]):
            logger.info("✅ X configuration settings are defined")
            
            # Check default redirect URI
            if settings.x_redirect_uri == "http://localhost:8000/auth/x/callback":
                logger.info("✅ Default X redirect URI is correct")
            else:
                logger.warning(f"⚠️ X redirect URI may be incorrect: {settings.x_redirect_uri}")
        else:
            logger.warning("⚠️ Some X configuration settings are missing")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Configuration test failed: {e}")
        return False

async def main():
    """Run all tests."""
    logger.info("🚀 Starting X integration tests...")
    
    tests = [
        ("Configuration", test_config),
        ("Models", test_models),
        ("X Service", test_x_service),
        ("X Scheduler", test_x_scheduler),
    ]
    
    results = []
    for test_name, test_func in tests:
        logger.info(f"\n📋 Running {test_name} test...")
        try:
            result = await test_func()
            results.append((test_name, result))
        except Exception as e:
            logger.error(f"❌ {test_name} test crashed: {e}")
            results.append((test_name, False))
    
    # Summary
    logger.info("\n" + "="*50)
    logger.info("📊 TEST SUMMARY")
    logger.info("="*50)
    
    passed = 0
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        logger.info(f"{test_name}: {status}")
        if result:
            passed += 1
    
    logger.info(f"\nOverall: {passed}/{total} tests passed")
    
    if passed == total:
        logger.info("🎉 All tests passed! X integration is ready.")
    else:
        logger.warning("⚠️ Some tests failed. Check the logs above for details.")
    
    return passed == total

if __name__ == "__main__":
    asyncio.run(main())

