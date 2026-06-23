"""Store deduplication: collapse the same physical store across feeds.

A single Intermarché or Bricomarché point of sale often appears in several
upstream feeds (retailer master, POS export, the Azure IoT device registry) with
slightly different names, address spellings and — when present — different SIRET
formatting. We need exactly one row per physical store before devices can be
bound and campaigns delivered.

Strategy:
    1. Block candidate pairs so we never compare every store with every other
       (country + postal code, plus a separate SIRET pass).
    2. Score each candidate pair on name + address similarity and geo distance.
    3. Union the pairs above threshold into clusters (union-find).
    4. Elect one survivor per cluster — the most complete record.
"""
from __future__ import annotations

import math
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field

from rapidfuzz import fuzz

_WS = re.compile(r"\s+")
_NON_ALNUM = re.compile(r"[^a-z0-9 ]")
# legal forms + banner noise that should not drive matching
_NOISE = re.compile(r"\b(sa|sas|sarl|express|contact|super|hyper)\b")


def normalize(text: str | None) -> str:
    """Lowercase, strip accents and legal/banner noise for matching."""
    text = unicodedata.normalize("NFKD", text or "")
    text = text.encode("ascii", "ignore").decode()
    text = _NON_ALNUM.sub(" ", text.lower())
    text = _NOISE.sub(" ", text)
    return _WS.sub(" ", text).strip()


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Great-circle distance in kilometres."""
    (lat1, lon1), (lat2, lon2) = a, b
    radius = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    h = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    )
    return 2 * radius * math.asin(math.sqrt(h))


@dataclass(frozen=True)
class Store:
    source_id: str
    source: str            # 'retailer_master' | 'pos_export' | 'azure_iot'
    name: str
    address: str
    postal_code: str
    country: str           # ISO-2: FR, BE, PL, PT
    lat: float
    lon: float
    siret: str | None = None

    @property
    def block_key(self) -> str:
        """Block on country + postal code: cheap, and two records for the same
        store almost always share a postal code. Dense urban codes can add a
        geo-grid sub-key; the SIRET pass in `deduplicate` catches the rest."""
        return f"{self.country}:{self.postal_code}"


@dataclass
class MatchConfig:
    max_distance_km: float = 0.4   # same store: a few hundred metres at most
    accept_score: float = 0.80     # blended confidence threshold


def pair_score(a: Store, b: Store, cfg: MatchConfig) -> float:
    """Blend name, address and geo proximity into a 0..1 confidence.

    A field that is empty on either side is *missing*, not *contradictory*, so we
    drop it and renormalise the remaining weights rather than scoring it as a
    mismatch — otherwise sparse feeds (e.g. the IoT registry) never match.
    """
    if a.siret and b.siret:
        return 1.0 if a.siret == b.siret else 0.0

    signals: list[tuple[float, float]] = []  # (value, weight)
    signals.append((fuzz.token_set_ratio(normalize(a.name), normalize(b.name)) / 100, 0.45))
    if a.address and b.address:
        signals.append((fuzz.token_set_ratio(normalize(a.address), normalize(b.address)) / 100, 0.25))
    geo = max(0.0, 1 - haversine_km((a.lat, a.lon), (b.lat, b.lon)) / cfg.max_distance_km)
    signals.append((geo, 0.30))

    total_weight = sum(w for _, w in signals)
    return sum(v * w for v, w in signals) / total_weight


class _UnionFind:
    """Path-compressed union-find to cluster matched stores."""

    def __init__(self, n: int) -> None:
        self.parent = list(range(n))

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]  # path compression
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


# survivor selection: prefer the most complete record, then the most trusted feed
_SOURCE_RANK = {"retailer_master": 0, "pos_export": 1, "azure_iot": 2}


def _completeness(s: Store) -> tuple[int, int]:
    filled = sum(bool(v) for v in (s.name, s.address, s.postal_code, s.siret))
    return filled, -_SOURCE_RANK.get(s.source, 9)


@dataclass
class MergedStore:
    store_key: str
    survivor: Store
    merged_source_ids: list[str] = field(default_factory=list)


def deduplicate(stores: list[Store], cfg: MatchConfig | None = None) -> list[MergedStore]:
    """Return one MergedStore per physical store."""
    cfg = cfg or MatchConfig()
    uf = _UnionFind(len(stores))

    # Two blocking passes: postal-code locality, and an exact-SIRET pass that
    # catches the same store even when name/postal formatting differs across feeds.
    blocks: dict[str, list[int]] = defaultdict(list)
    for i, s in enumerate(stores):
        blocks[s.block_key].append(i)
        if s.siret:
            blocks[f"siret:{s.siret}"].append(i)

    for members in blocks.values():
        for a in range(len(members)):
            for b in range(a + 1, len(members)):
                i, j = members[a], members[b]
                if pair_score(stores[i], stores[j], cfg) >= cfg.accept_score:
                    uf.union(i, j)

    clusters: dict[int, list[int]] = defaultdict(list)
    for i in range(len(stores)):
        clusters[uf.find(i)].append(i)

    merged: list[MergedStore] = []
    for members in clusters.values():
        survivor = max((stores[i] for i in members), key=_completeness)
        key = survivor.siret or f"{survivor.block_key}:{normalize(survivor.name)}"
        merged.append(
            MergedStore(
                store_key=key,
                survivor=survivor,
                merged_source_ids=[stores[i].source_id for i in members],
            )
        )
    return merged
