from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path
import re
import unicodedata
from typing import Iterable

VIDEO_EXTENSIONS = frozenset(
    {
        ".avi",
        ".flv",
        ".m2ts",
        ".m4v",
        ".mkv",
        ".mov",
        ".mp4",
        ".mpeg",
        ".mpg",
        ".ogv",
        ".ts",
        ".webm",
        ".wmv",
    }
)

IGNORED_NAME_TOKENS = frozenset({"de", "en", "fr", "preums", "und"})
BITRATE_PATTERN = re.compile(r"\d{3,5}k")
TOKEN_PATTERN = re.compile(r"[^\W_]+", re.UNICODE)


@dataclass(frozen=True)
class VideoFile:
    path: Path
    size: int

    @property
    def name(self) -> str:
        return self.path.name


@dataclass(frozen=True)
class DuplicateMatch:
    first: VideoFile
    second: VideoFile
    same_name: bool
    similar_name: bool
    name_similarity: float
    same_size: bool

    @property
    def reasons(self) -> tuple[str, ...]:
        reasons = []
        if self.same_name:
            reasons.append("Nom identique")
        elif self.similar_name:
            reasons.append(f"Noms similaires ({self.name_similarity:.0 %})")
        if self.same_size:
            reasons.append("Taille identique")
        return tuple(reasons)


@dataclass(frozen=True)
class DuplicateGroup:
    files: tuple[VideoFile, ...]
    matches: tuple[DuplicateMatch, ...]

    @property
    def reasons(self) -> tuple[str, ...]:
        reasons = []
        if any(match.same_name for match in self.matches):
            reasons.append("Nom identique")
        if any(match.similar_name and not match.same_name for match in self.matches):
            reasons.append("Noms similaires")
        if any(match.same_size for match in self.matches):
            reasons.append("Taille identique")
        return tuple(reasons)


NameParts = tuple[str, tuple[str, ...], Counter[str]]


def _prepare_name(name: str) -> NameParts:
    stem = Path(name).stem.casefold()
    normalized = unicodedata.normalize("NFKD", stem)
    normalized = "".join(
        character for character in normalized if not unicodedata.combining(character)
    )
    tokens = tuple(
        token
        for token in TOKEN_PATTERN.findall(normalized)
        if token not in IGNORED_NAME_TOKENS and not BITRATE_PATTERN.fullmatch(token)
    )
    return " ".join(tokens), tokens, Counter(tokens)


def _similarity(first: NameParts, second: NameParts) -> float:
    first_normalized, first_tokens, first_counts = first
    second_normalized, second_tokens, second_counts = second
    if first_normalized == second_normalized:
        return 1.0
    if not first_tokens or not second_tokens:
        return 0.0
    common = sum((first_counts & second_counts).values())
    return 2.0 * common / (len(first_tokens) + len(second_tokens))


def normalize_name(name: str) -> str:
    return _prepare_name(name)[0]


def name_similarity(first_name: str, second_name: str) -> float:
    return _similarity(_prepare_name(first_name), _prepare_name(second_name))


def list_video_files(
    directory: str | Path, recursive: bool = False
) -> list[VideoFile]:
    root = Path(directory).expanduser()
    if not root.exists():
        raise FileNotFoundError(f"Dossier introuvable : {root}")
    if not root.is_dir():
        raise NotADirectoryError(f"Ce chemin n’est pas un dossier : {root}")

    candidates: Iterable[Path] = root.rglob("*") if recursive else root.iterdir()
    videos = [
        VideoFile(path=path, size=path.stat().st_size)
        for path in candidates
        if path.suffix.lower() in VIDEO_EXTENSIONS and path.is_file()
    ]
    return sorted(
        videos, key=lambda video: (video.name.casefold(), str(video.path).casefold())
    )


def find_duplicates(
    files: Iterable[VideoFile], similarity_threshold: float = 0.8
) -> list[DuplicateGroup]:
    if not 0.0 <= similarity_threshold <= 1.0:
        raise ValueError("Le seuil de similarité doit être compris entre 0 et 1.")

    videos = tuple(files)
    if len(videos) < 2:
        return []

    prepared_names = [_prepare_name(video.name) for video in videos]
    parents = list(range(len(videos)))

    def find(index: int) -> int:
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    def union(first: int, second: int) -> None:
        first_root = find(first)
        second_root = find(second)
        if first_root != second_root:
            parents[second_root] = first_root

    matched_pairs: list[tuple[int, int, DuplicateMatch]] = []
    for first_index, first in enumerate(videos):
        for second_index in range(first_index + 1, len(videos)):
            second = videos[second_index]
            first_normalized = prepared_names[first_index][0]
            second_normalized = prepared_names[second_index][0]
            same_name = first_normalized == second_normalized
            similarity = _similarity(
                prepared_names[first_index], prepared_names[second_index]
            )
            similar_name = similarity >= similarity_threshold
            same_size = first.size == second.size
            if not similar_name and not same_size:
                continue

            union(first_index, second_index)
            match = DuplicateMatch(
                first=first,
                second=second,
                same_name=same_name,
                similar_name=similar_name,
                name_similarity=similarity,
                same_size=same_size,
            )
            matched_pairs.append((first_index, second_index, match))

    components: dict[int, list[int]] = {}
    for index in range(len(videos)):
        components.setdefault(find(index), []).append(index)

    grouped_matches: dict[int, list[DuplicateMatch]] = {}
    for first_index, _, match in matched_pairs:
        grouped_matches.setdefault(find(first_index), []).append(match)

    groups = []
    for root, indices in components.items():
        if len(indices) < 2:
            continue
        matches = tuple(
            sorted(
                grouped_matches.get(root, []),
                key=lambda match: (
                    match.first.name.casefold(),
                    match.second.name.casefold(),
                ),
            )
        )
        groups.append(
            DuplicateGroup(
                files=tuple(videos[index] for index in indices), matches=matches
            )
        )

    return sorted(
        groups,
        key=lambda group: (
            group.files[0].name.casefold(),
            str(group.files[0].path).casefold(),
        ),
    )
