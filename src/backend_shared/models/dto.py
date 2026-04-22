"""
DTOs (Data Transfer Objects) for the ChatFriends runtime/platform domains.
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from enum import Enum


class SwipeDirection(str, Enum):
    """Direction du swipe."""
    LEFT = "left"
    RIGHT = "right"


class PersonalityTrait(str, Enum):
    """Traits de personnalité."""
    CREATIVE = "creative"
    ANALYTICAL = "analytical"
    EMPATHETIC = "empathetic"
    ADVENTUROUS = "adventurous"
    CALM = "calm"
    ENERGETIC = "energetic"
    PHILOSOPHICAL = "philosophical"
    PLAYFUL = "playful"


# ============ PROFILS IA ============

class ProfileBoundaries(BaseModel):
    """Limites structurelles d'un personnage."""
    nsfw: bool = False
    allowed_content: List[str] = Field(default_factory=list)
    forbidden_content: List[str] = Field(default_factory=list)


class AIProfileDTO(BaseModel):
    """Profil d'une IA."""
    assistant_id: str
    name: str
    tagline: str
    bio: str
    assistant_type: str = "relationship"
    avatar: str = "avatar.png"  # Nom du fichier avatar dans le dossier du profil
    gallery: List[str] = []     # Liste des fichiers de la galerie
    personality_traits: List[str] = []
    interests: List[str] = []
    system_prompt: Optional[str] = None
    system_prompts_by_level: Dict[int, str] = Field(default_factory=dict)
    sync_percentage: int = 85
    model_params: Optional[dict] = Field(default_factory=dict)
    verbosity_target_words: int = 60
    character_style: Optional[str] = None
    boundaries: Optional[ProfileBoundaries] = Field(default_factory=ProfileBoundaries)
    
    # URLs pour le frontend (peuplées par le service)
    avatar_url: Optional[str] = None
    gallery_urls: List[str] = []


class AIProfileV1DTO(BaseModel):
    """Profil IA canonique v1 (aligne avec le service retrieval legacy et MariaDB)."""
    assistant_id: str
    name: str
    description: Optional[str] = None
    status: str = "active"
    meta_json: Dict[str, Any] = Field(default_factory=dict)


# ============ UTILISATEURS ============

class UserCreateDTO(BaseModel):
    """Création d'un utilisateur."""
    name: str
    preferences: List[str] = []


class UserAuthDTO(BaseModel):
    """Bloc auth utilisateur."""
    api_key: str = ""
    active: bool = True


class UserIdentityDTO(BaseModel):
    """Identite utilisateur."""
    display_name: str
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = None
    city: Optional[str] = None
    # Duplicate of preferences.language but stored in identity for RAG/user context alignment.
    language: Optional[str] = None
    # French-key variant (used by some stored profiles).
    langue: Optional[str] = None


class UserPreferencesDTO(BaseModel):
    """Preferences utilisateur."""
    language: str = "fr"
    verbosity_preference: float = 0.4
    response_style: str = "direct"


class UserGlobalConstraintsDTO(BaseModel):
    """Contraintes globales utilisateur."""
    blocked_topics: List[str] = Field(default_factory=list)
    content_filter_level: str = "standard"


class UserMetaDTO(BaseModel):
    """Meta utilisateur."""
    created_at: str
    last_updated: str


class UserProfileDTO(BaseModel):
    """Profil utilisateur (nouveau format)."""
    user_id: str
    version: str = "1.0"
    auth: UserAuthDTO = Field(default_factory=UserAuthDTO)
    identity: UserIdentityDTO
    preferences: UserPreferencesDTO = Field(default_factory=UserPreferencesDTO)
    global_constraints: UserGlobalConstraintsDTO = Field(
        default_factory=UserGlobalConstraintsDTO
    )
    meta: UserMetaDTO
    matches: List[str] = []


class UserProfileV1DTO(BaseModel):
    """Profil utilisateur canonique v1 (aligne avec le service retrieval legacy et MariaDB)."""
    user_id: str
    display_name: str
    status: str = "active"
    meta_json: Dict[str, Any] = Field(default_factory=dict)


# ============ SWIPE & MATCH ============

class SwipeRequestDTO(BaseModel):
    """Requête de swipe."""
    user_id: str
    assistant_id: str
    direction: SwipeDirection


class MatchDTO(BaseModel):
    """Match utilisateur-IA."""
    user_id: str
    assistant_id: str
    matched_at: str


# ============ CHAT ============

class ChatRequestDTO(BaseModel):
    """Requête de chat."""
    user_id: str
    assistant_id: str
    message: str


class ChatResponseDTO(BaseModel):
    """Réponse de chat."""
    response: str
    profile_name: str
    audio: Optional[Dict[str, Any]] = None


class MessageDTO(BaseModel):
    """Message dans une conversation."""
    role: str  # "user" ou "assistant"
    content: str
    timestamp: str = ""
    image: Optional[str] = None
    response_latency_ms: Optional[float] = None
    audio_url: Optional[str] = None
    audio_mime_type: Optional[str] = None
    audio_duration_ms: Optional[int] = None
    tts_provider: Optional[str] = None
    tts_model: Optional[str] = None
    tts_voice_id: Optional[str] = None


# ============ CONVERSATIONS (Phase 11 & 12) ============

class ConversationSegmentDTO(BaseModel):
    """Segment d'une conversation (Phase 12)."""
    id: str  # ex: "part_001"
    path: str # ex: "agents/aria/conversations/conv_001_part_001.json"
    start_msg_id: int = 0
    end_msg_id: int = 0
    token_count: int = 0
    status: str = "active" # "active" ou "frozen"
    created_at: str


class ConversationIndexDTO(BaseModel):
    """Elément de l'index des conversations."""
    id: str
    title: str
    summary_short: Optional[str] = None
    created_at: str
    closed_at: Optional[str] = None
    closed: bool = False
    segments: List[ConversationSegmentDTO] = Field(default_factory=list) # Phase 12

class ConversationDetailDTO(BaseModel):
    """Détails complets d'une conversation clôturée."""
    id: str
    messages: List[MessageDTO]
    summary: Optional[str] = None
    created_at: str
    closed_at: Optional[str] = None
    closed: bool = False
    segments: List[ConversationSegmentDTO] = Field(default_factory=list) # Phase 12
