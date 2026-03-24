"""
Dumclaw v2 - Memory System
Three-layer memory: raw interactions, vector embeddings, extracted wisdom
"""

from .database import (
    MemoryDB,
    Interaction,
    Workaround,
    get_db,
)

from .embedding import (
    EmbeddingPipeline,
    EmbeddingResult,
    EmbeddingCache,
    get_pipeline,
)

from .vector_store import (
    VectorStore,
    SearchResult,
)

from .scheduler import (
    EmbeddingScheduler,
    SchedulerMode,
    SchedulerConfig,
    create_scheduler_from_config,
)

from .habit_learner import (
    HabitLearner,
    HabitProfile,
    HourlyPattern,
    WeeklyPattern,
    learn_and_save,
)

from .export import (
    MemoryExporter,
    MemoryImporter,
    ExportMetadata,
    export_memory,
    import_memory,
)

__all__ = [
    # Database
    "MemoryDB",
    "Interaction",
    "Workaround",
    "get_db",
    
    # Embedding
    "EmbeddingPipeline",
    "EmbeddingResult",
    "EmbeddingCache",
    "get_pipeline",
    
    # Vector Store
    "VectorStore",
    "SearchResult",
    
    # Scheduler
    "EmbeddingScheduler",
    "SchedulerMode",
    "SchedulerConfig",
    "create_scheduler_from_config",
    
    # Habit Learning
    "HabitLearner",
    "HabitProfile",
    "HourlyPattern",
    "WeeklyPattern",
    "learn_and_save",
    
    # Export/Import
    "MemoryExporter",
    "MemoryImporter",
    "ExportMetadata",
    "export_memory",
    "import_memory",
]
