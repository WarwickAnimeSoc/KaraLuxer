from typing import Optional, List, Dict, Iterator
from collections import defaultdict

import warnings


class NoteLine():

    def __init__(
        self,
        note_type: str,
        start_beat: int,
        duration: Optional[int] = None,
        pitch: Optional[int] = None,
        text: Optional[str] = None
    ) -> None:
        """Sets up the NoteLine instance.

        Args:
            note_type (str): The type of note. Usually ":" but can be "*", "-", "R" or "F".
            start_beat (int): The beat on which the note starts.
            duration (Optional[int], optional): The duration of the note in beats. Defaults to None.
            pitch (Optional[int], optional): The pitch of the note. Defaults to None.
            text (Optional[str], optional): The text to display for the note. Defaults to None.
        """

        self.note_type = note_type
        self.start_beat = start_beat
        self.duration = duration
        self.pitch = pitch
        self.text = text

        # Separator lines only need the start beat, normal lines require all data.
        if self.note_type != '-' and not (duration and pitch and text):
            # Special case where a note has a duration of 0. This should still be allowed but warn the user.
            if duration == 0:
                warnings.warn('0 beat long note')
            else:
                raise ValueError('Non "-" (linebreak) type lines require the duration, pitch and text to be specified.')

    def __str__(self) -> str:
        """Produces a string representation of the note.

        Returns:
            str: A string representation of the note in the format "TYPE START DURATION PITCH TEXT" or "- TIME" if the
                 note is a linebreak.
        """

        if self.note_type == '-':
            return '{0} {1}'.format(self.note_type, self.start_beat)
        else:
            return '{0} {1} {2} {3} {4}'.format(self.note_type, self.start_beat, self.duration, self.pitch, self.text)


class UltrastarSong():

    # The order which the headers should appear in the end file.
    HEADER_ORDER = [
        'VERSION',
        'TITLE',
        'ARTIST',
        'LANGUAGE',
        'GENRE',
        'CREATOR',
        'TAGS',
        'YEAR',
        'AUDIO',
        'MP3',
        'INSTRUMENTAL',
        'VOCALS',
        'BACKGROUND',
        'COVER',
        'VIDEO',
        'BPM',
        'GAP',
        'START',
        'END',
        'PREVIEWSTART',
        'VIDEOGAP',
        'COMMENT',
        'PROVIDEDBY',
        'KARALUXER-KARAID',
        'KARALUXER-VERSION'
    ]

    def __init__(self) -> None:
        self.metadata: Dict[str, str] = {}
        self.notes: Dict[str, List[NoteLine]] = defaultdict(list)


    def _clean_note_lines(self, notes: list[NoteLine]) -> list[NoteLine]:
        """Sorts and cleans the provided note lines:

        1. Sorts the note lines by their start beat
        2. Removes all the break notes (``-``) from the start (those preceding text notes)
        3. Removes all the break notes (``-``) from the end (those after the last text note)

        Args:
            notes (list[NoteLine]): The ``NoteLine``s to clean.

        Returns:
            list[NoteLine]: The ``notes``, sorted and cleaned up.
        """

        notes = sorted(notes, key=lambda n: n.start_beat)

        start_cutoff = 0
        for note in notes:
            if note.note_type != '-':
                break
            start_cutoff += 1

        end_cutoff = len(notes)
        for note in reversed(notes):
            if note.note_type != '-':
                break
            end_cutoff -= 1

        return notes[start_cutoff:end_cutoff]

    def _sorted_metadata(self) -> Iterator[tuple[str, str]]:
        """
        Sorts the metadata headers in a specific order and yields the results.

        Iterates over the key-value pairs from ``metadata`` using a specific 
        ordering, generally:

        1. ``VERSION`` header
        2. Song information, like title, artist, genre, year, etc.
        3. File headers, like mp3, cover, video, etc.
        4. Karaoke information, like bpm, gap, etc.
        5. Karaluxer metadata - ``PROVIDEDBY`` and karaluxer-unique tags
        6. Unknown headers
        """
        headers = self.metadata.copy()

        for header in self.HEADER_ORDER:
            value = headers.pop(header, None)
            if value is not None:
                yield header, value

            # workaround for performous
            elif header == "MP3":
                assert self.metadata.get("AUDIO", None) is not None, "Audio file missing"
                yield "MP3", self.metadata["AUDIO"]

        # return the rest of the unrecognised data
        for header, value in headers.items():
            yield header, value


    def __str__(self) -> str:
        """Generate the ultrastar file based on the stored data.

        Returns:
            str: The content of the ultrastar file.
        """
        ultrastar_file = ''

        for tag, value in self._sorted_metadata():
            ultrastar_file += f'#{tag}:{value}\n'

        sorted_notes = defaultdict(list)
        for player in self.notes:
            sorted_notes[player] = self._clean_note_lines(self.notes[player])

        for player in sorted_notes:

            # if there are multiple singers, e.g. duet maps
            # then the player identity must be added before the note list
            if len(sorted_notes) > 1:
                ultrastar_file += f"{player}\n"
            
            for note in sorted_notes[player]:
                ultrastar_file += f"{note}\n"

        ultrastar_file += "E\n"

        return ultrastar_file

