"""
OpenViking Adapter for MiroFish
Replaces Zep Cloud with OpenViking context database

This adapter translates Zep's graph-based operations to OpenViking's
filesystem paradigm while maintaining the same interface for MiroFish.

When the OpenViking SDK is not available, it falls back to reading/writing
JSON files on the local filesystem under ./data/openviking/{graph_name}/.
"""

import json
import pathlib
import uuid as _uuid
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from datetime import datetime

from ..config import Config
from ..utils.logger import get_logger

logger = get_logger('mirofish.openviking_adapter')

# Local data root used by the filesystem fallback
_DATA_ROOT = pathlib.Path(__file__).parent.parent.parent / "data" / "openviking"


@dataclass
class SearchResult:
    """搜索结果 - Compatible with zep_tools"""
    facts: List[str]
    edges: List[Dict[str, Any]]
    nodes: List[Dict[str, Any]]
    query: str
    total_count: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "facts": self.facts,
            "edges": self.edges,
            "nodes": self.nodes,
            "query": self.query,
            "total_count": self.total_count
        }

    def to_text(self) -> str:
        text_parts = [f"搜索查询: {self.query}", f"找到 {self.total_count} 条相关信息"]
        if self.facts:
            text_parts.append("\n### 相关事实:")
            for i, fact in enumerate(self.facts, 1):
                text_parts.append(f"{i}. {fact}")
        return "\n".join(text_parts)


@dataclass
class NodeInfo:
    """节点信息 - Compatible with zep_tools"""
    uuid: str
    name: str
    labels: List[str]
    summary: str
    attributes: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "uuid": self.uuid,
            "name": self.name,
            "labels": self.labels,
            "summary": self.summary,
            "attributes": self.attributes
        }

    def to_text(self) -> str:
        entity_type = next((l for l in self.labels if l not in ["Entity", "Node"]), "未知类型")
        return f"实体: {self.name} (类型: {entity_type})\n摘要: {self.summary}"


@dataclass
class EdgeInfo:
    """边信息 - Compatible with zep_tools"""
    uuid: str
    name: str
    fact: str
    source_node_uuid: str
    target_node_uuid: str
    source_node_name: Optional[str] = None
    target_node_name: Optional[str] = None
    created_at: Optional[str] = None
    valid_at: Optional[str] = None
    invalid_at: Optional[str] = None
    expired_at: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "uuid": self.uuid,
            "name": self.name,
            "fact": self.fact,
            "source_node_uuid": self.source_node_uuid,
            "target_node_uuid": self.target_node_uuid,
            "source_node_name": self.source_node_name,
            "target_node_name": self.target_node_name,
            "created_at": self.created_at,
            "valid_at": self.valid_at,
            "invalid_at": self.invalid_at,
            "expired_at": self.expired_at
        }

    def to_text(self, include_temporal: bool = False) -> str:
        source = self.source_node_name or self.source_node_uuid[:8]
        target = self.target_node_name or self.target_node_uuid[:8]
        base_text = f"关系: {source} --[{self.name}]--> {target}\n事实: {self.fact}"
        if include_temporal:
            valid_at = self.valid_at or "未知"
            invalid_at = self.invalid_at or "至今"
            base_text += f"\n时效: {valid_at} - {invalid_at}"
            if self.expired_at:
                base_text += f" (已过期: {self.expired_at})"
        return base_text

    @property
    def is_expired(self) -> bool:
        return self.expired_at is not None

    @property
    def is_invalid(self) -> bool:
        return self.invalid_at is not None


class OpenVikingAdapter:
    """
    OpenViking adapter that provides Zep-like interface.

    Maps Zep's graph operations to either the OpenViking SDK (when available)
    or a local filesystem fallback under ./data/openviking/{graph_name}/:
      - nodes/   → entity JSON files
      - facts/   → relationship JSON files
      - chunks/  → raw text chunks (written by graph_builder)
      - episodes/ → simulation round results
    """

    def __init__(self, graph_name: str = "user_context"):
        self.graph_name = graph_name
        self.base_path = f"viking://user/{graph_name}"
        self._local_root = _DATA_ROOT / graph_name

        # Try to import OpenViking SDK
        try:
            from openviking import AsyncClient
            import os
            self.client = AsyncClient(
                base_url=os.getenv("OPENVIKING_BASE_URL", "http://localhost:1933"),
                api_key=os.getenv("OPENVIKING_API_KEY")
            )
            self.sdk_available = True
            logger.info(f"OpenViking adapter initialized (SDK) for graph: {graph_name}")
        except ImportError:
            self.client = None
            self.sdk_available = False
            logger.info(f"OpenViking adapter initialized (local fs) for graph: {graph_name}")

    # ── helpers ────────────────────────────────────────────────────────────

    def _local_dir(self, subdir: str) -> pathlib.Path:
        d = self._local_root / subdir
        d.mkdir(parents=True, exist_ok=True)
        return d

    @staticmethod
    def _read_json(path: pathlib.Path) -> Optional[Dict[str, Any]]:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None

    # ── search ─────────────────────────────────────────────────────────────

    async def search(
        self,
        query: str,
        limit: int = 10,
        include_expired: bool = False
    ) -> SearchResult:
        try:
            if self.sdk_available and self.client:
                results = await self.client.search(
                    path=self.base_path, query=query, limit=limit
                )
                facts, nodes, edges = [], [], []
                for result in results:
                    content = result.get('content', '')
                    facts.append(content)
                    if 'metadata' in result:
                        metadata = result['metadata']
                        if 'entities' in metadata:
                            nodes.extend(metadata['entities'])
                        if 'relationships' in metadata:
                            edges.extend(metadata['relationships'])
                return SearchResult(facts=facts, edges=edges, nodes=nodes,
                                    query=query, total_count=len(facts))
        except Exception as e:
            logger.warning(f"SDK search failed, falling back to local: {e}")

        # Local keyword search across chunks AND facts
        return self._local_keyword_search(query, limit)

    def _local_keyword_search(self, query: str, limit: int) -> SearchResult:
        query_lower = query.lower()
        keywords = [w for w in query_lower.split() if len(w) > 1]
        scored: List[tuple] = []

        # Search in chunks
        chunks_dir = self._local_root / "chunks"
        if chunks_dir.exists():
            for f in chunks_dir.glob("*.md"):
                try:
                    text = f.read_text(encoding="utf-8")
                except Exception:
                    continue
                score = 100 if query_lower in text.lower() else sum(
                    10 for kw in keywords if kw in text.lower()
                )
                if score > 0:
                    scored.append((score, text[:500]))

        # Search in facts
        facts_dir = self._local_root / "facts"
        if facts_dir.exists():
            for f in facts_dir.glob("*.json"):
                data = self._read_json(f)
                if not data:
                    continue
                fact_text = data.get("fact", "")
                score = 100 if query_lower in fact_text.lower() else sum(
                    10 for kw in keywords if kw in fact_text.lower()
                )
                if score > 0:
                    scored.append((score, fact_text))

        scored.sort(key=lambda x: x[0], reverse=True)
        facts = [text for _, text in scored[:limit]]
        return SearchResult(facts=facts, edges=[], nodes=[],
                            query=query, total_count=len(facts))

    # ── nodes ──────────────────────────────────────────────────────────────

    async def get_node(self, node_uuid: str) -> Optional[NodeInfo]:
        try:
            if self.sdk_available and self.client:
                path = f"{self.base_path}/nodes/{node_uuid}.json"
                content = await self.client.read(path)
                node_data = json.loads(content)
                return NodeInfo(
                    uuid=node_data.get('uuid', node_uuid),
                    name=node_data.get('name', ''),
                    labels=node_data.get('labels', []),
                    summary=node_data.get('summary', ''),
                    attributes=node_data.get('attributes', {})
                )
        except Exception as e:
            logger.debug(f"SDK get_node failed, trying local: {e}")

        # Local fallback
        local_path = self._local_root / "nodes" / f"{node_uuid}.json"
        if local_path.exists():
            data = self._read_json(local_path)
            if data:
                return NodeInfo(
                    uuid=data.get('uuid', node_uuid),
                    name=data.get('name', ''),
                    labels=data.get('labels', []),
                    summary=data.get('summary', ''),
                    attributes=data.get('attributes', {})
                )
        return None

    async def get_all_nodes(self) -> List[NodeInfo]:
        try:
            if self.sdk_available and self.client:
                path = f"{self.base_path}/nodes"
                nodes = await self.client.list(path)
                result = []
                for node_file in nodes:
                    node_uuid = node_file.get('name', '').replace('.json', '')
                    node = await self.get_node(node_uuid)
                    if node:
                        result.append(node)
                if result:
                    return result
        except Exception as e:
            logger.debug(f"SDK get_all_nodes failed, trying local: {e}")

        # Local fallback
        nodes_dir = self._local_root / "nodes"
        if not nodes_dir.exists():
            return []

        result = []
        for f in sorted(nodes_dir.glob("*.json")):
            data = self._read_json(f)
            if data:
                result.append(NodeInfo(
                    uuid=data.get('uuid', f.stem),
                    name=data.get('name', ''),
                    labels=data.get('labels', []),
                    summary=data.get('summary', ''),
                    attributes=data.get('attributes', {})
                ))
        return result

    # ── edges / facts ──────────────────────────────────────────────────────

    async def add_fact(
        self,
        fact: str,
        source_entity: str,
        target_entity: str,
        relationship: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        fact_id = str(_uuid.uuid4())
        fact_data = {
            "id": fact_id,
            "fact": fact,
            "source": source_entity,
            "target": target_entity,
            "relationship": relationship,
            "metadata": metadata or {},
            "created_at": datetime.now().isoformat()
        }

        try:
            if self.sdk_available and self.client:
                path = f"{self.base_path}/facts/{fact_id}.json"
                await self.client.write(path, json.dumps(fact_data, ensure_ascii=False))
                logger.info(f"Added fact (SDK): {fact_id}")
                return fact_id
        except Exception as e:
            logger.debug(f"SDK add_fact failed, using local: {e}")

        # Local fallback
        local_dir = self._local_dir("facts")
        (local_dir / f"{fact_id}.json").write_text(
            json.dumps(fact_data, ensure_ascii=False), encoding="utf-8"
        )
        logger.info(f"Added fact (local): {fact_id}")
        return fact_id

    async def get_all_edges(self) -> List[EdgeInfo]:
        try:
            if self.sdk_available and self.client:
                path = f"{self.base_path}/facts"
                facts = await self.client.list(path)
                result = []
                for fact_file in facts:
                    fact_path = fact_file.get('path')
                    content = await self.client.read(fact_path)
                    fact_data = json.loads(content)
                    result.append(self._fact_data_to_edge(fact_data))
                if result:
                    return result
        except Exception as e:
            logger.debug(f"SDK get_all_edges failed, trying local: {e}")

        # Local fallback
        facts_dir = self._local_root / "facts"
        if not facts_dir.exists():
            return []

        result = []
        for f in sorted(facts_dir.glob("*.json")):
            data = self._read_json(f)
            if data:
                result.append(self._fact_data_to_edge(data))
        return result

    @staticmethod
    def _fact_data_to_edge(data: Dict[str, Any]) -> EdgeInfo:
        return EdgeInfo(
            uuid=data.get('id', ''),
            name=data.get('relationship', ''),
            fact=data.get('fact', ''),
            source_node_uuid=data.get('source', ''),
            target_node_uuid=data.get('target', ''),
            source_node_name=data.get('source', ''),
            target_node_name=data.get('target', ''),
            created_at=data.get('created_at')
        )

    # ── episodes ───────────────────────────────────────────────────────────

    async def add_episode(
        self,
        content: str,
        summary: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        episode_id = str(_uuid.uuid4())
        episode_data = {
            "id": episode_id,
            "content": content,
            "summary": summary,
            "metadata": metadata or {},
            "created_at": datetime.now().isoformat()
        }

        try:
            if self.sdk_available and self.client:
                path = f"{self.base_path}/episodes/{episode_id}.json"
                await self.client.write(path, json.dumps(episode_data, ensure_ascii=False))
                logger.info(f"Added episode (SDK): {episode_id}")
                return episode_id
        except Exception as e:
            logger.debug(f"SDK add_episode failed, using local: {e}")

        # Local fallback
        local_dir = self._local_dir("episodes")
        (local_dir / f"{episode_id}.json").write_text(
            json.dumps(episode_data, ensure_ascii=False), encoding="utf-8"
        )
        logger.info(f"Added episode (local): {episode_id}")
        return episode_id


# Singleton accessor (kept for backward compatibility)
_adapter_instance = None


def get_openviking_adapter(graph_name: str = "user_context") -> OpenVikingAdapter:
    """Get or create OpenViking adapter instance"""
    global _adapter_instance
    if _adapter_instance is None:
        _adapter_instance = OpenVikingAdapter(graph_name)
    return _adapter_instance
