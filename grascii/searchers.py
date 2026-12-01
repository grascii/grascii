"""
Contains the base class for Searchers as well as multiple concrete
implementations of it.
"""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from re import Match, Pattern
from typing import (
    TYPE_CHECKING,
    Any,
    Generic,
    Literal,
    TypedDict,
    TypeVar,
)

from grascii import defaults, grammar, metrics, regen
from grascii.dictionary import Dictionary, DictionaryEntry
from grascii.interpreter import Interpretation
from grascii.parser import GrasciiParser

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Sequence
    from typing import Unpack

    from grascii.metrics import Comparable

IT = TypeVar("IT")


class SearchResult(Generic[IT]):
    def __init__(
        self,
        matches: list[tuple[IT, Match[str]]],
        entry: DictionaryEntry,
        dictionary: Dictionary,
    ) -> None:
        self.matches = matches
        self.entry = entry
        self.dictionary = dictionary


class SearcherOptions(TypedDict, total=False):
    """Options for Searchers"""

    dictionaries: list[str]
    """The dictionaries to search"""


class Searcher(ABC, Generic[IT]):
    """An abstract base class for objects that search Grascii dictionaries."""

    def __init__(self, **kwargs: Unpack[SearcherOptions]) -> None:
        dictionaries = kwargs.get("dictionaries")
        if not dictionaries:
            dictionaries = defaults.SEARCH["Dictionary"].split()
        self.dictionaries = [Dictionary.new(name) for name in dictionaries]

    def perform_search(
        self,
        patterns: Iterable[tuple[IT, Pattern[str]]],
        starting_letters: set[str],
    ) -> Iterable[SearchResult[IT]]:
        """Perform a search of a Grascii Dictionary.

        :param patterns: An iterable of interpretations and corresponding compiled
            regular expression patterns.
        :param starting_letters: A set of letters used to index the search in
            a Grascii Dictionary.
        :returns: An iterable of search results
        """
        for dictionary in self.dictionaries:
            for item in sorted(starting_letters):
                try:
                    dict_file = dictionary.open(item)
                except FileNotFoundError:
                    continue
                with dict_file:
                    for line in dict_file:
                        matches = []
                        for interp, pattern in patterns:
                            match = pattern.search(line)
                            if match:
                                matches.append((interp, match))
                        if matches:
                            grascii, translation = line.strip().split(maxsplit=1)
                            entry = DictionaryEntry(grascii, translation)
                            yield SearchResult(matches, entry, dictionary)

    @abstractmethod
    def search(self, **kwargs) -> Iterable[SearchResult[IT]] | None:
        """An abstract method that runs a search with the given search
        options and returns the results."""
        ...

    def sorted_search(
        self,
        metric: Callable[[SearchResult[IT]], Comparable] = metrics.trivial,
        **kwargs: Any,
    ) -> Sequence[SearchResult[IT]] | None:
        """Run a search with the given args and sort the search results by the
        given metric.
        """

        search_results = self.search(**kwargs)
        if search_results:
            return sorted(search_results, key=lambda r: metric(r))
        return []


class GrasciiSearchOptions(TypedDict, total=False):
    """Options for ``GrasciiSearcher.search``."""

    uncertainty: Literal[0, 1, 2]
    """The uncertainty of the grascii string."""

    search_mode: regen.SearchMode
    """The search mode to use."""

    annotation_mode: regen.Strictness
    """How to handle annotations in the search."""

    aspirate_mode: regen.Strictness
    """How to handle aspirates in the search."""

    disjoiner_mode: regen.Strictness
    """How to handle annotations in the search."""

    respect_boundaries: bool
    """Do not match unblended strokes."""

    fix_first: bool
    """Apply an uncertainty of 0 to the first token."""

    interpretation: Literal["best", "all"]
    """How to handle ambiguous grascii strings."""


class GrasciiSearcher(Searcher[Interpretation]):
    """A subclass of Searcher that performs a search given a Grascii string."""

    def __init__(self, **kwargs: Unpack[SearcherOptions]) -> None:
        super().__init__(**kwargs)
        self._parser = GrasciiParser()

    def _extract_search_args(self, **kwargs: Unpack[GrasciiSearchOptions]) -> None:
        """Get the relevant arguments for search."""

        self.uncertainty = kwargs.get(
            "uncertainty", defaults.SEARCH.getint("Uncertainty")
        )
        # handle enum conversion error?
        try:
            self.search_mode = regen.SearchMode(
                kwargs.get("search_mode", defaults.SEARCH["SearchMode"])
            )
        except ValueError:
            self.search_mode = regen.SearchMode(
                defaults.DEFAULTS["Search"]["SearchMode"]
            )
        try:
            self.annotation_mode = regen.Strictness(
                kwargs.get("annotation_mode", defaults.SEARCH["AnnotationMode"])
            )
        except ValueError:
            self.annotation_mode = regen.Strictness(
                defaults.DEFAULTS["Search"]["AnnotationMode"]
            )
        try:
            self.aspirate_mode = regen.Strictness(
                kwargs.get("aspirate_mode", defaults.SEARCH["AspirateMode"])
            )
        except ValueError:
            self.aspirate_mode = regen.Strictness(
                defaults.DEFAULTS["Search"]["AspirateMode"]
            )
        try:
            self.disjoiner_mode = regen.Strictness(
                kwargs.get("disjoiner_mode", defaults.SEARCH["DisjoinerMode"])
            )
        except ValueError:
            self.disjoiner_mode = regen.Strictness(
                defaults.DEFAULTS["Search"]["DisjoinerMode"]
            )
        self.respect_boundaries = kwargs.get("respect_boundaries", False)
        self.fix_first = kwargs.get("fix_first", False)
        self.interpretation_mode = kwargs.get(
            "interpretation", defaults.SEARCH["Interpretation"]
        )

    def search(
        self, *, grascii: str, **kwargs: Unpack[GrasciiSearchOptions]
    ) -> Iterable[SearchResult[Interpretation]] | None:
        """
        :param grascii: The grascii string to use in the search.
        :returns: An iterable of search results.
        """

        grascii = grascii.upper()
        self._extract_search_args(**kwargs)

        interpretations = self._parser.interpret(grascii, preserve_boundaries=True)

        builder = regen.RegexBuilder(
            uncertainty=self.uncertainty,
            search_mode=self.search_mode,
            aspirate_mode=self.aspirate_mode,
            annotation_mode=self.annotation_mode,
            disjoiner_mode=self.disjoiner_mode,
            respect_boundaries=self.respect_boundaries,
            fix_first=self.fix_first,
        )

        interps = (
            [next(interpretations)]
            if self.interpretation_mode == "best"
            else list(interpretations)
        )
        patterns = builder.generate_patterns_map(interps)
        starting_letters = builder.get_starting_letters(interps)

        return self.perform_search(patterns, starting_letters)

    def sorted_search(
        self,
        metric: Callable[
            [SearchResult[Interpretation]], Comparable
        ] = metrics.grascii_standard,
        *,
        grascii: str,
        **kwargs: Unpack[GrasciiSearchOptions],
    ) -> Sequence[SearchResult[Interpretation]] | None:
        return super().sorted_search(metric, grascii=grascii, **kwargs)


class RegexSearcher(Searcher[str]):
    """A subclass of Searcher that searches a grascii dictionary given
    a raw regular expression.
    """

    def __init__(self, **kwargs: Unpack[SearcherOptions]):
        super().__init__(**kwargs)

    def search(self, *, regexp: str, **kwargs: Any) -> Iterable[SearchResult[str]]:
        """
        :param regexp: A regular expression to use in a search.
        :returns: An iterable of search results.
        """

        pattern = re.compile(regexp)
        patterns = [(pattern.pattern, pattern)]

        starting_letters = grammar.HARD_CHARACTERS
        return self.perform_search(patterns, starting_letters)


class ReverseSearcher(RegexSearcher):
    """A subclass of RegexSearcher that searches a grascii dictionary
    given a word.
    """

    def __init__(self, **kwargs: Unpack[SearcherOptions]) -> None:
        super().__init__(**kwargs)

    def search(self, *, reverse: str, **kwargs: Any) -> Iterable[SearchResult[str]]:
        """
        :param reverse: A word to search for.
        :returns: An iterable of search results.
        """

        escaped_word = re.escape(reverse)
        regexp = (
            r"(?i)(?P<grascii>.+?\s+)"
            + rf"(?P<translation>(.*(\s|-))?(?P<word>{escaped_word}).*)(\s|\Z)"
        )

        return super().search(regexp=regexp, **kwargs)

    def sorted_search(
        self,
        metric: Callable[
            [SearchResult[str]], Comparable
        ] = metrics.translation_standard,
        *,
        reverse: str,
        **kwargs: Any,
    ) -> Sequence[SearchResult[str]]:
        return super().sorted_search(metric, reverse=reverse, **kwargs)
