"""
Beemint.ai — OASIS Agent Profile Generator
Converts Zep graph entities into social media agent personas.
"""
import csv
import json
import os
import uuid
import concurrent.futures
from dataclasses import dataclass
from typing import List, Dict, Optional, Callable

from app.utils.llm_client import get_llm_client
from app.utils.logger import get_logger
from app.utils.retry import with_retry
from app.services.zep_entity_reader import EntityNode

logger = get_logger('profile_generator')

PROFILE_PROMPT = """You are generating a social media agent profile for Beemint.ai swarm simulation.
Entity from knowledge graph:
- Name: {name}
- Type: {entity_type}
- Summary: {summary}
- Relationships: {relationships}

Simulation context: {requirement}

Generate a detailed social media profile as JSON:
{{
  "username": "unique_username",
  "name": "Display Name",
  "bio": "1-2 sentence bio",
  "persona": "2000+ char detailed personality, background, beliefs, communication style, opinions on the topic",
  "age": 30,
  "gender": "male/female/non-binary",
  "country": "Country",
  "profession": "Job title",
  "interests": ["interest1", "interest2", "interest3"],
  "mbti": "INTJ",
  "follower_count": 1500,
  "following_count": 400,
  "karma": 5000
}}"""


@dataclass
class AgentProfile:
    user_id: int
    username: str
    name: str
    bio: str
    persona: str
    age: int = 30
    gender: str = 'unknown'
    country: str = 'Global'
    profession: str = 'Professional'
    interests: List[str] = None
    mbti: str = 'INFP'
    follower_count: int = 1000
    following_count: int = 500
    karma: int = 1000
    source_entity_uuid: str = ''
    source_entity_type: str = ''

    def to_reddit_dict(self) -> Dict:
        return {
            'user_id': self.user_id, 'username': self.username, 'name': self.name,
            'bio': self.bio, 'persona': self.persona, 'age': self.age,
            'gender': self.gender, 'country': self.country, 'profession': self.profession,
            'interests': ','.join(self.interests or []), 'mbti': self.mbti,
            'karma': self.karma, 'follower_count': self.follower_count
        }

    def to_twitter_dict(self) -> Dict:
        return {
            'user_id': self.user_id, 'username': self.username, 'name': self.name,
            'bio': self.bio, 'persona': self.persona, 'follower_count': self.follower_count,
            'following_count': self.following_count
        }


class OasisProfileGenerator:
    def __init__(self, max_workers: int = 3):
        self.llm = get_llm_client()
        self.max_workers = max_workers

    def generate_profiles(self, entities: List[EntityNode], requirement: str,
                          output_dir: str, progress_callback: Optional[Callable] = None) -> List[AgentProfile]:
        profiles = []
        total = len(entities)

        with concurrent.futures.ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = {
                executor.submit(self._generate_one, entity, i + 1, requirement): (i, entity)
                for i, entity in enumerate(entities)
            }
            for future in concurrent.futures.as_completed(futures):
                i, entity = futures[future]
                try:
                    profile = future.result()
                    if profile:
                        profiles.append(profile)
                        self._save_profile_realtime(profile, output_dir, len(profiles))
                except Exception as e:
                    logger.warning(f'Profile generation failed for {entity.name}: {e}')

                if progress_callback:
                    progress_callback(len(profiles), total)

        self._save_all_profiles(profiles, output_dir)
        return profiles

    def _generate_one(self, entity: EntityNode, user_id: int, requirement: str) -> Optional[AgentProfile]:
        entity_type = next((l for l in entity.labels if l.lower() not in ('entity', 'node')), 'Person')
        relationships = '; '.join(f"{e.get('type', '')} {e.get('target', '')}" for e in entity.related_edges[:5])

        messages = [{
            'role': 'user',
            'content': PROFILE_PROMPT.format(
                name=entity.name, entity_type=entity_type,
                summary=entity.summary[:500], relationships=relationships or 'none',
                requirement=requirement
            )
        }]

        try:
            data = with_retry(lambda: self.llm.chat_json(messages, temperature=0.8), max_attempts=3)
            return AgentProfile(
                user_id=user_id,
                username=data.get('username', f'agent_{user_id}'),
                name=data.get('name', entity.name),
                bio=data.get('bio', ''),
                persona=data.get('persona', ''),
                age=int(data.get('age', 30)),
                gender=data.get('gender', 'unknown'),
                country=data.get('country', 'Global'),
                profession=data.get('profession', entity_type),
                interests=data.get('interests', []),
                mbti=data.get('mbti', 'INFP'),
                follower_count=int(data.get('follower_count', 1000)),
                following_count=int(data.get('following_count', 500)),
                karma=int(data.get('karma', 1000)),
                source_entity_uuid=entity.uuid,
                source_entity_type=entity_type
            )
        except Exception as e:
            logger.warning(f'LLM profile failed, using fallback for {entity.name}: {e}')
            return self._fallback_profile(entity, user_id, entity_type)

    def _fallback_profile(self, entity: EntityNode, user_id: int, entity_type: str) -> AgentProfile:
        return AgentProfile(
            user_id=user_id,
            username=entity.name.lower().replace(' ', '_')[:20] + f'_{user_id}',
            name=entity.name,
            bio=entity.summary[:150] if entity.summary else f'A {entity_type} in the simulation.',
            persona=f'{entity.name} is a {entity_type}. {entity.summary}',
            profession=entity_type,
            source_entity_uuid=entity.uuid,
            source_entity_type=entity_type
        )

    def _save_profile_realtime(self, profile: AgentProfile, output_dir: str, idx: int):
        path = os.path.join(output_dir, f'profile_{idx}.json')
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(vars(profile), f, ensure_ascii=False)

    def _save_all_profiles(self, profiles: List[AgentProfile], output_dir: str):
        # Save as JSON (Reddit format)
        reddit_path = os.path.join(output_dir, 'profiles_reddit.json')
        with open(reddit_path, 'w', encoding='utf-8') as f:
            json.dump([p.to_reddit_dict() for p in profiles], f, ensure_ascii=False, indent=2)

        # Save as CSV (Twitter format)
        twitter_path = os.path.join(output_dir, 'profiles_twitter.csv')
        if profiles:
            with open(twitter_path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=profiles[0].to_twitter_dict().keys())
                writer.writeheader()
                writer.writerows(p.to_twitter_dict() for p in profiles)

        logger.info(f'Saved {len(profiles)} profiles to {output_dir}')
