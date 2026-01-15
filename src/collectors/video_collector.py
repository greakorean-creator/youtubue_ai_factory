"""
YouTube Video Collector - Fetches trending shorts from YouTube API.
"""

import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from dotenv import load_dotenv

from src.database.connection import get_db_session
from src.database.models import Video, VideoSnapshot
from src.config import get_settings

load_dotenv()


class VideoCollector:
    """Collects YouTube Shorts data via YouTube Data API v3."""

    # Search queries for each category
    CATEGORY_QUERIES = {
        "cooking": ["cooking shorts", "recipe shorts", "cooking tips", "quick recipes"],
        "fitness": ["fitness shorts", "workout shorts", "exercise tips", "gym motivation"],
        "fortune": ["money tips shorts", "investing shorts", "finance shorts", "wealth building"],
        "productivity": ["productivity tips", "productivity shorts", "time management"],
        "tech": ["tech shorts", "technology tips", "coding shorts", "tech review"],
        "health": ["health tips shorts", "wellness shorts", "healthy lifestyle"],
        "education": ["educational shorts", "learn shorts", "facts shorts"],
        "finance": ["finance tips", "money shorts", "investing for beginners"],
    }

    def __init__(self):
        """Initialize with YouTube API client."""
        self.settings = get_settings()
        api_key = self.settings.youtube_api_key or os.environ.get("YOUTUBE_API_KEY")

        if not api_key:
            raise ValueError("YOUTUBE_API_KEY not configured")

        self.youtube = build("youtube", "v3", developerKey=api_key)

    def collect_category_videos(
        self,
        category: str,
        max_results: int = 50,
        published_after_hours: int = 72,
    ) -> Tuple[int, int]:
        """
        Collect videos for a specific category.

        Args:
            category: Category name (cooking, fitness, etc.)
            max_results: Maximum videos to fetch per query
            published_after_hours: Only get videos published in last N hours

        Returns:
            Tuple of (new_videos_count, existing_videos_count)
        """
        queries = self.CATEGORY_QUERIES.get(category, [f"{category} shorts"])
        published_after = (
            datetime.utcnow() - timedelta(hours=published_after_hours)
        ).isoformat() + "Z"

        new_count = 0
        existing_count = 0

        for query in queries:
            try:
                videos = self._search_shorts(
                    query=query,
                    max_results=max_results // len(queries),
                    published_after=published_after,
                )

                for video_data in videos:
                    is_new = self._store_video(video_data, category)
                    if is_new:
                        new_count += 1
                    else:
                        existing_count += 1

            except HttpError as e:
                print(f"YouTube API error for query '{query}': {e}")
                continue

        return new_count, existing_count

    def collect_all_categories(self) -> Dict[str, Tuple[int, int]]:
        """
        Collect videos for all configured categories.

        Returns:
            Dict mapping category to (new_count, existing_count)
        """
        results = {}
        categories = self.settings.categories_list or ["cooking", "fitness", "fortune"]

        for category in categories:
            try:
                results[category] = self.collect_category_videos(category)
            except Exception as e:
                print(f"Error collecting {category}: {e}")
                results[category] = (0, 0)

        return results

    def snapshot_tracked_videos(self, max_age_hours: int = 48) -> int:
        """
        Take stats snapshots for recently published videos.

        Args:
            max_age_hours: Only snapshot videos published in last N hours

        Returns:
            Number of snapshots created
        """
        cutoff = datetime.utcnow() - timedelta(hours=max_age_hours)

        with get_db_session() as session:
            videos = (
                session.query(Video)
                .filter(Video.published_at >= cutoff)
                .all()
            )

            video_ids = [v.video_id for v in videos]

        if not video_ids:
            return 0

        # Fetch current stats from YouTube
        stats = self._get_video_stats(video_ids)
        snapshot_count = 0

        with get_db_session() as session:
            for video_id, stat_data in stats.items():
                snapshot = VideoSnapshot(
                    video_id=video_id,
                    view_count=stat_data.get("viewCount", 0),
                    like_count=stat_data.get("likeCount", 0),
                    comment_count=stat_data.get("commentCount", 0),
                )
                session.add(snapshot)
                snapshot_count += 1
            session.commit()

        return snapshot_count

    def _search_shorts(
        self,
        query: str,
        max_results: int = 25,
        published_after: Optional[str] = None,
    ) -> List[Dict]:
        """Search for YouTube Shorts."""
        request = self.youtube.search().list(
            part="snippet",
            q=query,
            type="video",
            videoDuration="short",  # Shorts are < 60 seconds
            order="viewCount",
            maxResults=max_results,
            publishedAfter=published_after,
        )

        response = request.execute()
        videos = []

        for item in response.get("items", []):
            video_id = item["id"]["videoId"]
            snippet = item["snippet"]

            videos.append({
                "video_id": video_id,
                "title": snippet.get("title", ""),
                "channel_id": snippet.get("channelId", ""),
                "channel_title": snippet.get("channelTitle", ""),
                "published_at": snippet.get("publishedAt", ""),
                "thumbnail_url": snippet.get("thumbnails", {}).get("high", {}).get("url", ""),
            })

        # Get video details (duration, stats)
        if videos:
            video_ids = [v["video_id"] for v in videos]
            details = self._get_video_details(video_ids)

            for video in videos:
                vid = video["video_id"]
                if vid in details:
                    video.update(details[vid])

        return videos

    def _get_video_details(self, video_ids: List[str]) -> Dict[str, Dict]:
        """Get detailed video information."""
        details = {}

        # API allows max 50 IDs per request
        for i in range(0, len(video_ids), 50):
            batch = video_ids[i:i+50]

            request = self.youtube.videos().list(
                part="contentDetails,statistics",
                id=",".join(batch),
            )
            response = request.execute()

            for item in response.get("items", []):
                vid = item["id"]

                # Parse duration (PT1M30S -> 90 seconds)
                duration_str = item.get("contentDetails", {}).get("duration", "PT0S")
                duration_seconds = self._parse_duration(duration_str)

                stats = item.get("statistics", {})

                details[vid] = {
                    "duration_seconds": duration_seconds,
                    "view_count": int(stats.get("viewCount", 0)),
                    "like_count": int(stats.get("likeCount", 0)),
                    "comment_count": int(stats.get("commentCount", 0)),
                }

        return details

    def _get_video_stats(self, video_ids: List[str]) -> Dict[str, Dict]:
        """Get current statistics for videos."""
        stats = {}

        for i in range(0, len(video_ids), 50):
            batch = video_ids[i:i+50]

            request = self.youtube.videos().list(
                part="statistics",
                id=",".join(batch),
            )
            response = request.execute()

            for item in response.get("items", []):
                vid = item["id"]
                stat_data = item.get("statistics", {})
                stats[vid] = {
                    "viewCount": int(stat_data.get("viewCount", 0)),
                    "likeCount": int(stat_data.get("likeCount", 0)),
                    "commentCount": int(stat_data.get("commentCount", 0)),
                }

        return stats

    def _store_video(self, video_data: Dict, category: str) -> bool:
        """
        Store video in database.

        Returns:
            True if new video, False if existing
        """
        with get_db_session() as session:
            existing = (
                session.query(Video)
                .filter(Video.video_id == video_data["video_id"])
                .first()
            )

            if existing:
                # Update category if not set
                if not existing.category:
                    existing.category = category
                    session.commit()
                return False

            # Parse published_at
            published_at = video_data.get("published_at", "")
            if published_at:
                try:
                    published_at = datetime.fromisoformat(published_at.replace("Z", "+00:00"))
                except ValueError:
                    published_at = datetime.utcnow()
            else:
                published_at = datetime.utcnow()

            video = Video(
                video_id=video_data["video_id"],
                title=video_data.get("title", "")[:500],
                channel_id=video_data.get("channel_id"),
                channel_title=video_data.get("channel_title"),
                category=category,
                published_at=published_at,
                duration_seconds=video_data.get("duration_seconds"),
                thumbnail_url=video_data.get("thumbnail_url"),
            )
            session.add(video)

            # Also create initial snapshot
            if video_data.get("view_count"):
                snapshot = VideoSnapshot(
                    video_id=video_data["video_id"],
                    view_count=video_data.get("view_count", 0),
                    like_count=video_data.get("like_count", 0),
                    comment_count=video_data.get("comment_count", 0),
                )
                session.add(snapshot)

            session.commit()
            return True

    @staticmethod
    def _parse_duration(duration_str: str) -> int:
        """Parse ISO 8601 duration to seconds."""
        import re

        match = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", duration_str)
        if not match:
            return 0

        hours = int(match.group(1) or 0)
        minutes = int(match.group(2) or 0)
        seconds = int(match.group(3) or 0)

        return hours * 3600 + minutes * 60 + seconds
