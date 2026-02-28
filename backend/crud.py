from typing import List, Optional, TYPE_CHECKING
from bson import ObjectId
from datetime import datetime, timezone, timedelta
from database import get_database, get_sync_database
from models import User, UserCreate, ContentResponse, ContentUpdate, LinkedInConnection, LinkedInProfile, SocialConnectionStatus, SocialPlatform, ChatSession, ChatMessage, MessageType
from auth import get_password_hash, verify_password
import json
from config import settings
from sql_database import get_async_session
from sqlalchemy import select, update as sql_update, delete as sql_delete
import orm_models

if TYPE_CHECKING:
    from models import FacebookConnection  # noqa: F401

# IST timezone (GMT+5:30)
IST_TIMEZONE = timezone(timedelta(hours=5, minutes=30))

def get_ist_now():
    """Get current time in IST timezone."""
    return datetime.now(IST_TIMEZONE)

class UserCRUD:
    @staticmethod
    async def create_user(user: UserCreate) -> User:
        """Create a new user."""
        if settings.use_sql:
            Session = get_async_session()
            async with Session() as session:
                # Check if user exists
                result = await session.execute(
                    select(orm_models.UserORM).where(orm_models.UserORM.email == user.email)
                )
                existing = result.scalar_one_or_none()
                if existing:
                    raise ValueError("User with this email already exists")

                hashed_password = get_password_hash(user.password)
                new_user = orm_models.UserORM(
                    email=user.email,
                    name=user.name,
                    profile_picture=user.profile_picture,
                    password=hashed_password,
                    is_active=True,
                )
                session.add(new_user)
                await session.commit()
                await session.refresh(new_user)
                return User(
                    id=str(new_user.id),
                    email=new_user.email,
                    name=new_user.name,
                    profile_picture=new_user.profile_picture,
                    is_active=new_user.is_active,
                    created_at=new_user.created_at,
                    updated_at=new_user.updated_at,
                )
        else:
            db = get_database()
            
            # Check if user already exists
            existing_user = await db.users.find_one({"email": user.email})
            if existing_user:
                raise ValueError("User with this email already exists")
            
            # Hash password
            hashed_password = get_password_hash(user.password)
            
            # Create user document
            user_doc = {
                "email": user.email,
                "name": user.name,
                "profile_picture": user.profile_picture,
                "password": hashed_password,
                "created_at": get_ist_now(),
                "updated_at": get_ist_now(),
                "is_active": True
            }
            
            result = await db.users.insert_one(user_doc)
            user_doc["id"] = str(result.inserted_id)
            
            return User(**user_doc)
    
    @staticmethod
    async def get_user_by_email(email: str) -> Optional[User]:
        """Get user by email."""
        if settings.use_sql:
            Session = get_async_session()
            async with Session() as session:
                result = await session.execute(
                    select(orm_models.UserORM).where(orm_models.UserORM.email == email)
                )
                row = result.scalar_one_or_none()
                if not row:
                    return None
                return User(
                    id=str(row.id),
                    email=row.email,
                    name=row.name,
                    profile_picture=row.profile_picture,
                    is_active=row.is_active,
                    created_at=row.created_at,
                    updated_at=row.updated_at,
                )
        else:
            db = get_database()
            user_doc = await db.users.find_one({"email": email})
            if user_doc:
                user_doc["id"] = str(user_doc["_id"])
                return User(**user_doc)
            return None
    
    @staticmethod
    async def authenticate_user(email: str, password: str) -> Optional[User]:
        """Authenticate user with email and password."""
        if settings.use_sql:
            Session = get_async_session()
            async with Session() as session:
                result = await session.execute(
                    select(orm_models.UserORM).where(orm_models.UserORM.email == email)
                )
                row = result.scalar_one_or_none()
                if not row:
                    return None
                if not verify_password(password, row.password):
                    return None
                return User(
                    id=str(row.id),
                    email=row.email,
                    name=row.name,
                    profile_picture=row.profile_picture,
                    is_active=row.is_active,
                    created_at=row.created_at,
                    updated_at=row.updated_at,
                )
        else:
            user = await UserCRUD.get_user_by_email(email)
            if not user:
                return None
            
            # Get the full user document with password
            db = get_database()
            user_doc = await db.users.find_one({"_id": ObjectId(user.id)})
            
            if not verify_password(password, user_doc["password"]):
                return None
            
            return user
    
    @staticmethod
    async def get_user_by_id(user_id: str) -> Optional[User]:
        """Get user by ID."""
        if settings.use_sql:
            try:
                uid = int(user_id)
            except ValueError:
                return None
            Session = get_async_session()
            async with Session() as session:
                # In SQL mode, user lookup is handled by the global users service.
                raise NotImplementedError("User lookup is managed by the global users service")
        else:
            db = get_database()
            user_doc = await db.users.find_one({"_id": ObjectId(user_id)})
            if user_doc:
                user_doc["id"] = str(user_doc["_id"])
                return User(**user_doc)
            return None

class ContentCRUD:
    @staticmethod
    async def create_content(content_data: dict, user_id: str) -> ContentResponse:
        """Create new content."""
        if settings.use_sql:
            Session = get_async_session()
            async with Session() as session:
                # user_id now references global users.id (INT)
                new_row = orm_models.ContentORM(
                    user_id=int(user_id),
                    prompt=content_data["prompt"],
                    platform=content_data["platform"],
                    domain=content_data["domain"],
                    content_text=content_data["content_text"],
                    hashtags=content_data["hashtags"],
                    image_url=content_data.get("image_url"),
                )
                session.add(new_row)
                await session.commit()
                await session.refresh(new_row)
                return ContentResponse(
                    id=str(new_row.id),
                    user_id=str(new_row.user_id),
                    prompt=new_row.prompt,
                    platform=SocialPlatform(new_row.platform),
                    domain=new_row.domain,
                    content_text=new_row.content_text,
                    hashtags=new_row.hashtags or [],
                    image_url=new_row.image_url,
                    created_at=new_row.created_at,
                    updated_at=new_row.updated_at,
                )
        else:
            db = get_database()
            
            content_doc = {
                "user_id": user_id,
                "prompt": content_data["prompt"],
                "platform": content_data["platform"],
                "domain": content_data["domain"],
                "content_text": content_data["content_text"],
                "hashtags": content_data["hashtags"],
                "image_url": content_data.get("image_url"),
                "created_at": get_ist_now(),
                "updated_at": get_ist_now()
            }
            
            result = await db.content.insert_one(content_doc)
            content_doc["id"] = str(result.inserted_id)
            
            return ContentResponse(**content_doc)
    
    @staticmethod
    async def get_content_by_id(content_id: str) -> Optional[ContentResponse]:
        """Get content by ID."""
        if settings.use_sql:
            Session = get_async_session()
            async with Session() as session:
                try:
                    row_id = int(content_id)
                except ValueError:
                    return None
                result = await session.execute(
                    select(orm_models.ContentORM).where(orm_models.ContentORM.id == row_id)
                )
                row = result.scalar_one_or_none()
                if not row:
                    return None
                return ContentResponse(
                    id=str(row.id),
                    user_id=str(row.user_id),
                    prompt=row.prompt,
                    platform=SocialPlatform(row.platform),
                    domain=row.domain,
                    content_text=row.content_text,
                    hashtags=row.hashtags or [],
                    image_url=row.image_url,
                    created_at=row.created_at,
                    updated_at=row.updated_at,
                )
        else:
            db = get_database()
            content_doc = await db.content.find_one({"_id": ObjectId(content_id)})
            if content_doc:
                try:
                    # Ensure the document has the required fields
                    content_doc["id"] = str(content_doc["_id"]) 
                    
                    # Log the document structure for debugging
                    import logging
                    logger = logging.getLogger(__name__)
                    logger.info(f"ContentCRUD: Raw MongoDB document: {content_doc}")
                    
                    # Create Pydantic model with validation
                    content_response = ContentResponse(**content_doc)
                    logger.info(f"ContentCRUD: Successfully created ContentResponse: {content_response}")
                    return content_response
                except Exception as e:
                    import logging
                    logger = logging.getLogger(__name__)
                    logger.error(f"ContentCRUD: Error creating ContentResponse from document: {e}")
                    logger.error(f"ContentCRUD: Document keys: {list(content_doc.keys())}")
                    logger.error(f"ContentCRUD: Document content: {content_doc}")
                    raise
            return None
    
    @staticmethod
    async def get_user_content(user_id: str, limit: int = 50) -> List[ContentResponse]:
        """Get all content for a user."""
        if settings.use_sql:
            Session = get_async_session()
            async with Session() as session:
                result = await session.execute(
                    select(orm_models.ContentORM)
                    .where(orm_models.ContentORM.user_id == int(user_id))
                    .order_by(orm_models.ContentORM.created_at.desc())
                    .limit(limit)
                )
                rows = result.scalars().all()
                return [
                    ContentResponse(
                        id=str(row.id),
                        user_id=str(row.user_id),
                        prompt=row.prompt,
                        platform=SocialPlatform(row.platform),
                        domain=row.domain,
                        content_text=row.content_text,
                        hashtags=row.hashtags or [],
                        image_url=row.image_url,
                        created_at=row.created_at,
                        updated_at=row.updated_at,
                    )
                    for row in rows
                ]
        else:
            db = get_database()
            cursor = db.content.find({"user_id": user_id}).sort("created_at", -1).limit(limit)
            
            content_list = []
            async for content_doc in cursor:
                content_doc["id"] = str(content_doc["_id"])
                content_list.append(ContentResponse(**content_doc))
            
            return content_list
    
    @staticmethod
    async def update_content(content_id: str, update_data: ContentUpdate) -> Optional[ContentResponse]:
        """Update content."""
        if settings.use_sql:
            Session = get_async_session()
            async with Session() as session:
                try:
                    row_id = int(content_id)
                except ValueError:
                    return None
                result = await session.execute(
                    select(orm_models.ContentORM).where(orm_models.ContentORM.id == row_id)
                )
                row = result.scalar_one_or_none()
                if not row:
                    return None
                if update_data.content_text is not None:
                    row.content_text = update_data.content_text
                if update_data.hashtags is not None:
                    row.hashtags = update_data.hashtags
                if update_data.image_url is not None:
                    row.image_url = update_data.image_url
                await session.commit()
                await session.refresh(row)
                return ContentResponse(
                    id=str(row.id),
                    user_id=str(row.user_id),
                    prompt=row.prompt,
                    platform=SocialPlatform(row.platform),
                    domain=row.domain,
                    content_text=row.content_text,
                    hashtags=row.hashtags or [],
                    image_url=row.image_url,
                    created_at=row.created_at,
                    updated_at=row.updated_at,
                )
        else:
            db = get_database()
            
            update_fields = {}
            if update_data.content_text is not None:
                update_fields["content_text"] = update_data.content_text
            if update_data.hashtags is not None:
                update_fields["hashtags"] = update_data.hashtags
            if update_data.image_url is not None:
                update_fields["image_url"] = update_data.image_url
            
            if not update_fields:
                return None
            
            update_fields["updated_at"] = get_ist_now()
            
            result = await db.content.update_one(
                {"_id": ObjectId(content_id)},
                {"$set": update_fields}
            )
            
            if result.modified_count:
                return await ContentCRUD.get_content_by_id(content_id)
            return None
    
    @staticmethod
    async def delete_content(content_id: str, user_id: str) -> bool:
        """Delete content (only by owner)."""
        if settings.use_sql:
            Session = get_async_session()
            async with Session() as session:
                try:
                    row_id = int(content_id)
                except ValueError:
                    return False
                result = await session.execute(
                    select(orm_models.ContentORM).where(
                        orm_models.ContentORM.id == row_id,
                        orm_models.ContentORM.user_id == int(user_id),
                    )
                )
                row = result.scalar_one_or_none()
                if not row:
                    return False
                await session.delete(row)
                await session.commit()
                return True
        else:
            db = get_database()
            result = await db.content.delete_one({
                "_id": ObjectId(content_id),
                "user_id": user_id
            })
            return result.deleted_count > 0

class LinkedInCRUD:
    @staticmethod
    async def create_connection(user_id: str, linkedin_user_id: str, access_token: str, token_expires_at: datetime, profile_data: dict) -> LinkedInConnection:
        """Create a new LinkedIn connection."""
        if settings.use_sql:
            Session = get_async_session()
            async with Session() as session:
                # Deactivate existing active connections
                result = await session.execute(
                    select(orm_models.LinkedInConnectionORM).where(orm_models.LinkedInConnectionORM.user_id == int(user_id))
                )
                rows = result.scalars().all()
                for r in rows:
                    if r.is_active:
                        r.is_active = False
                new_row = orm_models.LinkedInConnectionORM(
                    user_id=int(user_id),
                    linkedin_user_id=linkedin_user_id,
                    access_token=access_token,
                    token_expires_at=token_expires_at,
                    profile_data=profile_data,
                    is_active=True,
                )
                session.add(new_row)
                await session.commit()
                await session.refresh(new_row)
                return LinkedInConnection(
                    id=str(new_row.id),
                    user_id=str(new_row.user_id),
                    linkedin_user_id=new_row.linkedin_user_id,
                    access_token=new_row.access_token,
                    token_expires_at=new_row.token_expires_at,
                    profile_data=new_row.profile_data,
                    is_active=new_row.is_active,
                    created_at=new_row.created_at,
                    updated_at=new_row.updated_at,
                )
        else:
            db = get_database()
            
            # Deactivate any existing connections for this user
            await db.linkedin_connections.update_many(
                {"user_id": user_id},
                {"$set": {"is_active": False, "updated_at": get_ist_now()}}
            )
            
            connection_doc = {
                "user_id": user_id,
                "linkedin_user_id": linkedin_user_id,
                "access_token": access_token,
                "token_expires_at": token_expires_at,
                "profile_data": profile_data,
                "is_active": True,
                "created_at": get_ist_now(),
                "updated_at": get_ist_now()
            }
            
            result = await db.linkedin_connections.insert_one(connection_doc)
            connection_doc["id"] = str(result.inserted_id)
            
            return LinkedInConnection(**connection_doc)
    
    @staticmethod
    async def get_user_connection(user_id: str) -> Optional[LinkedInConnection]:
        """Get active LinkedIn connection for a user."""
        if settings.use_sql:
            Session = get_async_session()
            async with Session() as session:
                result = await session.execute(
                    select(orm_models.LinkedInConnectionORM).where(
                        orm_models.LinkedInConnectionORM.user_id == int(user_id),
                        orm_models.LinkedInConnectionORM.is_active == True,
                    )
                )
                row = result.scalar_one_or_none()
                if not row:
                    return None
                # validate token expiry (compare in UTC to avoid naive/aware mismatch)
                if row.token_expires_at:
                    now_utc = datetime.now(timezone.utc)
                    expires_utc = (
                        row.token_expires_at.astimezone(timezone.utc)
                        if row.token_expires_at.tzinfo else row.token_expires_at.replace(tzinfo=timezone.utc)
                    )
                    if expires_utc <= now_utc:
                        row.is_active = False
                        await session.commit()
                        return None
                return LinkedInConnection(
                    id=str(row.id),
                    user_id=str(row.user_id),
                    linkedin_user_id=row.linkedin_user_id,
                    access_token=row.access_token,
                    token_expires_at=row.token_expires_at,
                    profile_data=row.profile_data,
                    is_active=row.is_active,
                    created_at=row.created_at,
                    updated_at=row.updated_at,
                )
        else:
            db = get_database()
            connection_doc = await db.linkedin_connections.find_one({
                "user_id": user_id,
                "is_active": True,
                "token_expires_at": {"$gt": get_ist_now()}
            })
            
            if connection_doc:
                connection_doc["id"] = str(connection_doc["_id"])
                return LinkedInConnection(**connection_doc)
            return None
    
    @staticmethod
    async def update_connection_token(connection_id: str, access_token: str, token_expires_at: datetime) -> Optional[LinkedInConnection]:
        """Update LinkedIn connection token."""
        if settings.use_sql:
            try:
                cid = int(connection_id)
            except ValueError:
                return None
            Session = get_async_session()
            async with Session() as session:
                result = await session.execute(
                    select(orm_models.LinkedInConnectionORM).where(orm_models.LinkedInConnectionORM.id == cid)
                )
                row = result.scalar_one_or_none()
                if not row:
                    return None
                row.access_token = access_token
                row.token_expires_at = token_expires_at
                await session.commit()
                await session.refresh(row)
                return LinkedInConnection(
                    id=str(row.id),
                    user_id=str(row.user_id),
                    linkedin_user_id=row.linkedin_user_id,
                    access_token=row.access_token,
                    token_expires_at=row.token_expires_at,
                    profile_data=row.profile_data,
                    is_active=row.is_active,
                    created_at=row.created_at,
                    updated_at=row.updated_at,
                )
        else:
            db = get_database()
            
            result = await db.linkedin_connections.update_one(
                {"_id": ObjectId(connection_id)},
                {
                    "$set": {
                        "access_token": access_token,
                        "token_expires_at": token_expires_at,
                        "updated_at": get_ist_now()
                    }
                }
            )
            
            if result.modified_count:
                return await LinkedInCRUD.get_connection_by_id(connection_id)
            return None
    
    @staticmethod
    async def get_connection_by_id(connection_id: str) -> Optional[LinkedInConnection]:
        """Get LinkedIn connection by ID."""
        if settings.use_sql:
            try:
                cid = int(connection_id)
            except ValueError:
                return None
            Session = get_async_session()
            async with Session() as session:
                result = await session.execute(
                    select(orm_models.LinkedInConnectionORM).where(orm_models.LinkedInConnectionORM.id == cid)
                )
                row = result.scalar_one_or_none()
                if not row:
                    return None
                return LinkedInConnection(
                    id=str(row.id),
                    user_id=row.user_id,
                    linkedin_user_id=row.linkedin_user_id,
                    access_token=row.access_token,
                    token_expires_at=row.token_expires_at,
                    profile_data=row.profile_data,
                    is_active=row.is_active,
                    created_at=row.created_at,
                    updated_at=row.updated_at,
                )
        else:
            db = get_database()
            connection_doc = await db.linkedin_connections.find_one({"_id": ObjectId(connection_id)})
            
            if connection_doc:
                connection_doc["id"] = str(connection_doc["_id"])
                return LinkedInConnection(**connection_doc)
            return None
    
    @staticmethod
    async def disconnect_user(user_id: str) -> bool:
        """Disconnect LinkedIn for a user."""
        if settings.use_sql:
            Session = get_async_session()
            async with Session() as session:
                result = await session.execute(
                    select(orm_models.LinkedInConnectionORM).where(orm_models.LinkedInConnectionORM.user_id == int(user_id))
                )
                rows = result.scalars().all()
                updated = 0
                for r in rows:
                    if r.is_active:
                        r.is_active = False
                        updated += 1
                await session.commit()
                return updated > 0
        else:
            db = get_database()
            result = await db.linkedin_connections.update_many(
                {"user_id": user_id},
                {"$set": {"is_active": False, "updated_at": get_ist_now()}}
            )
            return result.modified_count > 0
    
    @staticmethod
    async def get_user_social_connections(user_id: str) -> List[SocialConnectionStatus]:
        """Get all social media connections for a user."""
        connections = []
        
        try:
            # Check LinkedIn connection
            linkedin_connection = await LinkedInCRUD.get_user_connection(user_id)
            
            linkedin_status = SocialConnectionStatus(
                platform=SocialPlatform.LINKEDIN,
                is_connected=linkedin_connection is not None,
                profile_info=linkedin_connection.profile_data if linkedin_connection else None,
                connected_at=linkedin_connection.created_at if linkedin_connection else None,
                id=linkedin_connection.id if linkedin_connection else None
            )
            connections.append(linkedin_status)
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Error getting LinkedIn connection for user {user_id}: {e}")
            # Add a default LinkedIn status
            connections.append(SocialConnectionStatus(
                platform=SocialPlatform.LINKEDIN,
                is_connected=False,
                profile_info=None,
                connected_at=None
            ))
        
        # Check X connection
        try:
            x_connection = await LinkedInCRUD.get_x_connection(user_id)
            
            x_status = SocialConnectionStatus(
                platform=SocialPlatform.TWITTER,
                is_connected=x_connection is not None,
                profile_info=x_connection.get("profile_data") if x_connection else None,
                connected_at=x_connection.get("created_at") if x_connection else None,
                id=x_connection.get("id") if x_connection else None
            )
            connections.append(x_status)
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Error getting X connection for user {user_id}: {e}")
            # Add a default X status
            connections.append(SocialConnectionStatus(
                platform=SocialPlatform.TWITTER,
                is_connected=False,
                profile_info=None,
                connected_at=None
            ))
        
        # Check Facebook connection
        try:
            facebook_connection = await FacebookCRUD.get_user_connection(user_id)
            
            facebook_status = SocialConnectionStatus(
                platform=SocialPlatform.FACEBOOK,
                is_connected=facebook_connection is not None,
                profile_info=facebook_connection.profile_data if facebook_connection else None,
                connected_at=facebook_connection.created_at if facebook_connection else None,
                id=facebook_connection.id if facebook_connection else None
            )
            connections.append(facebook_status)
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Error getting Facebook connection for user {user_id}: {e}")
            # Add a default Facebook status
            connections.append(SocialConnectionStatus(
                platform=SocialPlatform.FACEBOOK,
                is_connected=False,
                profile_info=None,
                connected_at=None
            ))
        
        # Add other platforms as they are implemented
        for platform in [SocialPlatform.INSTAGRAM]:
            connections.append(SocialConnectionStatus(
                platform=platform,
                is_connected=False,
                profile_info=None,
                connected_at=None
            ))
        
        return connections
    
    @staticmethod
    async def get_x_connection(user_id: str):
        """Get active X connection for a user."""
        if settings.use_sql:
            Session = get_async_session()
            async with Session() as session:
                result = await session.execute(
                    select(orm_models.XConnectionORM).where(
                        orm_models.XConnectionORM.user_id == int(user_id),
                        orm_models.XConnectionORM.is_active == True,
                    )
                )
                row = result.scalar_one_or_none()
                if not row:
                    return None
                if row.token_expires_at:
                    now_utc = datetime.now(timezone.utc)
                    expires_utc = (
                        row.token_expires_at.astimezone(timezone.utc)
                        if row.token_expires_at.tzinfo else row.token_expires_at.replace(tzinfo=timezone.utc)
                    )
                    if expires_utc <= now_utc:
                        row.is_active = False
                        await session.commit()
                        return None
                return {
                    "id": str(row.id),
                    "user_id": row.user_id,
                    "x_user_id": row.x_user_id,
                    "access_token": row.access_token,
                    "refresh_token": row.refresh_token,
                    "token_expires_at": row.token_expires_at,
                    "profile_data": row.profile_data,
                    "is_active": row.is_active,
                    "created_at": row.created_at,
                    "updated_at": row.updated_at,
                }
        else:
            db = get_database()
            connection_doc = await db.x_connections.find_one({
                "user_id": user_id,
                "is_active": True
            })
            
            if connection_doc:
                # Check if token is expired
                if connection_doc.get("token_expires_at"):
                    if connection_doc["token_expires_at"] <= datetime.utcnow():
                        # Token expired, mark as inactive
                        await db.x_connections.update_one(
                            {"_id": connection_doc["_id"]},
                            {"$set": {"is_active": False}}
                        )
                        return None
                
                connection_doc["id"] = str(connection_doc["_id"])
                return connection_doc
            return None

class FacebookCRUD:
    @staticmethod
    async def create_connection(user_id: str, facebook_user_id: str, access_token: str, token_expires_at: datetime, profile_data: dict) -> 'FacebookConnection':
        """Create a new Facebook connection."""
        from models import FacebookConnection
        if settings.use_sql:
            Session = get_async_session()
            async with Session() as session:
                # Deactivate any existing
                result = await session.execute(
                    select(orm_models.FacebookConnectionORM).where(orm_models.FacebookConnectionORM.user_id == int(user_id))
                )
                rows = result.scalars().all()
                for r in rows:
                    if r.is_active:
                        r.is_active = False
                new_row = orm_models.FacebookConnectionORM(
                    user_id=int(user_id),
                    facebook_user_id=facebook_user_id,
                    access_token=access_token,
                    token_expires_at=token_expires_at,
                    profile_data=profile_data,
                    is_active=True,
                )
                session.add(new_row)
                await session.commit()
                await session.refresh(new_row)
                return FacebookConnection(
                    id=str(new_row.id),
                    user_id=str(new_row.user_id),
                    facebook_user_id=new_row.facebook_user_id,
                    access_token=new_row.access_token,
                    token_expires_at=new_row.token_expires_at,
                    profile_data=new_row.profile_data,
                    is_active=new_row.is_active,
                    created_at=new_row.created_at,
                    updated_at=new_row.updated_at,
                )
        else:
            db = get_database()
            
            # Deactivate any existing connections for this user
            await db.facebook_connections.update_many(
                {"user_id": user_id},
                {"$set": {"is_active": False, "updated_at": get_ist_now()}}
            )
            
            connection_doc = {
                "user_id": user_id,
                "facebook_user_id": facebook_user_id,
                "access_token": access_token,
                "token_expires_at": token_expires_at,
                "profile_data": profile_data,
                "is_active": True,
                "created_at": get_ist_now(),
                "updated_at": get_ist_now()
            }
            
            result = await db.facebook_connections.insert_one(connection_doc)
            connection_doc["id"] = str(result.inserted_id)
            
            return FacebookConnection(**connection_doc)
    
    @staticmethod
    async def get_user_connection(user_id: str) -> Optional['FacebookConnection']:
        """Get active Facebook connection for a user."""
        from models import FacebookConnection
        if settings.use_sql:
            Session = get_async_session()
            async with Session() as session:
                result = await session.execute(
                    select(orm_models.FacebookConnectionORM).where(
                        orm_models.FacebookConnectionORM.user_id == int(user_id),
                        orm_models.FacebookConnectionORM.is_active == True,
                    )
                )
                row = result.scalar_one_or_none()
                if not row:
                    return None
                if row.token_expires_at:
                    now_utc = datetime.now(timezone.utc)
                    expires_utc = (
                        row.token_expires_at.astimezone(timezone.utc)
                        if row.token_expires_at.tzinfo else row.token_expires_at.replace(tzinfo=timezone.utc)
                    )
                    if expires_utc <= now_utc:
                        row.is_active = False
                        await session.commit()
                        return None
                return FacebookConnection(
                    id=str(row.id),
                    user_id=str(row.user_id),
                    facebook_user_id=row.facebook_user_id,
                    access_token=row.access_token,
                    token_expires_at=row.token_expires_at,
                    profile_data=row.profile_data,
                    is_active=row.is_active,
                    created_at=row.created_at,
                    updated_at=row.updated_at,
                )
        else:
            db = get_database()
            connection_doc = await db.facebook_connections.find_one({
                "user_id": user_id,
                "is_active": True,
                "token_expires_at": {"$gt": get_ist_now()}
            })
            
            if connection_doc:
                connection_doc["id"] = str(connection_doc["_id"])
                return FacebookConnection(**connection_doc)
            return None
    
    @staticmethod
    async def update_connection_token(connection_id: str, access_token: str, token_expires_at: datetime) -> Optional['FacebookConnection']:
        """Update Facebook connection token."""
        from models import FacebookConnection
        if settings.use_sql:
            try:
                cid = int(connection_id)
            except ValueError:
                return None
            Session = get_async_session()
            async with Session() as session:
                result = await session.execute(
                    select(orm_models.FacebookConnectionORM).where(orm_models.FacebookConnectionORM.id == cid)
                )
                row = result.scalar_one_or_none()
                if not row:
                    return None
                row.access_token = access_token
                row.token_expires_at = token_expires_at
                await session.commit()
                await session.refresh(row)
                return FacebookConnection(
                    id=str(row.id),
                    user_id=str(row.user_id),
                    facebook_user_id=row.facebook_user_id,
                    access_token=row.access_token,
                    token_expires_at=row.token_expires_at,
                    profile_data=row.profile_data,
                    is_active=row.is_active,
                    created_at=row.created_at,
                    updated_at=row.updated_at,
                )
        else:
            db = get_database()
            
            result = await db.facebook_connections.update_one(
                {"_id": ObjectId(connection_id)},
                {
                    "$set": {
                        "access_token": access_token,
                        "token_expires_at": token_expires_at,
                        "updated_at": get_ist_now()
                    }
                }
            )
            
            if result.modified_count:
                return await FacebookCRUD.get_connection_by_id(connection_id)
            return None
    
    @staticmethod
    async def get_connection_by_id(connection_id: str) -> Optional['FacebookConnection']:
        """Get Facebook connection by ID."""
        from models import FacebookConnection
        if settings.use_sql:
            try:
                cid = int(connection_id)
            except ValueError:
                return None
            Session = get_async_session()
            async with Session() as session:
                result = await session.execute(
                    select(orm_models.FacebookConnectionORM).where(orm_models.FacebookConnectionORM.id == cid)
                )
                row = result.scalar_one_or_none()
                if not row:
                    return None
                return FacebookConnection(
                    id=str(row.id),
                    user_id=row.user_id,
                    facebook_user_id=row.facebook_user_id,
                    access_token=row.access_token,
                    token_expires_at=row.token_expires_at,
                    profile_data=row.profile_data,
                    is_active=row.is_active,
                    created_at=row.created_at,
                    updated_at=row.updated_at,
                )
        else:
            db = get_database()
            connection_doc = await db.facebook_connections.find_one({"_id": ObjectId(connection_id)})
            
            if connection_doc:
                connection_doc["id"] = str(connection_doc["_id"])
                return FacebookConnection(**connection_doc)
            return None
    
    @staticmethod
    async def disconnect_user(user_id: str) -> bool:
        """Disconnect Facebook for a user."""
        if settings.use_sql:
            Session = get_async_session()
            async with Session() as session:
                result = await session.execute(
                    select(orm_models.FacebookConnectionORM).where(orm_models.FacebookConnectionORM.user_id == int(user_id))
                )
                rows = result.scalars().all()
                updated = 0
                for r in rows:
                    if r.is_active:
                        r.is_active = False
                        updated += 1
                await session.commit()
                return updated > 0
        else:
            db = get_database()
            result = await db.facebook_connections.update_many(
                {"user_id": user_id},
                {"$set": {"is_active": False, "updated_at": get_ist_now()}}
            )
            return result.modified_count > 0

class ScheduledPostCRUD:
    @staticmethod
    def _as_aware_utc(dt):
        """Ensure datetime is timezone-aware UTC for consistent JSON serialization."""
        if dt is None:
            return None
        if getattr(dt, "tzinfo", None) is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    @staticmethod
    def _normalize_status(value):
        """Normalize status to canonical lowercase string.
        Accepts values like 'published', 'PUBLISHED', 'ScheduleStatus.PUBLISHED',
        or 'schedulestatus.published'. Defaults to 'pending' when unknown.
        """
        from models import ScheduleStatus
        if isinstance(value, ScheduleStatus):
            return value.value
        if isinstance(value, str):
            v = value.strip()
            # Case-insensitive handling of enum repr prefixes
            lower_v = v.lower()
            if "schedulestatus." in lower_v:
                lower_v = lower_v.split(".", 1)[1]
            # Also tolerate a generic 'status.PUBLISHED' style
            elif "status." in lower_v:
                lower_v = lower_v.split(".", 1)[1]
            # map enum member names to values
            names_to_values = {
                "pending": "pending",
                "processing": "processing",
                "published": "published",
                "failed": "failed",
                "cancelled": "cancelled",
            }
            return names_to_values.get(lower_v, "pending")
        return "pending"
    @staticmethod
    async def create_scheduled_post(scheduled_post_data: dict):
        """Create a new scheduled post."""
        from models import ScheduledPost, SocialPlatform, ScheduleStatus
        if settings.use_sql:
            # Ensure required fields present; hydrate from content if missing
            content_id_str = str(scheduled_post_data.get("content_id"))
            try:
                content_id_int = int(content_id_str)
            except (TypeError, ValueError):
                # For safety, fallback to 0; but try to fetch by given string id in Mongo mode
                content_id_int = 0

            platform_value = scheduled_post_data.get("platform")
            if hasattr(platform_value, "value"):
                platform_value = platform_value.value

            content_text = scheduled_post_data.get("content_text")
            hashtags = scheduled_post_data.get("hashtags")
            image_url = scheduled_post_data.get("image_url")

            if content_text is None or hashtags is None:
                # Fetch content (works in both SQL and Mongo modes of ContentCRUD)
                content = await ContentCRUD.get_content_by_id(content_id_str)
                if content is not None:
                    if content_text is None:
                        content_text = content.content_text
                    if hashtags is None:
                        hashtags = content.hashtags or []
                    if image_url is None:
                        image_url = content.image_url
                else:
                    # Fallback defaults to avoid NOT NULL violations
                    content_text = content_text or ""
                    hashtags = hashtags or []

            from datetime import timezone
            # Normalize scheduled_time to UTC for storage/comparison
            scheduled_time_raw = scheduled_post_data.get("scheduled_time")
            if scheduled_time_raw is not None:
                if getattr(scheduled_time_raw, "tzinfo", None) is None:
                    # Treat naive as IST as per app convention, then convert to UTC
                    try:
                        import pytz
                        ist = pytz.timezone("Asia/Kolkata")
                        scheduled_time_raw = ist.localize(scheduled_time_raw)
                    except Exception:
                        pass
                scheduled_time_utc = scheduled_time_raw.astimezone(timezone.utc)
            else:
                scheduled_time_utc = None

            Session = get_async_session()
            async with Session() as session:
                new_row = orm_models.ScheduledPostORM(
                    content_id=content_id_int,
                    user_id=int(scheduled_post_data.get("user_id")),
                    platform=str(platform_value),
                    scheduled_time=scheduled_time_utc,
                    status=(
                        scheduled_post_data.get("status") if isinstance(scheduled_post_data.get("status"), str)
                        else (scheduled_post_data.get("status").value if scheduled_post_data.get("status") else ScheduleStatus.PENDING.value)
                    ),
                    linkedin_access_token=scheduled_post_data.get("linkedin_access_token"),
                    linkedin_user_id=scheduled_post_data.get("linkedin_user_id"),
                    content_text=content_text,
                    hashtags=hashtags,
                    image_url=image_url,
                )
                session.add(new_row)
                await session.commit()
                await session.refresh(new_row)
                return ScheduledPost(
                    id=str(new_row.id),
                    content_id=str(new_row.content_id),
                    user_id=new_row.user_id,
                    platform=SocialPlatform(new_row.platform),
                    scheduled_time=new_row.scheduled_time,
                    status=ScheduleStatus(new_row.status),
                    linkedin_access_token=new_row.linkedin_access_token,
                    linkedin_user_id=new_row.linkedin_user_id,
                    content_text=new_row.content_text,
                    hashtags=new_row.hashtags or [],
                    image_url=new_row.image_url,
                    created_at=new_row.created_at,
                    updated_at=new_row.updated_at,
                    published_at=new_row.published_at,
                    retry_count=new_row.retry_count,
                    error_message=new_row.error_message,
                    post_url=new_row.post_url,
                )
        else:
            from models import ScheduledPost
            db = get_database()
            
            result = await db.scheduled_posts.insert_one(scheduled_post_data)
            scheduled_post_data["id"] = str(result.inserted_id)
            
            return ScheduledPost(**scheduled_post_data)
    
    @staticmethod
    async def get_scheduled_post_by_id(scheduled_post_id: str):
        """Get scheduled post by ID."""
        from models import ScheduledPost, SocialPlatform, ScheduleStatus
        if settings.use_sql:
            try:
                pid = int(scheduled_post_id)
            except ValueError:
                return None
            Session = get_async_session()
            async with Session() as session:
                result = await session.execute(
                    select(orm_models.ScheduledPostORM).where(orm_models.ScheduledPostORM.id == pid)
                )
                row = result.scalar_one_or_none()
                if not row:
                    return None
                return ScheduledPost(
                    id=str(row.id),
                    content_id=str(row.content_id),
                    user_id=row.user_id,
                    platform=SocialPlatform(row.platform),
                    scheduled_time=ScheduledPostCRUD._as_aware_utc(row.scheduled_time),
                    status=ScheduleStatus(ScheduledPostCRUD._normalize_status(row.status)),
                    linkedin_access_token=row.linkedin_access_token,
                    linkedin_user_id=row.linkedin_user_id,
                    content_text=row.content_text,
                    hashtags=row.hashtags or [],
                    image_url=row.image_url,
                    created_at=ScheduledPostCRUD._as_aware_utc(row.created_at),
                    updated_at=ScheduledPostCRUD._as_aware_utc(row.updated_at),
                    published_at=ScheduledPostCRUD._as_aware_utc(row.published_at),
                    retry_count=row.retry_count,
                    error_message=row.error_message,
                    post_url=row.post_url,
                )
        else:
            from models import ScheduledPost
            db = get_database()
            doc = await db.scheduled_posts.find_one({"_id": ObjectId(scheduled_post_id)})
            if doc:
                doc["id"] = str(doc["_id"])
                return ScheduledPost(**doc)
            return None
    
    @staticmethod
    async def get_user_scheduled_posts(user_id: str, limit: int = 50):
        """Get all scheduled posts for a user."""
        from models import ScheduledPost, SocialPlatform, ScheduleStatus
        if settings.use_sql:
            Session = get_async_session()
            async with Session() as session:
                result = await session.execute(
                    select(orm_models.ScheduledPostORM)
                    .where(orm_models.ScheduledPostORM.user_id == int(user_id))
                    .order_by(orm_models.ScheduledPostORM.scheduled_time.desc())
                    .limit(limit)
                )
                rows = result.scalars().all()
                return [
                    ScheduledPost(
                        id=str(row.id),
                        content_id=str(row.content_id),
                        user_id=row.user_id,
                        platform=SocialPlatform(row.platform),
                        scheduled_time=ScheduledPostCRUD._as_aware_utc(row.scheduled_time),
                        status=ScheduleStatus(ScheduledPostCRUD._normalize_status(row.status)),
                        linkedin_access_token=row.linkedin_access_token,
                        linkedin_user_id=row.linkedin_user_id,
                        content_text=row.content_text,
                        hashtags=row.hashtags or [],
                        image_url=row.image_url,
                        created_at=ScheduledPostCRUD._as_aware_utc(row.created_at),
                        updated_at=ScheduledPostCRUD._as_aware_utc(row.updated_at),
                        published_at=ScheduledPostCRUD._as_aware_utc(row.published_at),
                        retry_count=row.retry_count,
                        error_message=row.error_message,
                        post_url=row.post_url,
                    ) for row in rows
                ]
        else:
            from models import ScheduledPost
            db = get_database()
            cursor = db.scheduled_posts.find({"user_id": user_id}).sort("scheduled_time", -1).limit(limit)
            
            scheduled_posts = []
            async for doc in cursor:
                doc["id"] = str(doc["_id"])
                scheduled_posts.append(ScheduledPost(**doc))
            
            return scheduled_posts
    
    @staticmethod
    async def update_scheduled_post(scheduled_post_id: str, update_data: dict) -> bool:
        """Update a scheduled post."""
        if settings.use_sql:
            try:
                pid = int(scheduled_post_id)
            except ValueError:
                return False
            Session = get_async_session()
            async with Session() as session:
                result = await session.execute(
                    select(orm_models.ScheduledPostORM).where(orm_models.ScheduledPostORM.id == pid)
                )
                row = result.scalar_one_or_none()
                if not row:
                    return False
                # Apply updates
                for key, value in (update_data or {}).items():
                    if hasattr(row, key):
                        setattr(row, key, value)
                await session.commit()
                return True
        else:
            db = get_database()
            update_data["updated_at"] = get_ist_now()
            
            result = await db.scheduled_posts.update_one(
                {"_id": ObjectId(scheduled_post_id)},
                {"$set": update_data}
            )
            
            return result.modified_count > 0
    
    @staticmethod
    async def delete_scheduled_post(scheduled_post_id: str, user_id: str) -> bool:
        """Delete a scheduled post (only by owner)."""
        if settings.use_sql:
            try:
                pid = int(scheduled_post_id)
            except ValueError:
                return False
            Session = get_async_session()
            async with Session() as session:
                result = await session.execute(
                    select(orm_models.ScheduledPostORM).where(
                        orm_models.ScheduledPostORM.id == pid,
                        orm_models.ScheduledPostORM.user_id == int(user_id),
                    )
                )
                row = result.scalar_one_or_none()
                if not row:
                    return False
                await session.delete(row)
                await session.commit()
                return True
        else:
            db = get_database()
            result = await db.scheduled_posts.delete_one({
                "_id": ObjectId(scheduled_post_id),
                "user_id": user_id
            })
            return result.deleted_count > 0
    
    @staticmethod
    async def get_pending_posts(limit: int = 10):
        """Get pending posts that are due for publishing."""
        from models import ScheduledPost, ScheduleStatus, SocialPlatform
        if settings.use_sql:
            Session = get_async_session()
            async with Session() as session:
                # Use UTC now for comparisons
                from datetime import datetime, timezone
                now_dt = datetime.now(timezone.utc)
                result = await session.execute(
                    select(orm_models.ScheduledPostORM)
                    .where(
                        orm_models.ScheduledPostORM.status == ScheduleStatus.PENDING.value,
                        orm_models.ScheduledPostORM.scheduled_time <= now_dt,
                    )
                    .order_by(orm_models.ScheduledPostORM.scheduled_time.asc())
                    .limit(limit)
                )
                rows = result.scalars().all()
                return [
                    ScheduledPost(
                        id=str(row.id),
                        content_id=str(row.content_id),
                        user_id=row.user_id,
                        platform=SocialPlatform(row.platform),
                        scheduled_time=ScheduledPostCRUD._as_aware_utc(row.scheduled_time),
                        status=ScheduleStatus(ScheduledPostCRUD._normalize_status(row.status)),
                        linkedin_access_token=row.linkedin_access_token,
                        linkedin_user_id=row.linkedin_user_id,
                        content_text=row.content_text,
                        hashtags=row.hashtags or [],
                        image_url=row.image_url,
                        created_at=ScheduledPostCRUD._as_aware_utc(row.created_at),
                        updated_at=ScheduledPostCRUD._as_aware_utc(row.updated_at),
                        published_at=ScheduledPostCRUD._as_aware_utc(row.published_at),
                        retry_count=row.retry_count,
                        error_message=row.error_message,
                        post_url=row.post_url,
                    ) for row in rows
                ]
        else:
            from models import ScheduledPost, ScheduleStatus
            db = get_database()
            current_time = get_ist_now()
            
            cursor = db.scheduled_posts.find({
                "status": ScheduleStatus.PENDING,
                "scheduled_time": {"$lte": current_time}
            }).sort("scheduled_time", 1).limit(limit)
            
            pending_posts = []
            async for doc in cursor:
                doc["id"] = str(doc["_id"])
                pending_posts.append(ScheduledPost(**doc))
            
            return pending_posts

    @staticmethod
    async def get_due_posts(platform: SocialPlatform, limit: int = 25):
        """Get all PENDING posts for a platform that are due to run now or earlier."""
        from models import ScheduledPost, ScheduleStatus, SocialPlatform
        if settings.use_sql:
            Session = get_async_session()
            async with Session() as session:
                # Use UTC now for comparisons
                from datetime import datetime, timezone
                now_dt = datetime.now(timezone.utc)
                platform_value = platform.value if hasattr(platform, "value") else platform
                result = await session.execute(
                    select(orm_models.ScheduledPostORM)
                    .where(
                        orm_models.ScheduledPostORM.platform == str(platform_value),
                        orm_models.ScheduledPostORM.status == ScheduleStatus.PENDING.value,
                        orm_models.ScheduledPostORM.scheduled_time <= now_dt,
                    )
                    .order_by(orm_models.ScheduledPostORM.scheduled_time.asc())
                    .limit(limit)
                )
                rows = result.scalars().all()
                return [
                    ScheduledPost(
                        id=str(row.id),
                        content_id=str(row.content_id),
                        user_id=row.user_id,
                        platform=SocialPlatform(row.platform),
                        scheduled_time=ScheduledPostCRUD._as_aware_utc(row.scheduled_time),
                        status=ScheduleStatus(ScheduledPostCRUD._normalize_status(row.status)),
                        linkedin_access_token=row.linkedin_access_token,
                        linkedin_user_id=row.linkedin_user_id,
                        content_text=row.content_text,
                        hashtags=row.hashtags or [],
                        image_url=row.image_url,
                        created_at=ScheduledPostCRUD._as_aware_utc(row.created_at),
                        updated_at=ScheduledPostCRUD._as_aware_utc(row.updated_at),
                        published_at=ScheduledPostCRUD._as_aware_utc(row.published_at),
                        retry_count=row.retry_count,
                        error_message=row.error_message,
                        post_url=row.post_url,
                    ) for row in rows
                ]
        else:
            from models import ScheduledPost, ScheduleStatus
            db = get_database()
            current_time = get_ist_now()

            cursor = db.scheduled_posts.find({
                "platform": platform.value if hasattr(platform, 'value') else platform,
                "status": ScheduleStatus.PENDING,
                "scheduled_time": {"$lte": current_time}
            }).sort("scheduled_time", 1).limit(limit)

            due_posts = []
            async for doc in cursor:
                doc["id"] = str(doc["_id"])
                due_posts.append(ScheduledPost(**doc))
            
            return due_posts

    @staticmethod
    async def update_post_status(
        scheduled_post_id: str,
        status,
        published_at=None,
        post_url: str | None = None,
        error_message: str | None = None,
    ) -> bool:
        """Update scheduled post status with optional published_at/post_url/error_message."""
        from models import ScheduleStatus
        if settings.use_sql:
            try:
                pid = int(scheduled_post_id)
            except ValueError:
                return False
            Session = get_async_session()
            async with Session() as session:
                result = await session.execute(
                    select(orm_models.ScheduledPostORM).where(orm_models.ScheduledPostORM.id == pid)
                )
                row = result.scalar_one_or_none()
                if not row:
                    return False
                # Normalize and persist canonical lowercase value
                row.status = ScheduledPostCRUD._normalize_status(status)
                if published_at is not None:
                    row.published_at = published_at
                if post_url is not None:
                    row.post_url = post_url
                if error_message is not None:
                    row.error_message = error_message
                await session.commit()
                return True
        else:
            db = get_database()
            update = {"status": ScheduledPostCRUD._normalize_status(status)}
            if published_at is not None:
                update["published_at"] = published_at
            if post_url is not None:
                update["post_url"] = post_url
            if error_message is not None:
                update["error_message"] = error_message
            update["updated_at"] = get_ist_now()
            result = await db.scheduled_posts.update_one(
                {"_id": ObjectId(scheduled_post_id)},
                {"$set": update}
            )
            return result.modified_count > 0

class ChatCRUD:
    @staticmethod
    async def create_session(user_id: str, title: Optional[str] = None, context: Optional[dict] = None) -> ChatSession:
        """Create a new chat session."""
        if settings.use_sql:
            Session = get_async_session()
            async with Session() as session:
                new_row = orm_models.ChatSessionORM(
                    user_id=int(user_id),
                    title=title or "New Conversation",
                    is_active=True,
                    context=context or {},
                )
                session.add(new_row)
                await session.commit()
                await session.refresh(new_row)
                return ChatSession(
                    id=str(new_row.id),
                    user_id=new_row.user_id,
                    title=new_row.title,
                    created_at=new_row.created_at,
                    updated_at=new_row.updated_at,
                    is_active=new_row.is_active,
                    context=new_row.context or {},
                )
        else:
            db = get_database()
            
            session_doc = {
                "user_id": user_id,
                "title": title or "New Conversation",
                "created_at": get_ist_now(),
                "updated_at": get_ist_now(),
                "is_active": True,
                "context": context or {}
            }
            
            result = await db.chat_sessions.insert_one(session_doc)
            session_doc["id"] = str(result.inserted_id)
            
            return ChatSession(**session_doc)
    
    @staticmethod
    async def get_session_by_id(session_id: str) -> Optional[ChatSession]:
        """Get chat session by ID."""
        if settings.use_sql:
            Session = get_async_session()
            async with Session() as session:
                try:
                    sid = int(session_id)
                except ValueError:
                    return None
                result = await session.execute(
                    select(orm_models.ChatSessionORM).where(orm_models.ChatSessionORM.id == sid)
                )
                row = result.scalar_one_or_none()
                if not row:
                    return None
                return ChatSession(
                    id=str(row.id),
                    user_id=row.user_id,
                    title=row.title,
                    created_at=row.created_at,
                    updated_at=row.updated_at,
                    is_active=row.is_active,
                    context=row.context or {},
                )
        else:
            db = get_database()
            session_doc = await db.chat_sessions.find_one({"_id": ObjectId(session_id)})
            if session_doc:
                session_doc["id"] = str(session_doc["_id"])
                return ChatSession(**session_doc)
            return None
    
    @staticmethod
    async def get_user_sessions(user_id: str, limit: int = 50) -> List[ChatSession]:
        """Get all chat sessions for a user."""
        if settings.use_sql:
            Session = get_async_session()
            async with Session() as session:
                result = await session.execute(
                    select(orm_models.ChatSessionORM)
                    .where(orm_models.ChatSessionORM.user_id == int(user_id), orm_models.ChatSessionORM.is_active == True)  # noqa: E712
                    .order_by(orm_models.ChatSessionORM.updated_at.desc())
                    .limit(limit)
                )
                rows = result.scalars().all()
                return [
                    ChatSession(
                        id=str(row.id),
                        user_id=row.user_id,
                        title=row.title,
                        created_at=row.created_at,
                        updated_at=row.updated_at,
                        is_active=row.is_active,
                        context=row.context or {},
                    )
                    for row in rows
                ]
        else:
            db = get_database()
            cursor = db.chat_sessions.find({
                "user_id": user_id,
                "is_active": True
            }).sort("updated_at", -1).limit(limit)
            
            sessions = []
            async for session_doc in cursor:
                session_doc["id"] = str(session_doc["_id"])
                sessions.append(ChatSession(**session_doc))
            
            return sessions
    
    @staticmethod
    async def update_session(session_id: str, title: Optional[str] = None, context: Optional[dict] = None) -> Optional[ChatSession]:
        """Update chat session."""
        if settings.use_sql:
            Session = get_async_session()
            async with Session() as session:
                try:
                    sid = int(session_id)
                except ValueError:
                    return None
                result = await session.execute(
                    select(orm_models.ChatSessionORM).where(orm_models.ChatSessionORM.id == sid)
                )
                row = result.scalar_one_or_none()
                if not row:
                    return None
                if title is not None:
                    row.title = title
                if context is not None:
                    row.context = context
                await session.commit()
                await session.refresh(row)
                return ChatSession(
                    id=str(row.id),
                    user_id=row.user_id,
                    title=row.title,
                    created_at=row.created_at,
                    updated_at=row.updated_at,
                    is_active=row.is_active,
                    context=row.context or {},
                )
        else:
            db = get_database()
            
            update_fields = {"updated_at": get_ist_now()}
            if title is not None:
                update_fields["title"] = title
            if context is not None:
                update_fields["context"] = context
            
            result = await db.chat_sessions.update_one(
                {"_id": ObjectId(session_id)},
                {"$set": update_fields}
            )
            
            if result.modified_count:
                return await ChatCRUD.get_session_by_id(session_id)
            return None
    
    @staticmethod
    async def delete_session(session_id: str, user_id: str) -> bool:
        """Delete chat session (only by owner)."""
        if settings.use_sql:
            Session = get_async_session()
            async with Session() as session:
                try:
                    sid = int(session_id)
                except ValueError:
                    return False
                result = await session.execute(
                    select(orm_models.ChatSessionORM).where(
                        orm_models.ChatSessionORM.id == sid,
                        orm_models.ChatSessionORM.user_id == int(user_id),
                    )
                )
                row = result.scalar_one_or_none()
                if not row:
                    return False
                row.is_active = False
                await session.commit()
                return True
        else:
            db = get_database()
            result = await db.chat_sessions.update_one(
                {"_id": ObjectId(session_id), "user_id": user_id},
                {"$set": {"is_active": False, "updated_at": get_ist_now()}}
            )
            return result.modified_count > 0
    
    @staticmethod
    async def add_message(session_id: str, message_type: MessageType, content: str, metadata: Optional[dict] = None) -> ChatMessage:
        """Add a message to a chat session."""
        if settings.use_sql:
            Session = get_async_session()
            async with Session() as session:
                try:
                    sid = int(session_id)
                except ValueError:
                    return None  # invalid
                new_row = orm_models.ChatMessageORM(
                    session_id=sid,
                    type=str(message_type.value if hasattr(message_type, 'value') else message_type),
                    content=content,
                    message_metadata=metadata or {},
                )
                session.add(new_row)
                # also bump session updated_at
                sess_result = await session.execute(
                    select(orm_models.ChatSessionORM).where(orm_models.ChatSessionORM.id == sid)
                )
                sess_row = sess_result.scalar_one_or_none()
                if sess_row:
                    # touching row to trigger onupdate
                    sess_row.updated_at = sess_row.updated_at
                await session.commit()
                await session.refresh(new_row)
                return ChatMessage(
                    id=str(new_row.id),
                    session_id=str(new_row.session_id),
                    type=MessageType(new_row.type),
                    content=new_row.content,
                    metadata=new_row.message_metadata or {},
                    timestamp=new_row.timestamp,
                )
        else:
            db = get_database()
            
            message_doc = {
                "session_id": session_id,
                "type": message_type,
                "content": content,
                "metadata": metadata or {},
                "timestamp": get_ist_now()
            }
            
            result = await db.chat_messages.insert_one(message_doc)
            message_doc["id"] = str(result.inserted_id)
            
            # Update session's last activity
            await db.chat_sessions.update_one(
                {"_id": ObjectId(session_id)},
                {"$set": {"updated_at": get_ist_now()}}
            )
            
            return ChatMessage(**message_doc)
    

    @staticmethod
    async def get_session_messages(session_id: str, limit: int = 50) -> List[ChatMessage]:
        """Get messages for a chat session."""
        if settings.use_sql:
            Session = get_async_session()
            async with Session() as session:
                try:
                    sid = int(session_id)
                except ValueError:
                    return []
                result = await session.execute(
                    select(orm_models.ChatMessageORM)
                    .where(orm_models.ChatMessageORM.session_id == sid)
                    .order_by(orm_models.ChatMessageORM.timestamp.asc())
                    .limit(limit)
                )
                rows = result.scalars().all()
                return [
                    ChatMessage(
                        id=str(row.id),
                        session_id=str(row.session_id),
                        type=MessageType(row.type),
                        content=row.content,
                        metadata=row.message_metadata or {},
                        timestamp=row.timestamp,
                    )
                    for row in rows
                ]
        else:
            db = get_database()
            cursor = db.chat_messages.find({
                "session_id": session_id
            }).sort("timestamp", 1).limit(limit)
            
            messages = []
            async for message_doc in cursor:
                message_doc["id"] = str(message_doc["_id"])
                messages.append(ChatMessage(**message_doc))
            
            return messages
    
    @staticmethod
    async def get_recent_messages(session_id: str, limit: int = 10) -> List[ChatMessage]:
        """Get recent messages for context."""
        if settings.use_sql:
            Session = get_async_session()
            async with Session() as session:
                try:
                    sid = int(session_id)
                except ValueError:
                    return []
                result = await session.execute(
                    select(orm_models.ChatMessageORM)
                    .where(orm_models.ChatMessageORM.session_id == sid)
                    .order_by(orm_models.ChatMessageORM.timestamp.desc())
                    .limit(limit)
                )
                rows = list(reversed(result.scalars().all()))
                return [
                    ChatMessage(
                        id=str(row.id),
                        session_id=str(row.session_id),
                        type=MessageType(row.type),
                        content=row.content,
                        metadata=row.message_metadata or {},
                        timestamp=row.timestamp,
                    )
                    for row in rows
                ]
        else:
            db = get_database()
            cursor = db.chat_messages.find({
                "session_id": session_id
            }).sort("timestamp", -1).limit(limit)
            
            messages = []
            async for message_doc in cursor:
                message_doc["id"] = str(message_doc["_id"])
                messages.append(ChatMessage(**message_doc))
            
            return list(reversed(messages))  # Return in chronological order


