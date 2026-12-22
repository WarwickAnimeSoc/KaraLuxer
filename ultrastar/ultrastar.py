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


    def adjust_notes(
        self,
        bpm_multiplier: int,
        player: str
    ) -> None:
        """
        Adjusts all the notes so that they are of a length that is a multiple of the BPM multiplier. All notes are also
        moved so that they start and end at a beat that is divisible by the BPM multiplier. This should theoretically
        result in all notes being closer to correct (as long as the correct BPM is being used) and so that they follow
        the rhythm of the song. However, depending on rounding/etc., it may mess up the timings instead.

        Nevertheless, true note overlaps should be respected, so any notes should not be moved too far off and will
        still be of the correct length; besides, they will always be displaced by a multiple of the BPM multiplier.

        Args:
            bpm_multiplier: The BPM multiplier, i.e. the karaoke BPM divided by the true song BPM. This is also the
                            length of the shortest notes.
            player: which player to perform the adjustment for

        Returns:
            None
        """
        notes = self.notes[player]
        for i, note in enumerate(notes):
            if note.note_type != '-':
                start = i
                break
        else:
            return

        start_beat = notes[start].start_beat

        if notes[start].duration < bpm_multiplier:
            notes[start].duration = bpm_multiplier
        else:
            notes[start].duration = bpm_multiplier * round(notes[start].duration / bpm_multiplier)

        last_break_idx = []
        for i, note in enumerate(notes[start+1:]):
            if note.note_type == '-':
                last_break_idx.append(i+start+1)
                continue

            for previous_note in notes[start+i::-1]:
                if previous_note.note_type != '-':
                    break
            else:
                continue

            previous_note_end = previous_note.start_beat + previous_note.duration

            if previous_note_end > note.start_beat > previous_note_end - bpm_multiplier:
                # If notes are overlapping due to the BPM change rather than because there is an overlap
                note.start_beat = previous_note_end
            else:
                modulus = (note.start_beat - start_beat) % bpm_multiplier
                if modulus != 0:
                    if round(modulus / bpm_multiplier) == 1:
                        note.start_beat += bpm_multiplier - modulus
                    else:
                        note.start_beat -= modulus

            if note.duration < bpm_multiplier:
                note.duration = bpm_multiplier
            else:
                note.duration = bpm_multiplier * round(note.duration / bpm_multiplier)

            if last_break_idx:
                for idx in last_break_idx:
                    notes[idx].start_beat = note.start_beat
                last_break_idx = []

