import logging
from datetime import datetime
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class GitHubPayloadParser:
    """Parser for GitHub webhook payloads.
    
    Implements the event classification decision tree:
        GitHub Event Header
            ├── "push"           → action = PUSH
            └── "pull_request"
                    ├── merged == false  AND action == "opened"  → action = PULL_REQUEST
                    └── merged == true   AND action == "closed"  → action = MERGE
    """

    @staticmethod
    def parse_push_event(payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Parse a GitHub push event payload.

        Extracts: pusher username, target branch, latest commit hash, timestamp.

        Args:
            payload: GitHub push event payload

        Returns:
            Dict with parsed event data or None if invalid
        """
        try:
            # Extract pusher username
            pusher = payload.get('pusher', {})
            author = pusher.get('name')
            if not author:
                logger.warning("Push event missing pusher name")
                return None

            # Get the branch name from ref (e.g., "refs/heads/main" -> "main")
            ref = payload.get('ref', '')
            if not ref.startswith('refs/heads/'):
                logger.info(f"Ignoring push to non-branch ref: {ref}")
                return None
            to_branch = ref.replace('refs/heads/', '')

            # Get the latest commit hash as request_id
            commits = payload.get('commits', [])
            if not commits:
                # Could be a branch creation/deletion with no commits
                head_commit = payload.get('head_commit')
                if head_commit:
                    request_id = head_commit.get('id')
                    timestamp_str = head_commit.get('timestamp')
                else:
                    logger.warning("Push event has no commits and no head_commit")
                    return None
            else:
                request_id = commits[-1].get('id')  # Latest commit
                timestamp_str = commits[-1].get('timestamp')

            if not request_id:
                logger.warning("Push event missing commit hash")
                return None

            # Parse timestamp
            if timestamp_str:
                timestamp = datetime.fromisoformat(
                    timestamp_str.replace('Z', '+00:00')
                ).strftime('%d %B %Y - %I:%M %p UTC')
            else:
                timestamp = datetime.utcnow().strftime('%d %B %Y - %I:%M %p UTC')

            return {
                'request_id': request_id,
                'author': author,
                'action': 'PUSH',
                'from_branch': to_branch,  # For PUSH, from_branch = to_branch
                'to_branch': to_branch,
                'timestamp': timestamp
            }
        except Exception as e:
            logger.error(f"Error parsing push event: {e}")
            return None

    @staticmethod
    def parse_pull_request_event(payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Parse a GitHub pull_request event payload.

        Classification:
            - action == "opened"                          → PULL_REQUEST
            - action == "closed" AND merged == true       → MERGE
            - Everything else (closed without merge, etc) → ignored (returns None)

        Args:
            payload: GitHub pull_request event payload

        Returns:
            Dict with parsed event data or None if event should be ignored
        """
        try:
            action = payload.get('action')
            pull_request = payload.get('pull_request', {})

            # Determine if this is a merge event
            is_merged = pull_request.get('merged', False)

            # Decision tree: only process opened PRs and merged-close PRs
            if action == 'opened':
                event_action = 'PULL_REQUEST'
            elif action == 'closed' and is_merged:
                event_action = 'MERGE'
            else:
                # Silently ignore: reopened, synchronize, closed-without-merge, etc.
                logger.info(f"Ignoring pull_request action '{action}' (merged={is_merged})")
                return None

            # Extract PR details
            pr_number = pull_request.get('number')
            if pr_number is None:
                logger.warning("Pull request event missing PR number")
                return None
            request_id = str(pr_number)

            user = pull_request.get('user', {})
            author = user.get('login')
            if not author:
                logger.warning("Pull request event missing author")
                return None

            # Get branch information
            head = pull_request.get('head', {})
            base = pull_request.get('base', {})
            from_branch = head.get('ref')
            to_branch = base.get('ref')

            if not from_branch or not to_branch:
                logger.warning("Pull request event missing branch information")
                return None

            # Choose appropriate timestamp based on event type
            if event_action == 'MERGE':
                ts_field = pull_request.get('merged_at') or pull_request.get('closed_at')
            else:
                ts_field = pull_request.get('created_at')

            if ts_field:
                timestamp = datetime.fromisoformat(
                    ts_field.replace('Z', '+00:00')
                ).strftime('%d %B %Y - %I:%M %p UTC')
            else:
                timestamp = datetime.utcnow().strftime('%d %B %Y - %I:%M %p UTC')

            return {
                'request_id': request_id,
                'author': author,
                'action': event_action,
                'from_branch': from_branch,
                'to_branch': to_branch,
                'timestamp': timestamp
            }
        except Exception as e:
            logger.error(f"Error parsing pull request event: {e}")
            return None

    @staticmethod
    def parse_payload(event_type: str, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Route GitHub webhook payload to the correct parser based on event type.

        Args:
            event_type: GitHub event type from X-GitHub-Event header
            payload: GitHub webhook payload

        Returns:
            Dict with parsed event data or None if event should be ignored
        """
        if event_type == 'push':
            return GitHubPayloadParser.parse_push_event(payload)
        elif event_type == 'pull_request':
            return GitHubPayloadParser.parse_pull_request_event(payload)
        else:
            # Silently ignore all other event types (issues, stars, forks, etc.)
            logger.info(f"Ignoring unsupported event type: {event_type}")
            return None
