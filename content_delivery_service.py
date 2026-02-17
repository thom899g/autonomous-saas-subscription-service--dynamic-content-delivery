from typing import Dict, List, Optional
import logging
from datetime import datetime
from fastapi import HTTPException
from sqlalchemy.orm import Session
from models.content import ContentDeliveryModel
from schemas.delivery import DeliveryResponseSchema
from agents.user_profile_agent import UserProfileAgent

logger = logging.getLogger(__name__)

class ContentDeliveryService:
    def __init__(self, db_session: Session):
        self.db_session = db_session
        self.user_profile_agent = UserProfileAgent()
        
    async def deliver_content(self, user_id: str, content_type: str) -> Dict:
        """
        Delivers personalized content to the user based on their profile and engagement.
        """
        try:
            # Retrieve user profile data
            user_profile = await self.user_profile_agent.get_user_profile(user_id)
            if not user_profile:
                raise HTTPException(status_code=404, detail="User profile not found")

            # Determine content preferences
            preferences = user_profile.get('preferences', {})
            engagement_history = user_profile.get('engagement_history', [])

            # Analyze engagement patterns to adjust content delivery
            recent_engagement = self._get_recent_engagement(engagement_history)
            if recent_engagement and recent_engagement['content_type'] == content_type:
                logger.info(f"User {user_id} recently engaged with {content_type}")
                content_score = 1.5  # Increase score for repeated engagement
            else:
                content_score = 1.0

            # Fetch relevant content from the knowledge base
            content_list = await self._fetch_relevant_content(content_type, preferences)
            
            if not content_list:
                raise HTTPException(status_code=404, detail="No content available for this type")

            # Apply dynamic content delivery logic
            personalized_content = []
            for content in content_list:
                engagement_score = self._calculate_engagement_score(
                    content['id'], 
                    engagement_history
                )
                
                if engagement_score >= 0.7:  # Threshold for high engagement
                    personalized_content.append({
                        **content,
                        'delivery_score': content_score * engagement_score
                    })

            return DeliveryResponseSchema(
                status="success",
                content=personalized_content[:5]  # Limit to top 5 highest scoring
            ).dict()

        except Exception as e:
            logger.error(f"Failed to deliver content: {str(e)}")
            raise HTTPException(status_code=500, detail=str(e))

    def _get_recent_engagement(self, engagement_history: List) -> Optional[Dict]:
        """
        Returns the most recent engagement record for the user.
        """
        if not engagement_history:
            return None
        return max(engagement_history, key=lambda x: x['timestamp'])

    def _calculate_engagement_score(self, content_id: str, history: List) -> float:
        """
        Calculates a score based on how often the user has engaged with similar content.
        """
        engagement_count = sum(1 for item in history if item.get('content_id') == content_id)
        return min(engagement_count / 3.0 + 0.5, 1.0)

    async def _fetch_relevant_content(self, content_type: str,