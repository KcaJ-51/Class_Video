from pathlib import Path
import tempfile
import unittest

from captv_duplicates.core import (
    VideoFile,
    find_duplicates,
    list_video_files,
    name_similarity,
    normalize_name,
)


def video(name: str, size: int = 1) -> VideoFile:
    return VideoFile(path=Path(name), size=size)


class ListVideoFilesTests(unittest.TestCase):
    def test_filters_video_extensions_and_sorts_names(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            (root / "b.MP4").write_bytes(b"1234")
            (root / "a.mkv").write_bytes(b"1")
            (root / "ignore.txt").write_bytes(b"texte")
            subdirectory = root / "sub"
            subdirectory.mkdir()
            (subdirectory / "c.avi").write_bytes(b"12")

            files = list_video_files(root)
            recursive_files = list_video_files(root, recursive=True)

            self.assertEqual([item.name for item in files], ["a.mkv", "b.MP4"])
            self.assertEqual(files[1].size, 4)
            self.assertEqual(
                [item.name for item in recursive_files],
                ["a.mkv", "b.MP4", "c.avi"],
            )

    def test_rejects_missing_directory(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            missing = Path(temporary_directory) / "missing"
            with self.assertRaises(FileNotFoundError):
                list_video_files(missing)

    def test_rejects_file_instead_of_directory(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            file_path = Path(temporary_directory) / "video.mp4"
            file_path.write_bytes(b"video")
            with self.assertRaises(NotADirectoryError):
                list_video_files(file_path)


class NameComparisonTests(unittest.TestCase):
    def test_normalization_ignores_extension_accents_and_captv_tags(self) -> None:
        self.assertEqual(
            normalize_name("Les_noces_rouges_Arte_FR_4428k.mp4"),
            normalize_name("les noces rouges arte.mkv"),
        )
        self.assertEqual(
            normalize_name("Émission_PREUMS_UND_1080p.mp4"),
            "emission 1080p",
        )

    def test_similarity_counts_common_name_elements(self) -> None:
        similarity = name_similarity(
            "un deux trois quatre cinq.mp4", "un deux trois quatre six.mkv"
        )
        self.assertAlmostEqual(similarity, 0.8)

    def test_reordered_identical_elements_have_full_similarity(self) -> None:
        self.assertEqual(
            name_similarity("titre artiste arte.mp4", "arte artiste titre.mkv"),
            1.0,
        )


class FindDuplicatesTests(unittest.TestCase):
    def test_groups_exact_normalized_names_with_different_sizes(self) -> None:
        groups = find_duplicates(
            [
                video("Les_noces_rouges_Arte_FR_4428k.mp4", 100),
                video("les noces rouges arte.mkv", 200),
            ]
        )

        self.assertEqual(len(groups), 1)
        match = groups[0].matches[0]
        self.assertTrue(match.same_name)
        self.assertTrue(match.similar_name)
        self.assertFalse(match.same_size)
        self.assertEqual(groups[0].reasons, ("Nom identique",))

    def test_groups_names_at_eighty_percent(self) -> None:
        groups = find_duplicates(
            [
                video("un deux trois quatre cinq.mp4", 100),
                video("un deux trois quatre six.mkv", 200),
            ]
        )

        self.assertEqual(len(groups), 1)
        match = groups[0].matches[0]
        self.assertFalse(match.same_name)
        self.assertTrue(match.similar_name)
        self.assertAlmostEqual(match.name_similarity, 0.8)
        self.assertEqual(groups[0].reasons, ("Noms similaires",))

    def test_ignores_names_below_threshold(self) -> None:
        groups = find_duplicates(
            [
                video("un deux trois quatre cinq.mp4", 100),
                video("un deux trois six sept.mkv", 200),
            ]
        )
        self.assertEqual(groups, [])

    def test_groups_identical_sizes_with_different_names(self) -> None:
        groups = find_duplicates(
            [video("alpha.mp4", 42), video("beta.mkv", 42)]
        )

        self.assertEqual(len(groups), 1)
        match = groups[0].matches[0]
        self.assertTrue(match.same_size)
        self.assertFalse(match.similar_name)
        self.assertEqual(groups[0].reasons, ("Taille identique",))

    def test_transitive_matches_form_one_group(self) -> None:
        groups = find_duplicates(
            [
                video("alpha.mp4", 100),
                video("beta.mp4", 100),
                video("beta.mkv", 200),
            ]
        )

        self.assertEqual(len(groups), 1)
        self.assertEqual(len(groups[0].files), 3)
        self.assertEqual(len(groups[0].matches), 2)

    def test_leaves_unrelated_files_ungrouped(self) -> None:
        groups = find_duplicates(
            [video("alpha.mp4", 100), video("beta.mkv", 200)]
        )
        self.assertEqual(groups, [])

    def test_validates_similarity_threshold(self) -> None:
        for threshold in (-0.1, 1.1):
            with self.subTest(threshold=threshold):
                with self.assertRaises(ValueError):
                    find_duplicates([], similarity_threshold=threshold)


if __name__ == "__main__":
    unittest.main()
